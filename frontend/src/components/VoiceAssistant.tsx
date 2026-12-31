import React, { useState, useEffect, useRef, useCallback } from 'react'
import { Mic, ChevronDown, TerminalSquare, ClipboardCopy, CheckCircle2, Headphones, Activity, User, Database, BookOpen, Users, LogOut } from 'lucide-react'
import { getAccessToken, getWsBase, UserProfile } from '../lib_temp/api'
import CallSummaryPanel, { buildWhatsAppMessage, CallSummary, SendStatus } from './CallSummaryPanel'
import CallDatabasePage from './CallDatabasePage'
import { EntryGateOverlay, JudgeReadmeModal, MicConfirmModal, MicSelectModal, DemoFaqSidebar } from './HackathonGuide'

type Status = 'idle' | 'connecting' | 'ready' | 'listening' | 'processing' | 'speaking' | 'error'

interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  timestamp: Date
  isFiller?: boolean
}

interface WSMessage {
  type: string
  status?: string
  text?: string
  is_final?: boolean
  speech_final?: boolean
  audio?: string
  audio_id?: number
  message?: string
  language?: string
  summary?: Partial<CallSummary>
  seconds?: number
  reason?: string
}

const EMPTY_SUMMARY: CallSummary = {
  name: '',
  phone: '',
  language: '',
  duration: '',
  about: '',
  conclusion: '',
  priority: '',
  intent: '',
  tags: [],
}

const generateId = () => `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`

function detectLanguageFromReply(text: string): string | null {
  if (/తెలుగులో/.test(text)) return 'తెలుగు'
  if (/हिंदी में/.test(text)) return 'हिंदी'
  if (/தமிழில்/.test(text)) return 'தமிழ்'
  if (/ಕನ್ನಡದಲ್ಲಿ/.test(text)) return 'ಕನ್ನಡ'
  if (/मराठीत/.test(text)) return 'मराठी'
  if (/বাংলায়/.test(text)) return 'বাংলা'
  if (/continue in English|switching to English/i.test(text)) return 'English'
  return null
}

async function sendSummaryToOwner(summary: CallSummary) {
  const res = await fetch('/api/send-whatsapp', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      message: buildWhatsAppMessage(summary),
      summary,
    }),
  })
  if (!res.ok) throw new Error(`Send failed (${res.status})`)
  return res.json().catch(() => ({}))
}

class StreamingAudioPlayer {
  private ctx: AudioContext | null = null
  private rawChunks: Uint8Array[] = []
  private playing = false
  private interrupted = false
  private onDone: ((audioId: number) => void) | null = null
  private onError: ((msg: string) => void) | null = null
  private activeSources: Set<AudioBufferSourceNode> = new Set()
  private nextStartTime = 0
  private pendingFlushes = 0
  private latestAudioId = 0

  constructor(onDone: (audioId: number) => void, onError?: (msg: string) => void) {
    this.onDone = onDone
    this.onError = onError || null
  }

  private getCtx(): AudioContext {
    if (!this.ctx || this.ctx.state === 'closed') {
      this.ctx = new (window.AudioContext || (window as any).webkitAudioContext)()
    }
    return this.ctx
  }

  async prime() {
    const ctx = this.getCtx()
    if (ctx.state === 'suspended') await ctx.resume()
    const buffer = ctx.createBuffer(1, 1, ctx.sampleRate)
    const src = ctx.createBufferSource()
    src.buffer = buffer
    src.connect(ctx.destination)
    src.start()
  }

  addChunk(bytes: Uint8Array, audioId?: number) {
    if (this.interrupted) return
    if (typeof audioId === 'number' && audioId > this.latestAudioId) {
      this.latestAudioId = audioId
    }
    this.rawChunks.push(bytes)
  }

  async flush() {
    if (this.interrupted || this.rawChunks.length === 0) {
      this.rawChunks = []
      return
    }

    this.pendingFlushes++
    const totalLen = this.rawChunks.reduce((a, c) => a + c.length, 0)
    const combined = new Uint8Array(totalLen)
    let off = 0
    for (const c of this.rawChunks) { combined.set(c, off); off += c.length }
    this.rawChunks = []

    try {
      const ctx = this.getCtx()
      if (ctx.state === 'suspended') await ctx.resume()
      const copy = combined.buffer.slice(combined.byteOffset, combined.byteOffset + combined.byteLength)
      const audioBuffer = await ctx.decodeAudioData(copy)
      if (this.interrupted) { this.pendingFlushes--; return }
      this._playBuffer(audioBuffer)
    } catch (e) {
      console.error('[Audio] decode error', e)
      this.onError?.('Speaker could not play the voice audio')
      this.pendingFlushes--
      this._checkDone()
    }
  }

  private _playBuffer(audioBuffer: AudioBuffer) {
    if (this.interrupted) { this.pendingFlushes--; this._checkDone(); return }
    const ctx = this.getCtx()

    const now = ctx.currentTime
    const startAt = Math.max(now, this.nextStartTime)
    this.nextStartTime = startAt + audioBuffer.duration

    const source = ctx.createBufferSource()
    this.activeSources.add(source)
    source.buffer = audioBuffer
    source.playbackRate.value = 1.0
    source.connect(ctx.destination)

    source.onended = () => {
      this.activeSources.delete(source)
      this.pendingFlushes--
      this._checkDone()
    }

    source.start(startAt)
    this.playing = true
  }

  private _checkDone() {
    if (!this.interrupted && this.pendingFlushes <= 0 && this.activeSources.size === 0) {
      this.playing = false
      this.onDone?.(this.latestAudioId)
    }
  }

  interrupt() {
    this.interrupted = true
    this.playing = false
    this.rawChunks = []
    this.pendingFlushes = 0
    for (const src of this.activeSources) {
      try { src.stop(); src.disconnect() } catch (_) {}
    }
    this.activeSources.clear()
    if (this.ctx) {
      try { this.ctx.close() } catch (_) {}
      this.ctx = null
    }
    this.nextStartTime = 0
  }

  barge() {
    this.playing = false
    this.rawChunks = []
    this.pendingFlushes = 0
    for (const src of this.activeSources) {
      try { src.stop(); src.disconnect() } catch (_) {}
    }
    this.activeSources.clear()
    this.nextStartTime = 0
    this.interrupted = false
  }

  reset() {
    this.interrupted = false
    this.playing = false
    this.rawChunks = []
    this.pendingFlushes = 0
    this.nextStartTime = 0
  }

  isPlaying() { return this.playing }
}


interface VoiceAssistantProps {
  profile: UserProfile
  isOwner: boolean
  onOpenViewers: () => void
  onSignOut: () => void
}

