import os

file_path = "src/components/VoiceAssistant.tsx"
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. We need to add a <style> block exactly after <div className="min-h-screen...">
style_injection = """
      <style>{`
        @keyframes watery {
          0% { box-shadow: 0 0 10px rgba(62,180,137,0.3); border-color: rgba(62,180,137,0.4); }
          33% { box-shadow: 0 0 20px rgba(0,255,255,0.4); border-color: rgba(0,255,255,0.5); }
          66% { box-shadow: 0 0 15px rgba(255,0,255,0.3); border-color: rgba(255,0,255,0.4); }
          100% { box-shadow: 0 0 10px rgba(62,180,137,0.3); border-color: rgba(62,180,137,0.4); }
        }
        @keyframes clickBurst {
          0% { transform: scale(1); filter: brightness(1); }
          50% { transform: scale(1.15) rotate(5deg); filter: brightness(1.5); box-shadow: 0 0 30px #A7F3D0; }
          100% { transform: scale(1); filter: brightness(1); }
        }
        .watery-neon {
          animation: watery 8s infinite alternate ease-in-out;
          border-width: 1px;
          border-style: solid;
        }
        .mic-burst {
          animation: clickBurst 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275) forwards;
        }
      `}</style>
"""

# Find the start of return
text = text.replace(
    '<div className="min-h-screen bg-[#0B0F14] text-[#FDFBF7] flex overflow-hidden font-sans selection:bg-[#3EB489]/30">',
    '<div className="min-h-screen bg-[#0B0F14] text-[#FDFBF7] flex overflow-hidden font-sans selection:bg-[#3EB489]/30">' + style_injection
)
# If it is slightly different (text-white vs text-[#FDFBF7]):
text = text.replace(
    '<div className="min-h-screen bg-[#0B0F14] text-white flex overflow-hidden font-sans selection:bg-[#3EB489]/30">',
    '<div className="min-h-screen bg-[#0B0F14] text-white flex overflow-hidden font-sans selection:bg-[#3EB489]/30">' + style_injection
)

# 2. Add micClickAnim state next to isThinking
text = text.replace(
    'const [isThinking, setIsThinking] = useState(false)',
    'const [isThinking, setIsThinking] = useState(false)\n  const [micBurst, setMicBurst] = useState(false)'
)

# 3. Trigger micBurst on connection matrix button
text = text.replace(
    'onClick={isActive ? stopSession : startSession}',
    'onClick={() => { setMicBurst(true); setTimeout(() => setMicBurst(false), 400); isActive ? stopSession() : startSession(); }}'
)

# 4. Attach micBurst to button class
text = text.replace(
    'relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-all duration-300 disabled:opacity-50 active:scale-95',
    'relative z-10 w-12 h-12 rounded-full flex items-center justify-center transition-all duration-300 disabled:opacity-50 ${micBurst ? "mic-burst" : ""}'
)

# 5. Apply watery-neon securely to the three main boxes
# Box 1: Dropdown wrapper
text = text.replace(
    'className="w-full bg-[#111827] border border-[#1F2937] rounded-[10px] px-4 py-3 flex items-center justify-between',
    'className="watery-neon w-full bg-[#111827] rounded-[10px] px-4 py-3 flex items-center justify-between'
)

# Box 2: Voice control node
text = text.replace(
    'className="bg-[#111827] border border-[#1F2937] rounded-[14px] p-5 flex items-center justify-between shadow-[0_0_10px_rgba(62,180,137,0.05)] relative overflow-hidden active:shadow-[0_0_15px_rgba(62,180,137,0.2)] transition-shadow"',
    'className="watery-neon bg-[#111827] rounded-[14px] p-5 flex items-center justify-between relative overflow-hidden transition-shadow"'
)

# Box 3: Conversation Thread
text = text.replace(
    'className="bg-[#111827] border border-[#1F2937] rounded-[16px] flex flex-col min-h-[380px]',
    'className="watery-neon bg-[#111827] rounded-[16px] flex flex-col min-h-[380px]'
)

# 6. Make Quotes Multi-color Neon
quote_replace = """
          <div className="text-center mt-auto pb-2">
            <p className="text-[11px] text-[#4B5563] font-medium tracking-wider transition-opacity duration-500">"{QUOTES[quoteIdx]}"</p>
          </div>
"""
neon_quote_replacement = """
          <div className="text-center mt-auto pb-4">
            <p className={`text-[12px] font-bold tracking-widest transition-all duration-1000 ${
              quoteIdx % 4 === 0 ? 'text-[#3EB489] drop-shadow-[0_0_8px_#3EB489]' :
              quoteIdx % 4 === 1 ? 'text-[#FF00FF] drop-shadow-[0_0_8px_#FF00FF]' :
              quoteIdx % 4 === 2 ? 'text-[#00FFFF] drop-shadow-[0_0_8px_#00FFFF]' :
              'text-[#FFFF00] drop-shadow-[0_0_8px_#FFFF00]'
            }`}>"{QUOTES[quoteIdx]}"</p>
          </div>
"""
# Fallback replacement logic in case of min-h differences
def regex_replace(content):
    import re
    # Just do a rough replace
    content = re.sub(
        r'<div className="text-center mt-auto pb-2">\s*<p.*?QUOTES\[quoteIdx\].*?</p>\s*</div>',
        neon_quote_replacement,
        content,
        flags=re.DOTALL
    )
    return content

text = regex_replace(text)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Super Neon FX applied successfully!")
