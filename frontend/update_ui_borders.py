import os
import re

file_path = "src/components/VoiceAssistant.tsx"
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Mic dropdown
text = text.replace(
    'className="watery-neon w-full bg-[#111827] rounded-[10px]',
    'className="w-full bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[10px]'
)

# 2. Mic Control Node
text = text.replace(
    'className="watery-neon bg-[#111827] rounded-[14px] p-5 flex items-center justify-between relative overflow-hidden transition-shadow"',
    'className="bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[14px] p-5 flex items-center justify-between relative overflow-hidden transition-shadow"'
)
text = text.replace(
    'className="watery-neon bg-[#111827] rounded-[14px] p-5 flex items-center justify-between shadow-sm relative overflow-hidden"',
    'className="bg-[#111827] border border-[#A7F3D0]/30 shadow-[0_0_15px_rgba(167,243,208,0.15)] rounded-[14px] p-5 flex items-center justify-between relative overflow-hidden transition-shadow"'
)

# 3. Chat wrapper logic
# Instead of adding a wrapper which requires matching closing tags that I might mess up, 
# I will use a pseudo-element strategy or a simple inner-box with relative borders, 
# Wait, Tailwind conic-gradient can be put directly on the box if the box is a padding layer, and the inner box is a child.
# But there's already `<div className="watery-neon...` around the chat.
# Let's cleanly replace the entire chat block wrapper.

# I'll replace the opening tag:
chat_original_open = 'className="watery-neon bg-[#111827] rounded-[16px] flex flex-col min-h-[380px] shadow-sm overflow-hidden mt-2 relative"'
chat_new_open = 'className="relative rounded-[16px] p-[1.5px] isolate overflow-hidden mt-2 flex flex-col min-h-[380px] shadow-[0_0_20px_rgba(167,243,208,0.05)]">\n            <div className="absolute inset-[-150%] bg-[conic-gradient(from_0deg,transparent_0%,rgba(167,243,208,0.5)_20%,rgba(0,255,255,0.4)_50%,rgba(255,0,255,0.3)_80%,transparent_100%)] animate-[spin_5s_linear_infinite] -z-10 blur-[4px]" />\n            <div className="bg-[#111827] rounded-[15px] flex flex-col flex-1 relative z-10 overflow-hidden"'
text = text.replace(chat_original_open, chat_new_open)

# Notice I opened a new `div className="bg-[#111827] ..."` but did not close it.
# I need to find the end of the chat box and add an extra `</div>`.
# The chat box ends just before the quotes section:
#          </div>
#          
#          <div className="text-center mt-auto pb-4">
# We can replace this with two closing divs.
quotes_start = '          <div className="text-center mt-auto pb-4">'
text = text.replace(quotes_start, '  </div>\n' + quotes_start)

# 4. Remove the old watery-neon CSS animation so it's fully cleaned up
text = text.replace(
'''        @keyframes watery {
          0% { box-shadow: 0 0 10px rgba(62,180,137,0.3); border-color: rgba(62,180,137,0.4); }
          33% { box-shadow: 0 0 20px rgba(0,255,255,0.4); border-color: rgba(0,255,255,0.5); }
          66% { box-shadow: 0 0 15px rgba(255,0,255,0.3); border-color: rgba(255,0,255,0.4); }
          100% { box-shadow: 0 0 10px rgba(62,180,137,0.3); border-color: rgba(62,180,137,0.4); }
        }''', '')

text = text.replace(
'''        .watery-neon {
          animation: watery 8s infinite alternate ease-in-out;
          border-width: 1px;
          border-style: solid;
        }''', '')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Border updates configured successfully!")
