import os
import re

file_path = "src/components/VoiceAssistant.tsx"

with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Update imports
text = text.replace("import React, { useState, useEffect, useRef, useCallback } from 'react'",
"import React, { useState, useEffect, useRef, useCallback } from 'react'\nimport { Mic, ChevronDown, TerminalSquare, ClipboardCopy, CheckCircle2, Headphones, Activity } from 'lucide-react'")

# 2. Add structural hooks
hooks_target = "  const [isThinking, setIsThinking] = useState(false)"
hooks_new = """  const [isThinking, setIsThinking] = useState(false)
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
    const txt = messages.map(m => `${m.role === 'user' ? 'User' : 'AI'}: ${m.text}`).join('\\n\\n')
    navigator.clipboard.writeText(txt)
    setShowCopyToast(true)
    setTimeout(() => setShowCopyToast(false), 2500)
  }, [messages])
"""
text = text.replace(hooks_target, hooks_new)

# 3. Replace the entire return statement
return_split = text.split("  return (\n    <div className=")
header = return_split[0]

new_jsx = """  return (
    <div className="min-h-screen bg-[#0B0F14] text-white flex overflow-hidden font-sans selection:bg-[#3EB489]/30">
      
      {/* ── Main Layout (Left: Core, Right: Debug Slide-out) ── */}
      <div className="flex-1 flex flex-col h-screen transition-all duration-300">
        
        {/* ── Header ── */}
        <header className="px-6 py-5 flex items-center justify-between border-b border-[#1F2937] bg-[#0B0F14]/80 backdrop-blur-md z-10">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-[10px] bg-[#111827] border border-[#1F2937] flex items-center justify-center text-[#3EB489] shadow-sm">
              <Headphones size={20} />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-wide text-white">AI Voice Receptionist</h1>
              <p className="text-[12px] text-[#9CA3AF] font-medium">Jaagruth Dentals</p>
            </div>
          </div>
          
          <div className="flex items-center gap-4">
            <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-[12px] font-medium transition-colors ${
              status === 'idle' ? 'bg-[#111827] border-[#1F2937] text-gray-400' :
              status === 'connecting' ? 'bg-yellow-500/10 border-yellow-500/20 text-yellow-400' :
              status === 'error' ? 'bg-red-500/10 border-red-500/20 text-red-400' :
              'bg-[#3EB489]/10 border-[#3EB489]/20 text-[#3EB489]'
            }`}>
              {status !== 'idle' && status !== 'error' && (
                <div className="w-1.5 h-1.5 rounded-full bg-[#3EB489] animate-pulse" />
              )}
              {statusLabel}
            </div>
            
            <button
              onClick={() => setIsDebugOpen(!isDebugOpen)}
              className={`p-2 rounded-lg border transition-all ${isDebugOpen ? 'bg-[#1F2937] border-[#374151] text-white' : 'bg-[#111827] border-[#1F2937] text-gray-400 hover:text-white hover:border-[#374151]'}`}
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
                className="w-full bg-[#111827] border border-[#1F2937] rounded-[10px] px-4 py-3 flex items-center justify-between text-sm text-white hover:border-[#374151] transition-all disabled:opacity-50 disabled:cursor-not-allowed group"
              >
                <div className="flex items-center gap-3">
                  <Mic size={16} className="text-[#9CA3AF] group-hover:text-white transition-colors" />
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
                    className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#1F2937] hover:text-white transition-colors"
                  >
                    Default Microphone
                  </button>
                  {availableMics.map(mic => (
                    <button
                      key={mic.deviceId}
                      onClick={() => { setSelectedMicId(mic.deviceId); setIsMicDropdownOpen(false) }}
                      className="w-full text-left px-4 py-2 text-sm text-gray-300 hover:bg-[#1F2937] hover:text-white transition-colors truncate"
                    >
                      {mic.label || `Microphone ${mic.deviceId.slice(0, 8)}`}
                    </button>
                  ))}
                </div>
              )}
              <p className="text-[11px] text-[#9CA3AF] mt-2">Using a Bluetooth device? Select it here for clearer audio.</p>
            </div>

            {/* Voice Control Node */}
            <div className="bg-[#111827] border border-[#1F2937] rounded-[14px] p-5 flex items-center justify-between shadow-sm relative overflow-hidden">
              <div>
                <label className="block text-[11px] uppercase tracking-wider text-[#9CA3AF] mb-1 font-semibold">Connection Matrix</label>
                <p className="text-sm font-medium text-white mb-2">
                  {!isActive && "System idle. Click to connect."}
                  {status === 'connecting' && "Establishing secure line..."}
                  {status === 'listening' && (micMuted ? "AI speaking..." : "Listening... go ahead")}
                  {status === 'processing' && "Synthesizing response..."}
                  {status === 'speaking' && "AI speaking... interrupt anytime"}
                </p>
                {isActive && (
                  <div className="w-32 bg-[#0B0F14] border border-[#1F2937] rounded-full h-1.5 overflow-hidden">
                    <div 
                      className="h-1.5 rounded-full transition-all duration-75 bg-[#3EB489]"
                      style={{ width: `${micMuted ? 0 : Math.min(100, Math.max(5, audioLevel * 800))}%`, opacity: micMuted ? 0.3 : 1 }}
                    />
                  </div>
                )}
              </div>
              
              <div className="relative flex items-center justify-center w-14 h-14">
                {status === 'listening' && <div className="absolute inset-0 rounded-full border border-[#3EB489]/30 blur-[2px] animate-[ping_2s_ease-out_infinite]" />}
                <button
                  onClick={isActive ? stopSession : startSession}
                  disabled={status === 'connecting'}
                  className={`relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-all duration-300 disabled:opacity-50 active:scale-95 ${
                    isActive 
                      ? 'bg-[#0A2540] text-[#3EB489] hover:bg-[#0f3459]' 
                      : 'bg-[#1F2937] text-white hover:bg-[#374151]'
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
          <div className="bg-[#111827] border border-[#1F2937] rounded-[16px] flex flex-col min-h-[380px] shadow-sm overflow-hidden mt-2 relative">
            <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between bg-[#111827]">
              <span className="text-sm font-semibold tracking-wide text-white flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-[#0A2540]" />
                Live Thread
              </span>
              <div className="flex gap-2">
                <button 
                  onClick={copyConversation}
                  disabled={messages.length === 0}
                  className="px-3 py-1.5 rounded-md text-[12px] font-medium text-gray-400 hover:text-white hover:bg-[#1F2937] transition-all flex items-center gap-1.5 disabled:opacity-50"
                >
                  {showCopyToast ? <CheckCircle2 size={13} className="text-[#3EB489]" /> : <ClipboardCopy size={13} />}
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
                      ? 'bg-[#0A2540] text-white border-[#123b63] rounded-tr-sm'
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
                        <span key={i} className="w-1.5 h-1.5 rounded-full bg-[#3EB489]/70 animate-[bounce_1.2s_infinite]" style={{ animationDelay: `${i * 0.2}s` }} />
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
                        <div key={i} className="w-1 h-1 rounded-full bg-[#3EB489]/50 animate-[bounce_1s_infinite]" style={{ animationDelay: `${i * 0.15}s` }} />
                      ))}
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>
          
          <div className="text-center mt-auto pb-2">
            <p className="text-[11px] text-[#4B5563] font-medium tracking-wider transition-opacity duration-500">"{QUOTES[quoteIdx]}"</p>
          </div>
        </main>
      </div>

      {/* ── Debug Drawer ── */}
      <div className={`fixed top-0 right-0 h-full w-80 bg-[#0B0F14] border-l border-[#1F2937] shadow-2xl transition-transform duration-300 ease-[cubic-bezier(0.16,1,0.3,1)] z-50 flex flex-col ${isDebugOpen ? 'translate-x-0' : 'translate-x-full'}`}>
        <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between">
          <span className="text-sm font-semibold tracking-wide text-white flex items-center gap-2">
            <TerminalSquare size={16} className="text-[#9CA3AF]" /> System Logs
          </span>
          <div className="flex gap-2">
            <button onClick={() => { debugRef.current = []; setDebugLog([]) }} className="text-[12px] text-gray-500 hover:text-gray-300 px-2">Clear</button>
            <button onClick={() => setIsDebugOpen(false)} className="text-[12px] text-gray-500 hover:text-white px-2 text-lg leading-none">✕</button>
          </div>
        </div>
        <div className="flex-1 overflow-y-auto p-4 space-y-2.5 bg-[#080B0F]">
          {debugLog.length === 0 && <p className="text-[11px] text-gray-600 font-mono">Awaiting system events...</p>}
          {debugLog.map((log, i) => (
            <div key={i} className="text-[11px] font-mono leading-[1.5] border-b border-[#1F2937]/30 pb-2">
               <span className="text-gray-600 mr-2">{log.slice(0, 11)}</span>
               <span className={`${
                log.includes('Error') || log.includes('FAIL') ? 'text-red-400' :
                log.includes('ready') || log.includes('connected') ? 'text-[#3EB489]' :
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
"""

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(header + new_jsx)

print("UI Update Complete")
