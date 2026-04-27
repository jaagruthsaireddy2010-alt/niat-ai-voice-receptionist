import React, { useState, useEffect, useRef, useCallback } from 'react'
import { Mic, ChevronDown, TerminalSquare, ClipboardCopy, CheckCircle2, Headphones, Activity } from 'lucide-react'

type Status = 'idle' | 'connecting' | 'ready' | 'listening' | 'processing' | 'speaking' | 'error'

interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  timestamp: Date
  isFiller?: boolean   // NEW: marks filler phrases so they show differently
}

interface WSMessage {
  type: string
  status?: string
  text?: string
  is_final?: boolean
  speech_final?: boolean
  audio?: string
  message?: string
}

const generateId = () => `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`

// ─────────────────────────────────────────────────────
// Streaming Audio Player
// Collects MP3 chunks, decodes them, plays sequentially.
// Starts playing immediately on first chunk - no waiting.
// ─────────────────────────────────────────────────────
class StreamingAudioPlayer {
  private ctx: AudioContext | null = null
  private rawChunks: Uint8Array[] = []
  private playing = false
  private interrupted = false
  private onDone: (() => void) | null = null
  private activeSources: Set<AudioBufferSourceNode> = new Set()
  private nextStartTime = 0
  private pendingFlushes = 0

  constructor(onDone: () => void) {
    this.onDone = onDone
  }

  private getCtx(): AudioContext {
    if (!this.ctx || this.ctx.state === 'closed') {
      this.ctx = new (window.AudioContext || (window as any).webkitAudioContext)()
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume()
    }
    return this.ctx
  }

  addChunk(bytes: Uint8Array) {
    if (this.interrupted) return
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
      const audioBuffer = await ctx.decodeAudioData(combined.buffer.slice(0))
      if (this.interrupted) { this.pendingFlushes--; return }
      this._playBuffer(audioBuffer)
    } catch (e) {
      console.error('[Audio] decode error', e)
      this.pendingFlushes--
      this._checkDone()
    }
  }

  private _playBuffer(audioBuffer: AudioBuffer) {
    if (this.interrupted) { this.pendingFlushes--; this._checkDone(); return }
    const ctx = this.getCtx()

    const now = ctx.currentTime
    const startAt = Math.max(now, this.nextStartTime)
    this.nextStartTime = startAt + audioBuffer.duration / 1.25

    const source = ctx.createBufferSource()
    this.activeSources.add(source)
    source.buffer = audioBuffer
    source.playbackRate.value = 1.25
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
      this.onDone?.()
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

  reset() {
    this.interrupted = false
    this.playing = false
    this.rawChunks = []
    this.pendingFlushes = 0
    this.nextStartTime = 0
  }

  isPlaying() { return this.playing }
}


