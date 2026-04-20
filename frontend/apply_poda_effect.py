import os

file_path = "src/components/VoiceAssistant.tsx"
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. First, we need to locate the conversation thread block.
old_chat = """          {/* ── Conversation Thread ── */}
          <div className="bg-[#111827] border border-[#1F2937] rounded-[16px] flex flex-col min-h-[380px] shadow-sm overflow-hidden mt-2 relative">
            <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between bg-[#111827]">"""

new_chat = """          {/* ── Conversation Thread ── */}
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
          `}</style>
          
          <div className="magic-box group">
            <div className="poda-glow"></div>
            <div className="poda-darkBorderBg"></div>
            <div className="poda-border"></div>
            <div className="poda-white"></div>
            
            <div className="bg-[#111827] flex flex-col flex-1 relative z-10 overflow-hidden rounded-[14px] m-[1.5px]">
              <div className="px-5 py-4 border-b border-[#1F2937] flex items-center justify-between bg-[#111827]">"""

text = text.replace(old_chat, new_chat)

# Double check if old_chat was not found due to a tiny space issue
if old_chat not in text and new_chat not in text:
    print("WARNING: Replacement failed, using regex fallback.")
    import re
    text = re.sub(
        r'\{\/\* ── Conversation Thread ── \*\/\}\s*<div className="bg-\[\#111827\] border border-\[\#1F2937\] rounded-\[16px\] flex flex-col min-h-\[380px\] shadow-sm overflow-hidden mt-2 relative">\s*<div className="px-5 py-4 border-b border-\[\#1F2937\] flex items-center justify-between bg-\[\#111827\]">',
        new_chat,
        text
    )

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Applied 'poda' CSS animation logic successfully!")
