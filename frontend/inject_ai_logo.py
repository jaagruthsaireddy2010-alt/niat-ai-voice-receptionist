import os
import re

file_path = "src/components/VoiceAssistant.tsx"
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Inject the .m2 CSS into the existing <style> tag
new_css = """
            .m2 {
              position: relative;
              width: 32px;
              height: 32px;
              border-radius: 8px;
              background: linear-gradient(135deg, #1e1e24 10%, #050505 60%);
              display: flex;
              align-items: center;
              justify-content: center;
              user-select: none;
              animation: m2-gradient-shift 5s ease-in-out infinite;
              background-size: 200% 200%;
            }
            .m2 .logo {
              display: inline-block;
              vertical-align: baseline;
              user-select: none;
              font-size: 14px;
              color: white;
              background-image: linear-gradient(to right, #626262, #fff);
              -webkit-text-fill-color: transparent;
              -webkit-background-clip: text;
              font-weight: 800;
              letter-spacing: 0.5px;
            }
            .m2::before, .m2::after {
              --size: 3px;
              content: "";
              position: absolute;
              top: calc(var(--size) / -2);
              left: calc(var(--size) / -2);
              width: calc(100% + var(--size));
              height: calc(100% + var(--size));
              border-radius: 9px;
              background: radial-gradient(circle at 0 0, hsl(27deg 93% 60%), transparent),
                radial-gradient(circle at 100% 0, #00a6ff, transparent),
                radial-gradient(circle at 0 100%, #ff0056, transparent),
                radial-gradient(circle at 100% 100%, #6500ff, transparent);
            }
            .m2::after {
              --size: 1px;
              z-index: -1;
            }
            .m2::before {
              --size: 6px;
              z-index: -2;
              filter: blur(4px);
              animation: m2-blur 3s ease-in-out alternate infinite;
            }
            @keyframes m2-blur {
              to { filter: blur(6px); transform: scale(1.05); }
            }
            @keyframes m2-gradient-shift {
              0% { background-position: 0% 50%; }
              50% { background-position: 100% 50%; }
              100% { background-position: 0% 50%; }
            }
"""

# Insert right before </style>
text = text.replace('</style>', new_css + '</style>')

# 2. Add the `<div className="m2">...` to the header.
old_header = """<span className="text-sm font-semibold tracking-wide text-[#FDFBF7] flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-[#0A2540]" />
                Live Thread"""

new_header = """<span className="text-sm font-semibold tracking-wide text-[#FDFBF7] flex items-center gap-4">
                <div className="m2"><span className="logo">AI</span></div>
                Live Thread"""

text = text.replace(old_header, new_header)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("AI node injected successfully!")