const VoiceAssistant: React.FC = () => {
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

  // ── NEW: tracks whether backend is generating (filler animation) ──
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

  const copyConversation = useCallback(() => {
    if (messages.length === 0) return
    const txt = messages.map(m => `${m.role === 'user' ? 'User' : 'AI'}: ${m.text}`).join('\n\n')
    navigator.clipboard.writeText(txt)
    setShowCopyToast(true)
    setTimeout(() => setShowCopyToast(false), 2500)
  }, [messages])


  const wsRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const processorRef = useRef<ScriptProcessorNode | null>(null)
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const isActiveRef = useRef(false)
  const debugRef = useRef<string[]>([])
  const muteMicRef = useRef(false)
  const audioPlayerRef = useRef<StreamingAudioPlayer | null>(null)

  // ── NEW: track current filler message id so we can replace it ──
  const fillerMsgIdRef = useRef<string | null>(null)

  useEffect(() => { isActiveRef.current = isActive }, [isActive])
  useEffect(() => { messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, liveTranscript])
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

  // ── NEW: replace a filler message with the real response ──────────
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

  const onAudioDone = useCallback(() => {
    addDebug('Playback finished')
    muteMicRef.current = false
    setMicMuted(false)
    setIsThinking(false)   // NEW: stop thinking animation
    setStatus('listening')
    wsRef.current?.send(JSON.stringify({ type: 'audio_done' }))
  }, [addDebug])

  const stopAudio = useCallback(() => {
    audioPlayerRef.current?.interrupt()
    muteMicRef.current = false
    setMicMuted(false)
    setIsThinking(false)   // NEW: stop thinking animation on interrupt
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

          // ── NEW: show thinking animation when processing starts ──
          if (message.status === 'processing') {
            setIsThinking(true)
          }
          // ── NEW: stop thinking animation when speaking starts ────
          if (message.status === 'speaking' || message.status === 'listening') {
            setIsThinking(false)
          }
          break

        case 'transcript':
          if (message.speech_final || message.is_final) {
            setLiveTranscript('')
            if (message.text?.trim()) addMessage('user', message.text)
          } else {
            setLiveTranscript(message.text || '')
          }
          break

        case 'ai_response':
          // ── NEW: replace filler with real text, or add normally ──
          if (message.text) {
            replaceFillerMessage(message.text)
            setIsThinking(false)
          }
          break

        case 'audio_chunk': {
          if (message.audio && message.audio.length > 0) {
            if (!audioPlayerRef.current) {
              audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone)
            }

            const binary = atob(message.audio)
            const bytes = new Uint8Array(binary.length)
            for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)

            audioPlayerRef.current.addChunk(bytes)

            if (!muteMicRef.current) {
              muteMicRef.current = true
              setMicMuted(true)
              addDebug('Mic muted — AI speaking')
            }
          }

          if (message.is_final) {
            addDebug('Final chunk received — flushing to speaker')
            setStatus('speaking')
            setIsThinking(false)   // NEW: stop thinking once audio arrives
            await audioPlayerRef.current?.flush()
          }
          break
        }

        case 'error':
          addDebug(`Error: ${message.message}`)
          setError(message.message || 'Unknown error')
          setStatus('error')
          setIsThinking(false)   // NEW: stop thinking on error
          muteMicRef.current = false
          setMicMuted(false)
          fillerMsgIdRef.current = null
          break

        case 'ping':
          wsRef.current?.send(JSON.stringify({ type: 'pong' }))
          break
      }
    } catch (err) { console.error('[WS]', err) }
  }, [addMessage, addDebug, onAudioDone, replaceFillerMessage])

  const connectWebSocket = useCallback((sessionId: string): Promise<void> => {
    return new Promise((resolve, reject) => {
      const rawBackendUrl = import.meta.env.VITE_BACKEND_URL || 'localhost:8000'
      const backendUrl = rawBackendUrl.replace(/^https?:\/\//, '')
      const protocol = rawBackendUrl.includes('localhost') ? 'ws' : 'wss'
      const url = `${protocol}://${backendUrl}/ws/${sessionId}`
      addDebug(`Connecting: ${url}`)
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

    processor.onaudioprocess = (e) => {
      const inputData = e.inputBuffer.getChannelData(0)

      let sumSq = 0
      for (let i = 0; i < inputData.length; i++) sumSq += inputData[i] * inputData[i]
      setAudioLevel(Math.sqrt(sumSq / inputData.length))

      if (
        !wsRef.current ||
        wsRef.current.readyState !== WebSocket.OPEN ||
        !isActiveRef.current
      ) return

      const resampleRatio = targetSampleRate / ctx.sampleRate
      const outputLength = Math.round(inputData.length * resampleRatio)

      if (muteMicRef.current) {
        wsRef.current.send(new Int16Array(outputLength).buffer)
        return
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
      debugRef.current = []
      setDebugLog([])
      muteMicRef.current = false
      setMicMuted(false)
      setIsThinking(false)           // NEW: reset thinking state
      fillerMsgIdRef.current = null  // NEW: reset filler tracker

      if (audioPlayerRef.current) { audioPlayerRef.current.interrupt() }
      audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone)

      const sessionId = generateId()
      addDebug(`Session: ${sessionId}`)
      await connectWebSocket(sessionId)
      await setupMicrophone()

      setStatus('listening')
      wsRef.current?.send(JSON.stringify({ type: 'start' }))
      // Opening message is now driven entirely by the backend stream
    } catch (err: any) {
      addDebug(`START FAILED: ${err.message}`)
      setError(err.message || 'Failed to start session')
      setStatus('error')
      setIsActive(false)
      isActiveRef.current = false
    }
  }, [connectWebSocket, setupMicrophone, addMessage, addDebug, onAudioDone])

  const stopSession = useCallback(() => {
    stopAudio()
    isActiveRef.current = false
    setIsActive(false)
    setIsThinking(false)           // NEW: reset thinking state
    fillerMsgIdRef.current = null  // NEW: reset filler tracker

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
      try { wsRef.current.send(JSON.stringify({ type: 'stop' })) } catch (_) {}
      wsRef.current.close()
      wsRef.current = null
    }
    setStatus('idle')
    setLiveTranscript('')
    setAudioLevel(0)
    setMicMuted(false)
    addDebug('Session stopped')
  }, [stopAudio, addDebug])

  const interrupt = useCallback(() => {
    stopAudio()
    fillerMsgIdRef.current = null   // NEW: clear filler on interrupt
    setIsThinking(false)            // NEW: stop thinking on interrupt
    audioPlayerRef.current?.reset()
    audioPlayerRef.current = new StreamingAudioPlayer(onAudioDone)
    wsRef.current?.send(JSON.stringify({ type: 'interrupt' }))
    setStatus('listening')
    addDebug('Interrupted by user')
  }, [stopAudio, addDebug, onAudioDone])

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

  const { label: statusLabel, color: statusColor, dot: statusDot, ring: statusRing } = statusConfig[status]
  const levelWidth = Math.min(100, audioLevel * 800)

  return (
    <div className="min-h-screen bg-[#0B0F14] text-[#FDFBF7] flex overflow-hidden font-sans selection:bg-[#A7F3D0]/30">
      
      {/* ── Main Layout (Left: Core, Right: Debug Slide-out) ── */}
      <div className="flex-1 flex flex-col h-screen transition-all duration-300">
        
        {/* ── Header ── */}
        <header className="px-6 py-5 flex items-center justify-between border-b border-[#1F2937] bg-[#0B0F14]/80 backdrop-blur-md z-10">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-[10px] bg-[#0B0F14] border border-[#3EB489]/50 flex items-center justify-center text-[#A7F3D0] shadow-[0_0_15px_rgba(62,180,137,0.4)]">
              <Headphones size={20} />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-wide text-[#FDFBF7]">AI Voice Receptionist</h1>
              <p className="text-[12px] text-[#A7F3D0]/60 font-medium tracking-widest uppercase">System Online</p>
            </div>
          </div>
          
          <div className="flex items-center gap-4">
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

        <main className="flex-1 overflow-y-auto w-full max-w-4xl mx-auto px-4 py-8 flex flex-col gap-6">
          
          {/* ── Error Banner ── */}
          {error && (
            <div className="bg-red-500/10 border border-red-500/20 rounded-[14px] px-5 py-4 flex items-center justify-between text-sm text-red-200">
              <span>{error}</span>
              <button onClick={() => setError(null)} className="text-red-400 hover:text-red-300 transition-colors">✕</button>
            </div>
          )}

          {/* ── Top Controls ── */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            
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
                    onClick={() => { setSelectedMicId('default'); setIsMicDropdownOpen(false) }}
                    className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#1F2937] hover:text-[#FDFBF7] transition-colors"
                  >
                    Default Microphone
                  </button>
                  {availableMics.map(mic => (
                    <button
                      key={mic.deviceId}
                      onClick={() => { setSelectedMicId(mic.deviceId); setIsMicDropdownOpen(false) }}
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
            <div className="bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[14px] p-5 flex items-center justify-between relative overflow-hidden transition-shadow">
              <div>
                <label className="block text-[11px] uppercase tracking-wider text-[#9CA3AF] mb-1 font-semibold">Connection Matrix</label>
                <p className="text-sm font-medium text-[#FDFBF7] mb-2">
                  {!isActive && "System idle. Click to connect."}
                  {status === 'connecting' && "Establishing secure line..."}
                  {status === 'listening' && (micMuted ? "AI speaking..." : "Listening... go ahead")}
                  {status === 'processing' && "Synthesizing response..."}
                  {status === 'speaking' && "AI speaking... interrupt anytime"}
                </p>
                {isActive && (
                  <div className="w-32 bg-[#0B0F14] border border-[#1F2937] rounded-full h-1.5 overflow-hidden">
                    <div 
                      className="h-1.5 rounded-full transition-all duration-75 bg-[#A7F3D0]"
                      style={{ width: `${micMuted ? 0 : Math.min(100, Math.max(5, audioLevel * 800))}%`, opacity: micMuted ? 0.3 : 1 }}
                    />
                  </div>
                )}
              </div>
              
              <div className="relative flex items-center justify-center w-14 h-14">
                {status === 'listening' && <div className="absolute inset-0 rounded-full border-2 border-[#A7F3D0]/60 shadow-[0_0_15px_#3EB489] blur-[1px] animate-[ping_2s_ease-out_infinite]" />}
                <button
                  onClick={() => { setMicBurst(true); setTimeout(() => setMicBurst(false), 400); isActive ? stopSession() : startSession(); }}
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
              width: 100%;
              min-height: 380px;
              isolation: isolate;
              margin-top: 0.5rem;
              border-radius: 16px;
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
              width: 28px; /* Adapted from 20vmin */
              height: 28px; /* Adapted from 20vmin */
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
              font-size: 11px; /* Adapted from 5vmin */
              color: white;
              background-image: linear-gradient(to right, #626262, #fff);
              -webkit-text-fill-color: transparent;
              -webkit-background-clip: text;
              font-weight: bold;
            }
            .m2::before, .m2::after {
              --size: 4px; /* Adapted glow size */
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
              filter: blur(3px); /* Adapted from 2vmin */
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
          
          <div className="magic-box group">
            <div className="poda-glow"></div>
            <div className="poda-darkBorderBg"></div>
            <div className="poda-border"></div>
            <div className="poda-white"></div>
            
            <div className="bg-[#111827] flex flex-col flex-1 relative z-10 overflow-hidden rounded-[14px] m-[1.5px]">
              <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between bg-[#111827]">
              <span className="text-sm font-semibold tracking-wide text-[#FDFBF7] flex items-center gap-4">
                <div className="m2"><span className="logo">AI</span></div>
                Live Thread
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
                  <button onClick={() => setMessages([])} className="px-3 py-1.5 rounded-md text-[12px] font-medium text-gray-400 hover:text-red-400 hover:bg-red-500/10 transition-all">Clear</button>
                )}
              </div>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-4">
              {messages.length === 0 && (
                <div className="h-full flex flex-col items-center justify-center opacity-50 select-none">
                  <Headphones size={32} className="mb-3 text-gray-600" />
                  <p className="text-sm text-gray-400 font-medium tracking-wide">Ready when you are. Let's help someone smile today.</p>
                </div>
              )}

              {messages.map(msg => (
                <div key={msg.id} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                  <div className={`max-w-[75%] rounded-[14px] px-4 py-3 text-[14px] leading-[1.6] shadow-sm border ${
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
                  <div className="max-w-[75%] rounded-[14px] rounded-tr-sm px-4 py-3 bg-[#0A2540]/50 border border-[#0A2540] text-[14px] text-gray-300 italic flex items-center gap-3">
                    {liveTranscript}
                    <div className="flex gap-1 shrink-0">
                      {[0, 1, 2].map(i => (
                        <div key={i} className="w-1 h-1 rounded-full bg-[#A7F3D0]/50 animate-[bounce_1s_infinite]" style={{ animationDelay: `${i * 0.15}s` }} />
                      ))}
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>
        </div>
          
          <div className="text-center mt-10 pb-6 w-full">
            <p className={`text-[12px] font-bold tracking-widest transition-all duration-1000 ${
              quoteIdx % 4 === 0 ? 'text-[#3EB489] drop-shadow-[0_0_8px_#3EB489]' :
              quoteIdx % 4 === 1 ? 'text-[#FF00FF] drop-shadow-[0_0_8px_#FF00FF]' :
              quoteIdx % 4 === 2 ? 'text-[#00FFFF] drop-shadow-[0_0_8px_#00FFFF]' :
              'text-[#FFFF00] drop-shadow-[0_0_8px_#FFFF00]'
            }`}>"{QUOTES[quoteIdx]}"</p>
          </div>

        </main>
      </div>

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
  )
}

export default VoiceAssistant
