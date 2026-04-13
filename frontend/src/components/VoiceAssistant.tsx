import React, {
  useState,
  useEffect,
  useRef,
  useCallback,
} from 'react'

type Status =
  | 'idle'
  | 'connecting'
  | 'ready'
  | 'listening'
  | 'processing'
  | 'speaking'
  | 'interrupted'
  | 'error'

interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  timestamp: Date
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

const generateId = () =>
  `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`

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

  const wsRef = useRef<WebSocket | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const processorRef = useRef<ScriptProcessorNode | null>(null)
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)
  const mp3BufferRef = useRef<Uint8Array[]>([])
  const sourceNodeRef = useRef<AudioBufferSourceNode | null>(null)
  const isActiveRef = useRef(false)
  const debugRef = useRef<string[]>([])
  const chunksSentRef = useRef(0)
  const isSpeakingRef = useRef(false)
  const playCtxRef = useRef<AudioContext | null>(null)
  const interruptedRef = useRef(false)

  // KEY FIX: Mute mic while AI speaks
  // This prevents ANY echo from reaching Deepgram
  const muteMicRef = useRef(false)

  useEffect(() => {
    isActiveRef.current = isActive
  }, [isActive])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, liveTranscript])

  useEffect(() => {
    loadMicrophones()
  }, [])

  const loadMicrophones = async () => {
    try {
      await navigator.mediaDevices.getUserMedia({ audio: true })
      const devices = await navigator.mediaDevices.enumerateDevices()
      const mics = devices.filter((d) => d.kind === 'audioinput')
      setAvailableMics(mics)
      addDebug(`Found ${mics.length} microphones`)
    } catch (e) {
      addDebug('Could not load microphone list')
    }
  }

  const addDebug = useCallback((msg: string) => {
    const entry = `${new Date().toLocaleTimeString()} - ${msg}`
    console.log('[DEBUG]', entry)
    debugRef.current = [...debugRef.current.slice(-30), entry]
    setDebugLog([...debugRef.current])
  }, [])

  const addMessage = useCallback((role: 'user' | 'assistant', text: string) => {
    setMessages((prev) => [
      ...prev,
      { id: generateId(), role, text, timestamp: new Date() },
    ])
  }, [])

  const stopAudio = useCallback(() => {
    interruptedRef.current = true
    isSpeakingRef.current = false

    if (sourceNodeRef.current) {
      try {
        sourceNodeRef.current.stop()
        sourceNodeRef.current.disconnect()
      } catch (_) {}
      sourceNodeRef.current = null
    }

    if (playCtxRef.current) {
      try { playCtxRef.current.close() } catch (_) {}
      playCtxRef.current = null
    }

    mp3BufferRef.current = []
    addDebug('Audio stopped')
  }, [addDebug])

  const unmuteAfterDelay = useCallback(() => {
    // Unmute mic after short delay to avoid capturing last echo
    // 800ms is enough to skip immediate echo but not block user
    setTimeout(() => {
      muteMicRef.current = false
      addDebug('Mic unmuted - ready to listen')
      // Notify backend audio is done
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'audio_done' }))
      }
    }, 800)
  }, [addDebug])

  const playAudioChunks = useCallback(async () => {
    if (mp3BufferRef.current.length === 0) return
    if (interruptedRef.current) {
      addDebug('Playback skipped - interrupted')
      mp3BufferRef.current = []
      muteMicRef.current = false
      return
    }

    addDebug(`Playing ${mp3BufferRef.current.length} chunks`)

    try {
      if (playCtxRef.current) {
        try { playCtxRef.current.close() } catch (_) {}
        playCtxRef.current = null
      }

      const playCtx = new (window.AudioContext ||
        (window as any).webkitAudioContext)()
      playCtxRef.current = playCtx

      if (playCtx.state === 'suspended') await playCtx.resume()

      const totalLength = mp3BufferRef.current.reduce((a, c) => a + c.length, 0)
      const combined = new Uint8Array(totalLength)
      let offset = 0
      for (const chunk of mp3BufferRef.current) {
        combined.set(chunk, offset)
        offset += chunk.length
      }
      mp3BufferRef.current = []

      if (interruptedRef.current) {
        try { playCtx.close() } catch (_) {}
        playCtxRef.current = null
        muteMicRef.current = false
        return
      }

      addDebug(`Decoding ${totalLength} bytes`)
      const audioBuffer = await playCtx.decodeAudioData(combined.buffer.slice(0))

      if (interruptedRef.current) {
        try { playCtx.close() } catch (_) {}
        playCtxRef.current = null
        muteMicRef.current = false
        return
      }

      addDebug(`Playing ${audioBuffer.duration.toFixed(1)}s`)

      // Mute mic while AI speaks
      muteMicRef.current = true
      isSpeakingRef.current = true

      const source = playCtx.createBufferSource()
      sourceNodeRef.current = source
      source.buffer = audioBuffer
      source.connect(playCtx.destination)

      source.onended = () => {
        if (!interruptedRef.current) {
          addDebug('Playback done')
          isSpeakingRef.current = false
          sourceNodeRef.current = null
          try { playCtx.close() } catch (_) {}
          playCtxRef.current = null
          // Unmute with short delay
          unmuteAfterDelay()
        }
      }

      source.start(0)

    } catch (err: any) {
      addDebug(`Playback error: ${err.message}`)
      isSpeakingRef.current = false
      muteMicRef.current = false
      if (playCtxRef.current) {
        try { playCtxRef.current.close() } catch (_) {}
        playCtxRef.current = null
      }
    }
  }, [addDebug, unmuteAfterDelay])

  const handleWsMessage = useCallback(
    async (event: MessageEvent) => {
      try {
        const message: WSMessage = JSON.parse(event.data)
        if (message.type !== 'ping') {
          addDebug(`<- ${message.type} ${message.status || (message.text || '').slice(0, 40)}`)
        }

        switch (message.type) {
          case 'status':
            setStatus(message.status as Status)
            if (message.status === 'interrupted') {
              stopAudio()
            }
            if (message.status === 'listening') {
              interruptedRef.current = false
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
            if (message.text) {
              addMessage('assistant', message.text)
              interruptedRef.current = false
              mp3BufferRef.current = []
            }
            break

          case 'audio_chunk':
            if (interruptedRef.current) break
            if (message.audio && message.audio.length > 0) {
              const binary = atob(message.audio)
              const bytes = new Uint8Array(binary.length)
              for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i)
              mp3BufferRef.current.push(bytes)
            }
            if (message.is_final) {
              addDebug('All audio received - playing')
              await playAudioChunks()
            }
            break

          case 'error':
            addDebug(`Error: ${message.message}`)
            setError(message.message || 'Unknown error')
            setStatus('error')
            muteMicRef.current = false
            break

          case 'ping':
            wsRef.current?.send(JSON.stringify({ type: 'pong' }))
            break
        }
      } catch (err) {
        console.error('[WS]', err)
      }
    },
    [addMessage, stopAudio, playAudioChunks, addDebug]
  )

  const connectWebSocket = useCallback(
    (sessionId: string): Promise<void> => {
      return new Promise((resolve, reject) => {
        const url = `ws://localhost:8000/ws/${sessionId}`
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
          if (!resolved) { resolved = true; reject(new Error('WS failed')) }
        }
        ws.onclose = (e) => {
          addDebug(`WS closed: ${e.code}`)
          if (!resolved) { resolved = true; reject(new Error('WS closed')) }
        }
        setTimeout(() => {
          if (!resolved) { resolved = true; reject(new Error('Timeout')) }
        }, 15000)
      })
    },
    [handleWsMessage, addDebug]
  )

  const setupMicrophone = useCallback(async () => {
    addDebug(`Setting up mic: ${selectedMicId}`)

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop())
    }

    const constraints: MediaStreamConstraints = {
      audio: {
        deviceId: selectedMicId !== 'default' ? { exact: selectedMicId } : undefined,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    }

    const stream = await navigator.mediaDevices.getUserMedia(constraints)
    streamRef.current = stream

    const track = stream.getAudioTracks()[0]
    const settings = track.getSettings()
    addDebug(`Got mic: ${track.label}`)

    const nativeSampleRate = settings.sampleRate || 44100

    if (audioCtxRef.current) {
      try { await audioCtxRef.current.close() } catch (_) {}
    }

    const ctx = new (window.AudioContext ||
      (window as any).webkitAudioContext)({
      sampleRate: nativeSampleRate,
    })
    audioCtxRef.current = ctx

    if (ctx.state === 'suspended') await ctx.resume()
    addDebug(`AudioContext: rate=${ctx.sampleRate}`)

    const source = ctx.createMediaStreamSource(stream)
    sourceRef.current = source

    const processor = ctx.createScriptProcessor(4096, 1, 1)
    processorRef.current = processor

    let frameCount = 0
    const targetSampleRate = 16000

    processor.onaudioprocess = (e) => {
      frameCount++
      const inputData = e.inputBuffer.getChannelData(0)

      let sumSq = 0
      for (let i = 0; i < inputData.length; i++) sumSq += inputData[i] * inputData[i]
      const rms = Math.sqrt(sumSq / inputData.length)
      setAudioLevel(rms)

      if (frameCount <= 5) {
        addDebug(`Frame ${frameCount}: RMS=${rms.toFixed(5)}`)
      }

      // KEY: Do not send audio when mic is muted
      // This completely prevents echo from reaching Deepgram
      if (
        !wsRef.current ||
        wsRef.current.readyState !== WebSocket.OPEN ||
        !isActiveRef.current ||
        muteMicRef.current
      ) {
        return
      }

      const resampleRatio = targetSampleRate / ctx.sampleRate
      const outputLength = Math.round(inputData.length * resampleRatio)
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
      chunksSentRef.current++

      if (chunksSentRef.current % 50 === 0) {
        addDebug(`Sent ${chunksSentRef.current} chunks | RMS=${rms.toFixed(4)}`)
      }
    }

    source.connect(processor)
    processor.connect(ctx.destination)
    addDebug('Audio pipeline ready! Speak now...')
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
      mp3BufferRef.current = []
      chunksSentRef.current = 0
      interruptedRef.current = false
      isSpeakingRef.current = false
      muteMicRef.current = false

      const sessionId = generateId()
      addDebug(`Session: ${sessionId}`)

      await connectWebSocket(sessionId)
      await setupMicrophone()

      setStatus('listening')
      wsRef.current?.send(JSON.stringify({ type: 'start' }))
      addMessage('assistant', "Hello! I'm your AI receptionist. How can I help you today?")
    } catch (err: any) {
      addDebug(`START FAILED: ${err.message}`)
      setError(err.message || 'Failed to start')
      setStatus('error')
      setIsActive(false)
      isActiveRef.current = false
    }
  }, [connectWebSocket, setupMicrophone, addMessage, addDebug])

  const stopSession = useCallback(() => {
    stopAudio()
    interruptedRef.current = true
    isSpeakingRef.current = false
    muteMicRef.current = false
    isActiveRef.current = false
    setIsActive(false)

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
      streamRef.current.getTracks().forEach((t) => t.stop())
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
    addDebug('Session stopped')
  }, [stopAudio, addDebug])

  const interrupt = useCallback(() => {
    addDebug('Manual interrupt')
    stopAudio()
    muteMicRef.current = false
    interruptedRef.current = true
    isSpeakingRef.current = false
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'interrupt' }))
    }
    setStatus('listening')
  }, [stopAudio, addDebug])

  useEffect(() => { return () => { stopSession() } }, [])

  const statusConfig: Record<Status, { label: string; color: string; dot: string }> = {
    idle: { label: 'Idle', color: 'text-gray-400', dot: 'bg-gray-400' },
    connecting: { label: 'Connecting...', color: 'text-yellow-400', dot: 'bg-yellow-400' },
    ready: { label: 'Ready', color: 'text-blue-400', dot: 'bg-blue-400' },
    listening: { label: 'Listening...', color: 'text-purple-400', dot: 'bg-purple-400' },
    processing: { label: 'Processing...', color: 'text-orange-400', dot: 'bg-orange-400' },
    speaking: { label: 'Speaking...', color: 'text-green-400', dot: 'bg-green-400' },
    interrupted: { label: 'Interrupted', color: 'text-red-400', dot: 'bg-red-400' },
    error: { label: 'Error', color: 'text-red-500', dot: 'bg-red-500' },
  }

  const { label: statusLabel, color: statusColor, dot: statusDot } = statusConfig[status]
  const levelWidth = Math.min(100, audioLevel * 800)

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-950 via-purple-950/10 to-gray-950 flex flex-col">
      <header className="border-b border-white/10 bg-black/30 px-6 py-4">
        <div className="max-w-5xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-500 to-blue-600 flex items-center justify-center text-white font-bold">
              AI
            </div>
            <div>
              <h1 className="text-lg font-bold text-white">AI Voice Receptionist</h1>
              <p className="text-xs text-gray-400">Real-time voice assistant</p>
            </div>
          </div>
          <div className={`flex items-center gap-2 text-sm font-medium ${statusColor}`}>
            <div className={`w-2 h-2 rounded-full ${statusDot} animate-pulse`} />
            {statusLabel}
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-5xl mx-auto w-full px-4 py-4 flex gap-4">
        <div className="flex-1 flex flex-col gap-4">

          <div className="bg-black/30 border border-white/10 rounded-xl px-4 py-3">
            <label className="block text-xs text-gray-400 mb-2 font-medium">
              Select Microphone
            </label>
            <select
              value={selectedMicId}
              onChange={(e) => setSelectedMicId(e.target.value)}
              disabled={isActive}
              className="w-full bg-gray-900 border border-white/20 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-purple-500 disabled:opacity-50"
            >
              <option value="default">Default Microphone</option>
              {availableMics.map((mic) => (
                <option key={mic.deviceId} value={mic.deviceId}>
                  {mic.label || `Mic ${mic.deviceId.slice(0, 8)}`}
                </option>
              ))}
            </select>
            <p className="text-xs text-yellow-400 mt-1">
              If using Bluetooth headset select it explicitly above
            </p>
          </div>

          {error && (
            <div className="bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3 flex items-center justify-between">
              <span className="text-sm text-red-300">{error}</span>
              <button onClick={() => setError(null)} className="text-red-400 ml-4">X</button>
            </div>
          )}

          <div className="bg-black/30 border border-white/10 rounded-2xl flex flex-col h-[320px]">
            <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
              <span className="text-sm text-gray-400 font-medium">Conversation</span>
              {messages.length > 0 && (
                <button onClick={() => setMessages([])} className="text-xs text-gray-500 hover:text-gray-300">
                  Clear
                </button>
              )}
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {messages.length === 0 && (
                <div className="h-full flex items-center justify-center">
                  <p className="text-gray-500 text-sm">Select mic above then click Start</p>
                </div>
              )}
              {messages.map((msg) => (
                <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                  <div className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${
                    msg.role === 'user'
                      ? 'bg-purple-600/80 text-white rounded-br-sm'
                      : 'bg-white/10 text-gray-100 rounded-bl-sm'
                  }`}>
                    {msg.text}
                  </div>
                </div>
              ))}
              {liveTranscript && (
                <div className="flex justify-end">
                  <div className="max-w-[80%] rounded-2xl rounded-br-sm px-4 py-3 bg-purple-600/30 border border-purple-500/30">
                    <p className="text-sm text-gray-300 italic">{liveTranscript}</p>
                    <div className="flex gap-1 mt-1">
                      {[0, 1, 2].map((i) => (
                        <div key={i} className="w-1 h-1 rounded-full bg-purple-400 animate-bounce"
                          style={{ animationDelay: `${i * 0.15}s` }} />
                      ))}
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>

          <div className="bg-black/30 border border-white/10 rounded-2xl p-5">
            <div className="flex flex-col items-center gap-4">
              <div className="relative">
                {status === 'listening' && (
                  <div className="absolute inset-0 rounded-full bg-purple-500/30 animate-ping" />
                )}
                {status === 'speaking' && (
                  <div className="absolute inset-0 rounded-full bg-green-500/30 animate-ping" />
                )}
                <button
                  onClick={isActive ? stopSession : startSession}
                  disabled={status === 'connecting'}
                  className={`relative w-20 h-20 rounded-full flex items-center justify-center text-white transition-all duration-300 shadow-2xl disabled:opacity-50 ${
                    isActive
                      ? status === 'speaking'
                        ? 'bg-gradient-to-br from-green-500 to-emerald-600'
                        : 'bg-gradient-to-br from-purple-500 to-violet-600'
                      : 'bg-gradient-to-br from-gray-700 to-gray-800 hover:from-purple-600 hover:to-violet-700'
                  }`}
                >
                  {status === 'connecting' || status === 'processing' ? (
                    <svg className="w-8 h-8 animate-spin" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                        d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                    </svg>
                  ) : (
                    <svg className="w-8 h-8" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
                        d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
                    </svg>
                  )}
                </button>
              </div>

              <p className="text-sm text-gray-300 font-medium">
                {!isActive && 'Select mic then click to start'}
                {status === 'connecting' && 'Connecting...'}
                {status === 'listening' && 'Listening... Speak now'}
                {status === 'processing' && 'AI is thinking...'}
                {status === 'speaking' && 'AI is speaking... speak to interrupt'}
                {status === 'error' && 'Error - try again'}
              </p>

              {isActive && (
                <div className="w-full max-w-xs">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs text-gray-500">
                      {muteMicRef.current ? 'Mic paused while AI speaks' : 'Mic Level'}
                    </span>
                    <span className="text-xs font-mono text-gray-400">
                      {(audioLevel * 100).toFixed(2)}%
                    </span>
                  </div>
                  <div className="w-full bg-gray-800 rounded-full h-3 overflow-hidden">
                    <div
                      className="h-3 rounded-full transition-all duration-75"
                      style={{
                        width: `${levelWidth}%`,
                        backgroundColor:
                          levelWidth > 20 ? '#22c55e' :
                          levelWidth > 5 ? '#a855f7' : '#374151',
                      }}
                    />
                  </div>
                </div>
              )}

              {status === 'speaking' && (
                <button
                  onClick={interrupt}
                  className="px-4 py-2 bg-red-500/20 hover:bg-red-500/30 border border-red-500/30 rounded-xl text-red-400 text-sm"
                >
                  Stop Speaking
                </button>
              )}
            </div>
          </div>
        </div>

        <div className="w-72 bg-black/40 border border-white/10 rounded-2xl flex flex-col">
          <div className="px-4 py-3 border-b border-white/10 flex items-center justify-between">
            <span className="text-sm text-gray-400 font-medium">Debug Log</span>
            <button
              onClick={() => { debugRef.current = []; setDebugLog([]) }}
              className="text-xs text-gray-600 hover:text-gray-400"
            >
              Clear
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-1" style={{ maxHeight: '600px' }}>
            {debugLog.length === 0 && (
              <p className="text-xs text-gray-600">Waiting...</p>
            )}
            {debugLog.map((log, i) => (
              <p key={i} className={`text-xs font-mono leading-relaxed ${
                log.includes('Error') || log.includes('FAIL') ? 'text-red-400' :
                log.includes('ready') || log.includes('done') || log.includes('unmuted') ? 'text-green-400' :
                log.includes('RMS') ? 'text-yellow-400' :
                log.includes('muted') || log.includes('stopped') || log.includes('interrupted') ? 'text-orange-400' :
                'text-gray-400'
              }`}>
                {log}
              </p>
            ))}
          </div>
        </div>
      </main>

      <footer className="border-t border-white/10 px-6 py-3 text-center">
        <p className="text-xs text-gray-600">AI Voice Receptionist • Deepgram + Groq + ElevenLabs</p>
      </footer>
    </div>
  )
}

export default VoiceAssistant