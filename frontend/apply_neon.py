import os

file_path = "src/components/VoiceAssistant.tsx"

with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Remove Jaagruth Dentals and add System Online
text = text.replace(
    '<p className="text-[12px] text-[#9CA3AF] font-medium">Jaagruth Dentals</p>',
    '<p className="text-[12px] text-[#A7F3D0]/60 font-medium tracking-widest uppercase">System Online</p>'
)

# 2. Add neon glow to the Header AI Icon
text = text.replace(
    'className="w-10 h-10 rounded-[10px] bg-[#111827] border border-[#1F2937] flex items-center justify-center text-[#3EB489] shadow-sm"',
    'className="w-10 h-10 rounded-[10px] bg-[#0B0F14] border border-[#3EB489]/50 flex items-center justify-center text-[#A7F3D0] shadow-[0_0_15px_rgba(62,180,137,0.4)]"'
)

# 3. Soften crisp white text to Cream (#FDFBF7) universally in the main UI
text = text.replace('text-white', 'text-[#FDFBF7]')

# 4. Add neon glow to the active mic button
text = text.replace(
    "isActive \n                      ? 'bg-[#0A2540] text-[#3EB489] hover:bg-[#0f3459]'",
    "isActive \n                      ? 'bg-[#0A2540] text-[#A7F3D0] border border-[#3EB489]/50 shadow-[0_0_20px_rgba(62,180,137,0.5)] hover:bg-[#0f3459]'"
)

# 5. Add neon glow to the listening ping ring
text = text.replace(
    'border border-[#3EB489]/30 blur-[2px] animate-[ping_2s_ease-out_infinite]',
    'border-2 border-[#A7F3D0]/60 shadow-[0_0_15px_#3EB489] blur-[1px] animate-[ping_2s_ease-out_infinite]'
)

# 6. Change primary green tags to bright neon mint
text = text.replace('text-[#3EB489]', 'text-[#A7F3D0]')
text = text.replace('bg-[#3EB489]', 'bg-[#A7F3D0]')

# 7. Add neon shadow to the voice matrix block
text = text.replace(
    'className="bg-[#111827] border border-[#1F2937] rounded-[14px] p-5 flex items-center justify-between shadow-sm relative overflow-hidden"',
    'className="bg-[#111827] border border-[#1F2937] rounded-[14px] p-5 flex items-center justify-between shadow-[0_0_10px_rgba(62,180,137,0.05)] relative overflow-hidden active:shadow-[0_0_15px_rgba(62,180,137,0.2)] transition-shadow"'
)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Neon edits applied successfully!")