const VoiceAssistant: React.FC<VoiceAssistantProps> = ({
  profile,
  isOwner,
  onOpenViewers,
  onSignOut,
}) => {
  const [status, setStatus] = useState<Status>('idle')
  const [messages, setMessages] = useState<Message[]>([])
  const [liveTranscript, setLiveTranscript] = useState('')
  const [isActive, setIsActive] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [debugLog, setDebugLog] = useState<string[]>([])
  const [audioLevel, setAudioLevel] = useState(0)
  const [availableMics, setAvailableMics] = useState<MediaDeviceInfo[]>([])
  const [selectedMicId, setSelectedMicId] = useState<string>('default')
  const [micMuted, setMicMuted] = useState(false)

  // ── Call Summary & History slide state ──
  const [callSummary, setCallSummary] = useState<CallSummary>(EMPTY_SUMMARY)
  const [sendStatus, setSendStatus] = useState<SendStatus>('idle')
  const [isHistoryOpen, setIsHistoryOpen] = useState(false)
  const [showEntryGate, setShowEntryGate] = useState(true)
  const [showReadmeModal, setShowReadmeModal] = useState(false)
  const [showMicConfirm, setShowMicConfirm] = useState(false)
  const [hasConfirmedReadme, setHasConfirmedReadme] = useState(false)
  const [hasSelectedMic, setHasSelectedMic] = useState(false)
  const [showMicSelectModal, setShowMicSelectModal] = useState(false)
  const [isFaqOpen, setIsFaqOpen] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1280 : false
  )

  const [showDatabasePage, setShowDatabasePage] = useState<boolean>(
    () => window.location.hash === '#/database'
  )

  useEffect(() => {
    const onHash = () => setShowDatabasePage(window.location.hash === '#/database')
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const openDatabasePage = useCallback(() => {
    window.location.hash = '#/database'
    setShowDatabasePage(true)
  }, [])

  const closeDatabasePage = useCallback(() => {
    window.location.hash = ''
    setShowDatabasePage(false)
  }, [])

  const [hasSavedSummary, setHasSavedSummary] = useState(false)
  const [hangupCountdown, setHangupCountdown] = useState<number | null>(null)
  const closeConnectionRef = useRef<() => void>(() => {})
  const hangupTimerRef = useRef<number | null>(null)

  const clearHangupCountdown = useCallback(() => {
    if (hangupTimerRef.current !== null) {
      window.clearInterval(hangupTimerRef.current)
      hangupTimerRef.current = null
    }
    setHangupCountdown(null)
  }, [])
  const [isEditingSummary, setIsEditingSummary] = useState(false)
  const [editDraft, setEditDraft] = useState<CallSummary>(EMPTY_SUMMARY)
  const [editTagsInput, setEditTagsInput] = useState('')

  const [isThinking, setIsThinking] = useState(false)
  const [micBurst, setMicBurst] = useState(false)
  const [isDebugOpen, setIsDebugOpen] = useState(false)
  const [isMicDropdownOpen, setIsMicDropdownOpen] = useState(false)
  const [showCopyToast, setShowCopyToast] = useState(false)
  const [quoteIdx, setQuoteIdx] = useState(0)

  const QUOTES = [
    "A calm voice builds trust.",
    "Every patient deserves to be heard.",
    "We don’t do robots. We do conversations.",
    "Smiles start with a simple hello."
  ]

  useEffect(() => {
    const timer = setInterval(() => setQuoteIdx(p => (p + 1) % QUOTES.length), 10000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!isActive) return
    const startedAt = Date.now()
    setCallSummary(prev => ({ ...prev, duration: '00:00' }))
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startedAt) / 1000)
      const mm = String(Math.floor(elapsed / 60)).padStart(2, '0')
      const ss = String(elapsed % 60).padStart(2, '0')
      setCallSummary(prev => ({ ...prev, duration: `${mm}:${ss}` }))
    }, 1000)
    return () => clearInterval(timer)
  }, [isActive])

  const copyConversation = useCallback(() => {
    if (messages.length === 0) return
    const txt = messages.map(m => `${m.role === 'user' ? 'User' : 'AI'}: ${m.text}`).join('\n\n')
    navigator.clipboard.writeText(txt)
    setShowCopyToast(true)
    setTimeout(() => setShowCopyToast(false), 2500)
  }, [messages])

  const handleSendToOwner = useCallback(async () => {
    setSendStatus('sending')
    try {
      await sendSummaryToOwner(callSummary)
      setSendStatus('sent')
    } catch {
      setSendStatus('error')
    }
  }, [callSummary])

  const openEditSummary = useCallback(() => {
    setEditDraft(callSummary)
    setEditTagsInput(callSummary.tags.join(', '))
    setIsEditingSummary(true)
  }, [callSummary])

  const saveEditSummary = useCallback((e: React.FormEvent) => {
    e.preventDefault()
    const parsedTags = editTagsInput
      .split(',')
      .map(t => t.trim())
      .filter(Boolean)
      .slice(0, 3)
    const nextSummary = { ...editDraft, tags: parsedTags }
    setCallSummary(nextSummary)
    setHasSavedSummary(Boolean(nextSummary.name || nextSummary.phone || nextSummary.about || nextSummary.conclusion))
    setSendStatus('idle')
    setIsEditingSummary(false)
  }, [editDraft, editTagsInput])

  const clearAll = useCallback(() => {
    setMessages([])
    setCallSummary(EMPTY_SUMMARY)
    setHasSavedSummary(false)
    setIsHistoryOpen(false)
    setSendStatus('idle')
    setIsEditingSummary(false)
  }, [])

  const wsRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const processorRef = useRef<ScriptProcessorNode | null>(null)
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const chatScrollRef = useRef<HTMLDivElement>(null)
  const isActiveRef = useRef(false)
  const greetingDoneRef = useRef(false)
  const debugRef = useRef<string[]>([])
  const muteMicRef = useRef(false)
  const audioPlayerRef = useRef<StreamingAudioPlayer | null>(null)
  const fillerMsgIdRef = useRef<string | null>(null)

  useEffect(() => { isActiveRef.current = isActive }, [isActive])
  useEffect(() => {
    const el = chatScrollRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' })
  }, [messages, liveTranscript])
  useEffect(() => { loadMicrophones() }, [])

  const loadMicrophones = async () => {
    try {
      await navigator.mediaDevices.getUserMedia({ audio: true })
      const devices = await navigator.mediaDevices.enumerateDevices()
      setAvailableMics(devices.filter(d => d.kind === 'audioinput'))
    } catch (_) {}
  }

  const addDebug = useCallback((msg: string) => {
    const entry = `${new Date().toLocaleTimeString()} - ${msg}`
    console.log('[DEBUG]', entry)
    debugRef.current = [...debugRef.current.slice(-40), entry]
    setDebugLog([...debugRef.current])
  }, [])

  const addMessage = useCallback((
    role: 'user' | 'assistant',
    text: string,
    isFiller = false
  ) => {
    const id = generateId()
    setMessages(prev => [...prev, { id, role, text, timestamp: new Date(), isFiller }])
    return id
  }, [])

  const replaceFillerMessage = useCallback((realText: string) => {
    if (fillerMsgIdRef.current) {
      setMessages(prev =>
        prev.map(m =>
          m.id === fillerMsgIdRef.current
            ? { ...m, text: realText, isFiller: false }
            : m
        )
      )
      fillerMsgIdRef.current = null
    } else {
      addMessage('assistant', realText)
    }
  }, [addMessage])

  const onAudioDone = useCallback((audioId?: number) => {
    addDebug('Playback finished')
    greetingDoneRef.current = true
    muteMicRef.current = false
    setMicMuted(false)
    setIsThinking(false)
    setStatus('listening')
    wsRef.current?.send(JSON.stringify({ type: 'audio_done', audio_id: audioId }))
  }, [addDebug])

  const stopAudio = useCallback(() => {
    audioPlayerRef.current?.interrupt()
    muteMicRef.current = false
    setMicMuted(false)
    setIsThinking(false)
  }, [])

  const handleWsMessage = useCallback(async (event: MessageEvent) => {
    try {
      const message: WSMessage = JSON.parse(event.data)
      if (message.type !== 'ping') {
        addDebug(
          `← ${message.type}` +
          `${message.status ? ' ' + message.status : ''}` +
          `${message.text ? ' "' + message.text.slice(0, 30) + '"' : ''}`
        )
      }

      switch (message.type) {

        case 'status':
          setStatus(message.status as Status)
          if (message.status === 'processing') {
            setIsThinking(true)
          }
          if (message.status === 'speaking' || message.status === 'listening') {
            setIsThinking(false)
          }
          break

        case 'transcript':
          if (message.text?.trim()) clearHangupCountdown()
          if (message.speech_final || message.is_final) {
            setLiveTranscript('')
            if (message.text?.trim()) addMessage('user', message.text)
          } else {
            setLiveTranscript(message.text || '')
          }
          break

        case 'ai_response':
          if (message.text) {
            replaceFillerMessage(message.text)
            setIsThinking(false)
            const detectedLang = detectLanguageFromReply(message.text)
            if (detectedLang) {
              setCallSummary(prev => ({ ...prev, language: detectedLang }))
            }
          }
          break

        case 'call_summary':
          if (message.summary) {
            const incoming = message.summary
            setCallSummary(prev => ({
              ...prev,
              ...incoming,
              tags: Array.isArray(incoming.tags)
                ? incoming.tags.slice(0, 3)
                : prev.tags,
            }))
            if (incoming.name || incoming.phone || incoming.about || incoming.conclusion) {
              setHasSavedSummary(true)
            }
          }
          break

        case 'hangup_countdown': {
          const secs = message.seconds || 0
          clearHangupCountdown()
          if (secs > 0) {
            setHangupCountdown(secs)
            hangupTimerRef.current = window.setInterval(() => {
              setHangupCountdown(prev => {
                if (prev === null || prev <= 1) {
                  if (hangupTimerRef.current !== null) {
                    window.clearInterval(hangupTimerRef.current)
                    hangupTimerRef.current = null
                  }
                  return null
                }
                return prev - 1
              })
            }, 1000)
          }
          break
        }

        case 'call_ended':
          clearHangupCountdown()
          addDebug(
            message.reason === 'inactivity'
              ? 'Call ended (15s inactivity) — partial summary captured'
              : 'Call ended automatically — summary captured'
          )
          closeConnectionRef.current()
          break

        case 'audio_chunk': {
          if (message.audio && message.audio.length > 0) {
            if (!audioPlayerRef.current) {
              audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone)
            }

            const binary = atob(message.audio)
            const bytes = new Uint8Array(binary.length)
            for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)

            audioPlayerRef.current.addChunk(bytes, message.audio_id)

            if (!muteMicRef.current) {
              muteMicRef.current = true
              setMicMuted(true)
              addDebug('Mic muted — AI speaking')
            }
          }

          if (message.is_final) {
            addDebug('Final chunk received — flushing to speaker')
            setStatus('speaking')
            setIsThinking(false)
            await audioPlayerRef.current?.flush()
          }
          break
        }

        case 'error':
          addDebug(`Error: ${message.message}`)
          setError(message.message || 'Unknown error')
          setStatus('error')
          setIsThinking(false)
          muteMicRef.current = false
          setMicMuted(false)
          fillerMsgIdRef.current = null
          break

        case 'ping':
          wsRef.current?.send(JSON.stringify({ type: 'pong' }))
          break
      }
    } catch (err) { console.error('[WS]', err) }
  }, [addMessage, addDebug, onAudioDone, replaceFillerMessage, clearHangupCountdown])

  const connectWebSocket = useCallback(async (sessionId: string): Promise<void> => {
    const token = await getAccessToken()
    if (!token) {
      throw new Error('Session expired. Please log in again.')
    }
    return new Promise((resolve, reject) => {
      const wsBase = getWsBase()
      const url = `${wsBase}/ws/${sessionId}?token=${encodeURIComponent(token)}`
      addDebug(`Connecting: ${wsBase}/ws/${sessionId}`)
      const ws = new WebSocket(url)
      wsRef.current = ws
      let resolved = false

      ws.onopen = () => addDebug('WS connected')
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data)
          if (!resolved && msg.type === 'status' && msg.status === 'ready') {
            resolved = true
            addDebug('Backend ready!')
            ws.onmessage = handleWsMessage
            resolve()
          } else {
            handleWsMessage(event)
          }
        } catch (e) { console.error(e) }
      }
      ws.onerror = () => {
        if (!resolved) { resolved = true; reject(new Error('WS connection failed')) }
      }
      ws.onclose = (e) => {
        addDebug(`WS closed: ${e.code}`)
        if (!resolved) { resolved = true; reject(new Error('WS closed before ready')) }
      }
      setTimeout(() => {
        if (!resolved) { resolved = true; reject(new Error('WS timeout')) }
      }, 30000)
    })
  }, [handleWsMessage, addDebug])

  const setupMicrophone = useCallback(async () => {
    addDebug('Setting up microphone...')
    if (streamRef.current) streamRef.current.getTracks().forEach(t => t.stop())

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        deviceId: selectedMicId !== 'default' ? { exact: selectedMicId } : undefined,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        sampleRate: { ideal: 16000 },
      }
    })
    streamRef.current = stream

    const track = stream.getAudioTracks()[0]
    const nativeSampleRate = track.getSettings().sampleRate || 48000
    addDebug(`Mic: ${track.label} @ ${nativeSampleRate}Hz`)

    if (audioCtxRef.current) { try { await audioCtxRef.current.close() } catch (_) {} }
    const ctx = new (window.AudioContext || (window as any).webkitAudioContext)({ sampleRate: nativeSampleRate })
    audioCtxRef.current = ctx
    if (ctx.state === 'suspended') await ctx.resume()

    const micSource = ctx.createMediaStreamSource(stream)
    sourceRef.current = micSource

    const processor = ctx.createScriptProcessor(2048, 1, 1)
    processorRef.current = processor

    const targetSampleRate = 16000
    let chunkCount = 0
    let bargeFrames = 0

    processor.onaudioprocess = (e) => {
      const inputData = e.inputBuffer.getChannelData(0)

      let sumSq = 0
      for (let i = 0; i < inputData.length; i++) sumSq += inputData[i] * inputData[i]
      const rms = Math.sqrt(sumSq / inputData.length)
      setAudioLevel(rms)

      if (
        !wsRef.current ||
        wsRef.current.readyState !== WebSocket.OPEN ||
        !isActiveRef.current
      ) return

      const resampleRatio = targetSampleRate / ctx.sampleRate
      const outputLength = Math.round(inputData.length * resampleRatio)

      if (muteMicRef.current) {
        if (!greetingDoneRef.current || rms < 0.03) {
          bargeFrames = 0
          return
        }
        bargeFrames++
        if (bargeFrames < 16) return

        bargeFrames = 0
        muteMicRef.current = false
        setMicMuted(false)
        audioPlayerRef.current?.barge()
        wsRef.current.send(JSON.stringify({ type: 'interrupt' }))
        addDebug('Heard you over Priya — taking your answer')
      }

      const resampled = new Float32Array(outputLength)
      for (let i = 0; i < outputLength; i++) {
        const srcIdx = i / resampleRatio
        const idx0 = Math.floor(srcIdx)
        const idx1 = Math.min(idx0 + 1, inputData.length - 1)
        const t = srcIdx - idx0
        resampled[i] = inputData[idx0] * (1 - t) + inputData[idx1] * t
      }

      const int16 = new Int16Array(outputLength)
      for (let i = 0; i < outputLength; i++) {
        const clamped = Math.max(-1, Math.min(1, resampled[i]))
        int16[i] = clamped < 0 ? clamped * 32768 : clamped * 32767
      }

      wsRef.current.send(int16.buffer)
      chunkCount++
      if (chunkCount % 200 === 0) addDebug(`Sent ${chunkCount} chunks`)
    }

    micSource.connect(processor)
    processor.connect(ctx.destination)
    addDebug('Mic ready — speak now!')
  }, [selectedMicId, addDebug])

  const startSession = useCallback(async () => {
    try {
      setError(null)
      setStatus('connecting')
      setIsActive(true)
      isActiveRef.current = true
      setMessages([])
      setLiveTranscript('')
      setCallSummary(EMPTY_SUMMARY)
      setHasSavedSummary(false)
      setIsHistoryOpen(false)
      setSendStatus('idle')
      clearHangupCountdown()
      setIsEditingSummary(false)
      debugRef.current = []
      setDebugLog([])
      muteMicRef.current = false
      setMicMuted(false)
      greetingDoneRef.current = false
      setIsThinking(false)
      fillerMsgIdRef.current = null

      if (audioPlayerRef.current) { audioPlayerRef.current.interrupt() }
      audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone, (msg) => {
        addDebug(msg)
        setError(msg)
      })
      await audioPlayerRef.current.prime()

      const sessionId = generateId()
      addDebug(`Session: ${sessionId}`)
      await connectWebSocket(sessionId)
      await setupMicrophone()

      setStatus('listening')
      wsRef.current?.send(JSON.stringify({ type: 'start' }))
    } catch (err: any) {
      addDebug(`START FAILED: ${err.message}`)
      setError(err.message || 'Failed to start session')
      setStatus('error')
      setIsActive(false)
      isActiveRef.current = false
    }
  }, [connectWebSocket, setupMicrophone, addDebug, onAudioDone, clearHangupCountdown])

  const closeConnection = useCallback(() => {
    stopAudio()
    clearHangupCountdown()
    isActiveRef.current = false
    setIsActive(false)
    setIsThinking(false)
    fillerMsgIdRef.current = null

    if (processorRef.current) {
      try { processorRef.current.disconnect() } catch (_) {}
      processorRef.current.onaudioprocess = null
      processorRef.current = null
    }
    if (sourceRef.current) {
      try { sourceRef.current.disconnect() } catch (_) {}
      sourceRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
    if (audioCtxRef.current) {
      try { audioCtxRef.current.close() } catch (_) {}
      audioCtxRef.current = null
    }
    if (wsRef.current) {
      try { wsRef.current.close() } catch (_) {}
      wsRef.current = null
    }
    setStatus('idle')
    setLiveTranscript('')
    setAudioLevel(0)
    setMicMuted(false)
    addDebug('Session stopped')
  }, [stopAudio, clearHangupCountdown, addDebug])

  useEffect(() => { closeConnectionRef.current = closeConnection }, [closeConnection])

  const stopSession = useCallback(() => {
    stopAudio()
    isActiveRef.current = false
    setIsActive(false)
    setIsThinking(false)
    if (processorRef.current) {
      try { processorRef.current.disconnect() } catch (_) {}
      processorRef.current.onaudioprocess = null
      processorRef.current = null
    }
    if (sourceRef.current) {
      try { sourceRef.current.disconnect() } catch (_) {}
      sourceRef.current = null
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach(t => t.stop())
      streamRef.current = null
    }
    if (audioCtxRef.current) {
      try { audioCtxRef.current.close() } catch (_) {}
      audioCtxRef.current = null
    }

    const ws = wsRef.current
    if (ws && ws.readyState === WebSocket.OPEN) {
      try {
        ws.send(JSON.stringify({ type: 'stop' }))
      } catch (_) {}
      setTimeout(() => {
        if (wsRef.current === ws) closeConnection()
      }, 4000)
    } else {
      closeConnection()
    }
  }, [stopAudio, closeConnection])

  const interrupt = useCallback(() => {
    stopAudio()
    clearHangupCountdown()
    fillerMsgIdRef.current = null
    setIsThinking(false)
    audioPlayerRef.current?.reset()
    audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone, (msg) => {
      addDebug(msg)
      setError(msg)
    })
    audioPlayerRef.current.prime()
    wsRef.current?.send(JSON.stringify({ type: 'interrupt' }))
    setStatus('listening')
    addDebug('Interrupted by user')
  }, [stopAudio, clearHangupCountdown, addDebug, onAudioDone])

  useEffect(() => { return () => { stopSession() } }, [])

  const statusConfig: Record<Status, {
    label: string; color: string; dot: string; ring: string
  }> = {
    idle:       { label: 'Idle',          color: 'text-gray-400',   dot: 'bg-gray-400',   ring: '' },
    connecting: { label: 'Connecting...', color: 'text-yellow-400', dot: 'bg-yellow-400', ring: 'ring-yellow-500/30' },
    ready:      { label: 'Ready',         color: 'text-blue-400',   dot: 'bg-blue-400',   ring: 'ring-blue-500/30' },
    listening:  { label: 'Listening...',  color: 'text-purple-400', dot: 'bg-purple-400', ring: 'ring-purple-500/40' },
    processing: { label: 'Thinking...',   color: 'text-orange-400', dot: 'bg-orange-400', ring: 'ring-orange-500/30' },
    speaking:   { label: 'Speaking...',   color: 'text-green-400',  dot: 'bg-green-400',  ring: 'ring-green-500/40' },
    error:      { label: 'Error',         color: 'text-red-500',    dot: 'bg-red-500',    ring: 'ring-red-500/30' },
  }

  const { label: statusLabel } = statusConfig[status]

  const historyBtnClass = isHistoryOpen
    ? 'history-btn is-open'
    : hasSavedSummary
    ? 'history-btn is-glowing'
    : 'history-btn'

  return (
    <>
      {showEntryGate && (
        <EntryGateOverlay
          onOpenReadme={() => {
            setShowEntryGate(false)
            setShowReadmeModal(true)
          }}
        />
      )}

      {showReadmeModal && (
        <JudgeReadmeModal onClose={() => setShowReadmeModal(false)} />
      )}

      {showMicConfirm && (
        <MicConfirmModal
          onOpenReadmeNo={() => {
            setShowMicConfirm(false)
            setShowReadmeModal(true)
          }}
          onConfirmYes={() => {
            setHasConfirmedReadme(true)
            setShowMicConfirm(false)
            if (!hasSelectedMic) {
              setShowMicSelectModal(true)
            } else {
              startSession()
            }
          }}
        />
      )}

      {showMicSelectModal && (
        <MicSelectModal
          onSelectFromDropdown={() => {
            setShowMicSelectModal(false)
            setIsMicDropdownOpen(true)
          }}
          onUseDefaultAndStart={() => {
            setHasSelectedMic(true)
            setShowMicSelectModal(false)
            startSession()
          }}
        />
      )}

      {!showDatabasePage && (
        <DemoFaqSidebar isOpen={isFaqOpen} onToggle={setIsFaqOpen} />
      )}

      {!showDatabasePage && (
        <DemoFaqSidebar isOpen={isFaqOpen} onToggle={setIsFaqOpen} />
      )}

      {showDatabasePage && <CallDatabasePage onBack={closeDatabasePage} />}
      <div className={`${showDatabasePage ? 'hidden' : 'flex'} min-h-screen bg-[#0B0F14] text-[#FDFBF7] overflow-hidden font-sans selection:bg-[#A7F3D0]/30`}>
      
      {/* ── Main Layout (Left: Core, Right: Debug Slide-out) ── */}
      <div className="flex-1 flex flex-col h-screen transition-all duration-300">
        
        {/* ── Header ── */}
        <header className="px-6 py-5 flex items-center justify-between border-b border-[#1F2937] bg-[#0B0F14]/80 backdrop-blur-md z-10">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-[10px] bg-[#0B0F14] border border-[#3EB489]/50 flex items-center justify-center text-[#A7F3D0] shadow-[0_0_15px_rgba(62,180,137,0.4)]">
              <Headphones size={20} />
            </div>
            <div>
              <h1 className="water-title">JAAGRUTHSAI REDDY J P - AI VOICE RECEPTIONIST</h1>
              <p className="text-[12px] text-[#A7F3D0]/60 font-medium tracking-widest uppercase">System Online</p>
            </div>
          </div>
          
          <div className="flex items-center gap-3">
            {/* Reopen Judge README anytime */}
            <button
              type="button"
              onClick={() => setShowReadmeModal(true)}
              className="hg-header-readme-btn"
              title="Open Judge README Guide"
            >
              <BookOpen size={13} />
              <span>README</span>
            </button>

            {isOwner && (
              <button
                type="button"
                onClick={onOpenViewers}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-[#22e5d0]/40 bg-[#22e5d0]/10 text-[#A7F3D0] text-[12px] font-semibold hover:bg-[#22e5d0]/20 transition-all"
                title="Open Owner Viewers Panel"
              >
                <Users size={14} />
                <span>Viewers</span>
              </button>
            )}

            {/* Open Call Database page */}
            <button
              type="button"
              onClick={openDatabasePage}
              className="p-2 rounded-full border border-[#1F2937] bg-[#111827] text-gray-400 hover:text-[#A7F3D0] hover:border-[#22e5d0]/50 hover:shadow-[0_0_14px_rgba(34,229,208,0.28)] transition-all"
              title="Open Call Database"
              aria-label="Open Call Database"
            >
              <Database size={15} />
            </button>

            <button
              type="button"
              onClick={onSignOut}
              className="p-2 rounded-full border border-[#1F2937] bg-[#111827] text-gray-400 hover:text-red-300 hover:border-red-400/50 transition-all"
              title={`Sign out (${profile.email})`}
              aria-label="Sign out"
            >
              <LogOut size={15} />
            </button>

            {/* INFO button — stays unlit until call info saves, glows once saved */}
            <button
              type="button"
              onClick={() => setIsHistoryOpen(prev => !prev)}
              className={historyBtnClass}
              title={isHistoryOpen ? 'Hide Call Summary' : 'Open Call Summary'}
              aria-expanded={isHistoryOpen}
            >
              <User size={14} />
              <span>INFO</span>
              {hasSavedSummary && !isHistoryOpen && (
                <span className="w-1.5 h-1.5 rounded-full bg-[#22e5d0] animate-ping" />
              )}
            </button>

            <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-[12px] font-medium transition-colors ${
              status === 'idle' ? 'bg-[#111827] border-[#1F2937] text-gray-400' :
              status === 'connecting' ? 'bg-yellow-500/10 border-yellow-500/20 text-yellow-400' :
              status === 'error' ? 'bg-red-500/10 border-red-500/20 text-red-400' :
              'bg-[#A7F3D0]/10 border-[#3EB489]/20 text-[#A7F3D0]'
            }`}>
              {status !== 'idle' && status !== 'error' && (
                <div className="w-1.5 h-1.5 rounded-full bg-[#A7F3D0] animate-pulse" />
              )}
              {statusLabel}
            </div>
            
            <button
              onClick={() => setIsDebugOpen(!isDebugOpen)}
              className={`p-2 rounded-lg border transition-all ${isDebugOpen ? 'bg-[#1F2937] border-[#374151] text-[#FDFBF7]' : 'bg-[#111827] border-[#1F2937] text-gray-400 hover:text-[#FDFBF7] hover:border-[#374151]'}`}
              title="Toggle Debug Logs"
            >
              <TerminalSquare size={18} />
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto w-full max-w-5xl mx-auto px-4 py-5 flex flex-col gap-4">
          
          {/* ── Error Banner ── */}
          {error && (
            <div className="bg-red-500/10 border border-red-500/20 rounded-[14px] px-5 py-4 flex items-center justify-between text-sm text-red-200">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="text-red-400 hover:text-red-300 transition-colors">✕</button>
            </div>
          )}

          {/* ── Top Controls ── */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 shrink-0">
            
            {/* Mic Dropdown */}
            <div className="relative">
              <label className="block text-[11px] uppercase tracking-wider text-[#9CA3AF] mb-2 font-semibold">Microphone Source</label>
              <button
                onClick={() => !isActive && setIsMicDropdownOpen(!isMicDropdownOpen)}
                disabled={isActive}
                className="w-full bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[10px] px-4 py-3 flex items-center justify-between text-sm text-[#FDFBF7] hover:border-[#374151] transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
              >
                <div className="flex items-center gap-3">
                  <Mic size={16} className="text-[#9CA3AF] group-hover:text-[#FDFBF7] transition-colors" />
                  <span className="truncate">
                    {availableMics.find(m => m.deviceId === selectedMicId)?.label || "Default Microphone"}
                  </span>
                </div>
                <ChevronDown size={16} className={`text-[#9CA3AF] transition-transform duration-300 ${isMicDropdownOpen ? 'rotate-180' : ''}`} />
              </button>
              
              {isMicDropdownOpen && !isActive && (
                <div className="absolute top-[calc(100%+8px)] left-0 w-full bg-[#111827] border border-[#1F2937] rounded-[10px] shadow-xl z-20 overflow-hidden py-1 animate-in fade-in slide-in-from-top-2 duration-200">
                  <button
                    onClick={() => { setSelectedMicId('default'); setHasSelectedMic(true); setIsMicDropdownOpen(false) }}
                    className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#1F2937] hover:text-[#FDFBF7] transition-colors"
                  >
                    Default Microphone
                  </button>
                  {availableMics.map(mic => (
                    <button
                      key={mic.deviceId}
                      onClick={() => { setSelectedMicId(mic.deviceId); setHasSelectedMic(true); setIsMicDropdownOpen(false) }}
                      className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#1F2937] hover:text-[#FDFBF7] transition-colors truncate"
                    >
                      {mic.label || `Microphone ${mic.deviceId.slice(0, 8)}`}
                    </button>
                  ))}
                </div>
              )}
              <p className="text-[11px] text-[#9CA3AF] mt-2">Using a Bluetooth device? Select it here for clearer audio.</p>
            </div>

            {/* Voice Control Node */}
            <div className="bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[14px] p-5 flex items-center justify-between gap-3 relative overflow-hidden transition-shadow">
              <div className="min-w-0 flex-1">
                <label className="block text-[11px] uppercase tracking-wider text-[#9CA3AF] mb-1 font-semibold">Connection Matrix</label>
                <p className="text-sm font-medium text-[#FDFBF7] mb-2">
                  {!isActive && "System idle. Click to connect."}
                  {status === 'connecting' && "Establishing secure line..."}
                  {status === 'listening' && (micMuted ? "AI speaking..." : "Listening... go ahead")}
                  {status === 'processing' && "Synthesizing response..."}
                  {status === 'speaking' && "AI speaking... interrupt anytime"}
                </p>

                {isActive && (
                  <div className="flex items-center gap-1.5 h-6" aria-label="Voice activity waveform">
                    {[0.45, 0.8, 1.0, 0.75, 1.0, 0.7, 0.45].map((weight, idx) => {
                      const aiTalking = status === 'speaking' || micMuted
                      const thinking = status === 'processing' || status === 'connecting'
                      const micHeight = Math.min(22, Math.max(4, Math.round(audioLevel * 320 * weight)))

                      return (
                        <span
                          key={idx}
                          className={`w-[4px] rounded-full transition-[height] duration-75 ${
                            aiTalking
                              ? 'bg-[#22e5d0] shadow-[0_0_8px_rgba(34,229,208,0.75)] sound-bar h-5'
                              : thinking
                              ? 'bg-[#a78bfa]/80 shadow-[0_0_6px_rgba(167,139,250,0.5)] animate-pulse'
                              : 'bg-[#A7F3D0] shadow-[0_0_8px_rgba(62,180,137,0.6)]'
                          }`}
                          style={
                            aiTalking
                              ? { animationDelay: `${idx * 0.09}s` }
                              : thinking
                              ? { height: `${Math.round(8 + weight * 6)}px`, animationDelay: `${idx * 0.12}s` }
                              : { height: `${micHeight}px` }
                          }
                        />
                      )
                    })}
                  </div>
                )}

                {hangupCountdown !== null && (
                  <div className="mt-2 inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-400/35 text-[11px] font-medium text-emerald-200">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping shrink-0" />
                    <span>Ending call in {hangupCountdown}s · Saving summary...</span>
                  </div>
                )}
              </div>
              
              <div className="relative flex items-center justify-center w-14 h-14">
                {status === 'listening' && <div className="absolute inset-0 rounded-full border-2 border-[#A7F3D0]/60 shadow-[0_0_15px_#3EB489] blur-[1px] animate-[ping_2s_ease-out_infinite]" />}
                <button
                  onClick={() => {
                    setIsFaqOpen(false)
                    setMicBurst(true)
                    setTimeout(() => setMicBurst(false), 400)
                    if (isActive) {
                      stopSession()
                    } else if (!hasConfirmedReadme) {
                      setShowMicConfirm(true)
                    } else if (!hasSelectedMic) {
                      setShowMicSelectModal(true)
                    } else {
                      startSession()
                    }
                  }}
                  disabled={status === 'connecting'}
                  className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-all duration-300 disabled:opacity-50 ${micBurst ? "mic-burst" : ""} ${
                    isActive 
                      ? 'bg-[#0A2540] text-[#A7F3D0] border border-[#3EB489]/50 shadow-[0_0_20px_rgba(62,180,137,0.5)] hover:bg-[#0f3459]' 
                      : 'bg-[#1F2937] text-[#FDFBF7] hover:bg-[#374151]'
                  }`}
                >
                  {status === 'connecting' || status === 'processing' ? (
                    <Activity className="w-5 h-5 animate-pulse" />
                  ) : isActive ? (
                     <div className="w-3.5 h-3.5 rounded-[2px] bg-red-500" />
                  ) : (
                    <Mic className="w-5 h-5" />
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* ── Conversation Thread ── */}
          <style>{`
            .magic-box {
              position: relative;
              display: flex;
              flex: 1 1 0;
              min-height: 260px;
              width: 100%;
              isolation: isolate;
              margin-top: 0.25rem;
              border-radius: 16px;
            }
            .magic-box.is-history-open {
              flex: 0 0 auto;
              min-height: 380px;
            }
            .poda-white, .poda-border, .poda-darkBorderBg, .poda-glow {
              height: 100%;
              width: 100%;
              position: absolute;
              overflow: hidden;
              z-index: -1;
              border-radius: 16px;
            }
            .poda-white { filter: blur(2px); inset: 2px; }
            .poda-border { filter: blur(0.5px); inset: 1px; }
            .poda-darkBorderBg { filter: blur(3px); inset: 0; }
            .poda-glow { filter: blur(30px); opacity: 0.4; inset: 0; }
            
            .poda-white::before, .poda-border::before, .poda-darkBorderBg::before, .poda-glow::before {
              content: "";
              z-index: -2;
              text-align: center;
              top: 50%;
              left: 50%;
              position: absolute;
              width: 2500px;
              height: 2500px;
              background-repeat: no-repeat;
              background-position: 0 0;
              transition: all 2s;
            }
            
            .poda-white::before {
              transform: translate(-50%, -50%) rotate(83deg);
              filter: brightness(1.4);
              background-image: conic-gradient(rgba(0, 0, 0, 0) 0%, #a099d8, rgba(0, 0, 0, 0) 8%, rgba(0, 0, 0, 0) 50%, #dfa2da, rgba(0, 0, 0, 0) 58%);
              animation: podaRotate1 4s linear infinite;
            }
            .poda-border::before {
              transform: translate(-50%, -50%) rotate(70deg);
              filter: brightness(1.3);
              background-image: conic-gradient(#1c191c, #402fb5 5%, #1c191c 14%, #1c191c 50%, #cf30aa 60%, #1c191c 64%);
              animation: podaRotate2 4s 0.1s linear infinite;
            }
            .poda-darkBorderBg::before {
              transform: translate(-50%, -50%) rotate(82deg);
              background-image: conic-gradient(rgba(0, 0, 0, 0), #18116a, rgba(0, 0, 0, 0) 10%, rgba(0, 0, 0, 0) 50%, #6e1b60, rgba(0, 0, 0, 0) 60%);
              animation: podaRotate3 4s linear infinite;
            }
            .poda-glow::before {
              transform: translate(-50%, -50%) rotate(60deg);
              background-image: conic-gradient(#000, #402fb5 5%, #000 38%, #000 50%, #cf30aa 60%, #000 87%);
              animation: podaRotate4 4s 0.3s linear infinite;
            }
            
            @keyframes podaRotate1 { 100% { transform: translate(-50%, -50%) rotate(443deg); } }
            @keyframes podaRotate2 { 100% { transform: translate(-50%, -50%) rotate(430deg); } }
            @keyframes podaRotate3 { 100% { transform: translate(-50%, -50%) rotate(442deg); } }
            @keyframes podaRotate4 { 100% { transform: translate(-50%, -50%) rotate(420deg); } }
            .m2 {
              position: relative;
              width: 28px;
              height: 28px;
              background: linear-gradient(135deg, #1e1e24 10%, #050505 60%);
              display: flex;
              align-items: center;
              justify-content: center;
              user-select: none;
              animation: m2-gradient-shift 5s ease-in-out infinite;
              background-size: 200% 200%;
              border-radius: 6px;
            }
            .m2 .logo {
              display: inline-block;
              vertical-align: baseline;
              user-select: none;
              font-size: 11px;
              color: white;
              background-image: linear-gradient(to right, #626262, #fff);
              -webkit-text-fill-color: transparent;
              -webkit-background-clip: text;
              font-weight: bold;
            }
            .m2::before, .m2::after {
              --size: 4px;
              content: "";
              position: absolute;
              top: calc(var(--size) / -2);
              left: calc(var(--size) / -2);
              width: calc(100% + var(--size));
              height: calc(100% + var(--size));
              background: radial-gradient(circle at 0 0, hsl(27deg 93% 60%), transparent),
                radial-gradient(circle at 100% 0, #00a6ff, transparent),
                radial-gradient(circle at 0 100%, #ff0056, transparent),
                radial-gradient(circle at 100% 100%, #6500ff, transparent);
              border-radius: 8px;
            }
            .m2::after {
              --size: 1px;
              z-index: -1;
            }
            .m2::before {
              --size: 6px;
              z-index: -2;
              filter: blur(3px);
              animation: m2-blur-animation 3s ease-in-out alternate infinite;
            }
            @keyframes m2-blur-animation {
              to { filter: blur(5px); transform: scale(1.05); }
            }
            @keyframes m2-gradient-shift {
              0% { background-position: 0% 50%; }
              50% { background-position: 100% 50%; }
              100% { background-position: 0% 50%; }
            }
          `}</style>
          
          <div className={`magic-box group ${isHistoryOpen ? 'is-history-open' : ''}`}>
            <div className="poda-glow"></div>
            <div className="poda-darkBorderBg"></div>
            <div className="poda-border"></div>
            <div className="poda-white"></div>
            
            <div className="bg-[#111827] flex flex-col flex-1 min-h-0 relative z-10 overflow-hidden rounded-[14px] m-[1.5px]">
            <div className="px-5 py-4 border-b border-[#1F2937] flex flex-wrap items-center justify-between gap-2 bg-[#111827] shrink-0">
          <span className="text-sm font-semibold tracking-wide text-[#FDFBF7] flex flex-wrap items-center gap-x-3 gap-y-1">
            <div className="m2"><span className="logo">AI</span></div>
            <span>Live Thread</span>
            <span className="text-[11px] font-normal tracking-normal text-amber-300/90">
              · Please speak clearly — the system may occasionally get your name wrong.
            </span>
          </span>
                <div className="flex gap-2">
                  <button 
                    onClick={copyConversation}
                    disabled={messages.length === 0}
                    className="px-3 py-1.5 rounded-md text-[12px] font-medium text-gray-400 hover:text-[#FDFBF7] hover:bg-[#1F2937] transition-all flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {showCopyToast ? <CheckCircle2 size={13} className="text-[#A7F3D0]" /> : <ClipboardCopy size={13} />}
                    {showCopyToast ? "Copied neatly ✨" : "Copy Log"}
                  </button>
                  {messages.length > 0 && (
                    <button onClick={clearAll} className="px-3 py-1.5 rounded-md text-[12px] font-medium text-gray-400 hover:text-red-400 hover:bg-red-500/10 transition-all">Clear</button>
                  )}
                </div>
              </div>

              <div className={`thread-body ${isHistoryOpen ? 'is-history-open' : ''}`}>
                <div className="thread-chat-col">
                  <div className="thread-chat" ref={chatScrollRef}>
                    {messages.length === 0 && (
                      <div className="h-full flex flex-col items-center justify-center opacity-50 select-none">
                        <Headphones size={32} className="mb-3 text-gray-600" />
                        <p className="text-sm text-gray-400 font-medium tracking-wide">Ready when you are. Let's help someone smile today.</p>
                      </div>
                    )}

                    {messages.map(msg => (
                      <div key={msg.id} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                        <div className={`max-w-[80%] rounded-[14px] px-4 py-3 text-[14px] leading-[1.6] shadow-sm border ${
                          msg.role === 'user'
                            ? 'bg-[#0A2540] text-[#FDFBF7] border-[#123b63] rounded-tr-sm'
                            : msg.isFiller
                            ? 'bg-[#111827] text-gray-400 italic border-[#1F2937] rounded-tl-sm'
                            : 'bg-[#1F2937] text-gray-100 border-[#374151] rounded-tl-sm'
                        }`}>
                          {msg.isFiller ? (
                            <span className="flex items-center gap-2">
                              {msg.text}
                              <span className="flex gap-[3px] ml-1">
                                {[0, 1, 2].map(i => (
                                  <span key={i} className="w-[3px] h-[3px] rounded-full bg-gray-500 animate-[bounce_1s_infinite]" style={{ animationDelay: `${i * 0.15}s` }} />
                                ))}
                              </span>
                            </span>
                          ) : (
                            msg.text
                          )}
                        </div>
                        <span className="text-[10px] text-gray-600 font-medium mt-1.5 px-1">
                          {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </span>
                      </div>
                    ))}

                    {isThinking && !messages.some(m => m.isFiller) && (
                      <div className="flex justify-start">
                        <div className="bg-[#111827] border border-[#1F2937] rounded-[14px] rounded-tl-sm px-4 py-3 text-[14px] flex items-center gap-3">
                          <span className="text-gray-400">Processing</span>
                          <span className="flex gap-1.5">
                            {[0, 1, 2].map(i => (
                              <span key={i} className="w-1.5 h-1.5 rounded-full bg-[#A7F3D0]/70 animate-[bounce_1.2s_infinite]" style={{ animationDelay: `${i * 0.2}s` }} />
                            ))}
                          </span>
                        </div>
                      </div>
                    )}

                    {liveTranscript && (
                      <div className="flex justify-end">
                        <div className="max-w-[80%] rounded-[14px] rounded-tr-sm px-4 py-3 bg-[#0A2540]/50 border border-[#0A2540] text-[14px] text-gray-300 italic flex items-center gap-3">
                          {liveTranscript}
                          <div className="flex gap-1 shrink-0">
                            {[0, 1, 2].map(i => (
                              <div key={i} className="w-1 h-1 rounded-full bg-[#A7F3D0]/50 animate-[bounce_1s_infinite]" style={{ animationDelay: `${i * 0.15}s` }} />
                            ))}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                <div className={`cs-drawer ${isHistoryOpen ? 'open' : ''}`} aria-hidden={!isHistoryOpen}>
                  <CallSummaryPanel
                    summary={callSummary}
                    status={sendStatus}
                    live={isActive}
                    onSend={handleSendToOwner}
                    onEdit={openEditSummary}
                  />
                </div>
              </div>
            </div>
          </div>
          
          <div className={`text-center w-full shrink-0 ${isHistoryOpen ? 'mt-4 pb-4' : 'mt-1 pb-1'}`}>
            <p className={`text-[12px] font-bold tracking-widest transition-all duration-1000 ${
              quoteIdx % 4 === 0 ? 'text-[#3EB489] drop-shadow-[0_0_8px_#3EB489]' :
              quoteIdx % 4 === 1 ? 'text-[#FF00FF] drop-shadow-[0_0_8px_#FF00FF]' :
              quoteIdx % 4 === 2 ? 'text-[#00FFFF] drop-shadow-[0_0_8px_#00FFFF]' :
              'text-[#FFFF00] drop-shadow-[0_0_8px_#FFFF00]'
            }`}>"{QUOTES[quoteIdx]}"</p>
          </div>

        </main>
      </div>

      {/* ── Edit Call Summary Modal ── */}
      {isEditingSummary && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <form
            onSubmit={saveEditSummary}
            className="w-full max-w-md rounded-2xl bg-[#0e1c27] border border-[#22e5d0]/35 p-5 shadow-2xl space-y-3"
          >
            <div className="flex items-center justify-between pb-2 border-b border-white/10">
              <h2 className="text-sm font-semibold text-[#f4f8fd]">Edit Call Summary</h2>
              <button
                type="button"
                onClick={() => setIsEditingSummary(false)}
                className="text-gray-400 hover:text-white text-sm"
              >
                ✕
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-[#8ea0bb] mb-1">Name</label>
                <input
                  value={editDraft.name}
                  onChange={e => setEditDraft(d => ({ ...d, name: e.target.value }))}
                  className="w-full rounded-lg bg-[#0a111f] border border-white/10 px-3 py-2 text-xs text-white focus:outline-none focus:border-[#22e5d0]"
                  placeholder="Caller name"
                />
              </div>
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-[#8ea0bb] mb-1">Phone</label>
                <input
                  value={editDraft.phone}
                  onChange={e => setEditDraft(d => ({ ...d, phone: e.target.value }))}
                  className="w-full rounded-lg bg-[#0a111f] border border-white/10 px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-[#22e5d0]"
                  placeholder="+91 98765 43210"
                />
              </div>
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#8ea0bb] mb-1">Language</label>
              <input
                value={editDraft.language}
                onChange={e => setEditDraft(d => ({ ...d, language: e.target.value }))}
                className="w-full rounded-lg bg-[#0a111f] border border-white/10 px-3 py-2 text-xs text-white focus:outline-none focus:border-[#22e5d0]"
                placeholder="తెలుగు / English"
              />
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#8ea0bb] mb-1">About</label>
              <textarea
                rows={2}
                value={editDraft.about}
                onChange={e => setEditDraft(d => ({ ...d, about: e.target.value }))}
                className="w-full rounded-lg bg-[#0a111f] border border-white/10 px-3 py-2 text-xs text-white focus:outline-none focus:border-[#22e5d0]"
                placeholder="What the caller asked about"
              />
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#5eead4] mb-1">Conclusion</label>
              <textarea
                rows={2}
                value={editDraft.conclusion}
                onChange={e => setEditDraft(d => ({ ...d, conclusion: e.target.value }))}
                className="w-full rounded-lg bg-[#0a111f] border border-[#22e5d0]/30 px-3 py-2 text-xs text-white focus:outline-none focus:border-[#22e5d0]"
                placeholder="Outcome & next step"
              />
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#8ea0bb] mb-1">Tags (max 3, comma-separated)</label>
              <input
                value={editTagsInput}
                onChange={e => setEditTagsInput(e.target.value)}
                className="w-full rounded-lg bg-[#0a111f] border border-white/10 px-3 py-2 text-xs text-white focus:outline-none focus:border-[#22e5d0]"
                placeholder="Enquiry, Callback, Positive"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setIsEditingSummary(false)}
                className="px-3.5 py-2 rounded-lg text-xs text-gray-300 border border-white/10 hover:bg-white/5"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#25d366] text-[#052e16] hover:brightness-110"
              >
                Save Summary
              </button>
            </div>
          </form>
        </div>
      )}

      {/* ── Debug Drawer ── */}
      <div className={`fixed top-0 right-0 h-full w-80 bg-[#0B0F14] border-l border-[#1F2937] shadow-2xl transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] z-50 flex flex-col ${isDebugOpen ? 'translate-x-0' : 'translate-x-full'}`}>
        <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between">
          <span className="text-sm font-semibold tracking-wide text-[#FDFBF7] flex items-center gap-2">
            <TerminalSquare size={16} className="text-[#9CA3AF]" /> System Logs
          </span>
          <div className="flex gap-2">
            <button onClick={() => { debugRef.current = []; setDebugLog([]) }} className="text-[12px] text-gray-500 hover:text-gray-300 px-2">Clear</button>
            <button onClick={() => setIsDebugOpen(false)} className="text-[12px] text-gray-500 hover:text-[#FDFBF7] px-2 text-lg leading-none">✕</button>
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-4 space-y-2.5 bg-[#080B0F]">
          {debugLog.length === 0 && <p className="text-[11px] text-gray-600 font-mono">Awaiting system events...</p>}
          {debugLog.map((log, i) => (
            <div key={i} className="text-[11px] font-mono leading-[1.5] border-b border-[#1F2937]/30 pb-2">
               <span className="text-gray-600 mr-2">{log.slice(0, 11)}</span>
               <span className={`${
                log.includes('Error') || log.includes('FAIL') ? 'text-red-400' :
                log.includes('ready') || log.includes('connected') ? 'text-[#A7F3D0]' :
                log.includes('filler') || log.includes('thinking') ? 'text-yellow-500' :
                log.includes('chunk') || log.includes('Sent') ? 'text-gray-400' :
                'text-blue-300'
               }`}>
                 {log.slice(14)}
               </span>
            </div>
          ))}
        </div>
      </div>

    </div>
    </>
  )
}

export default VoiceAssistant