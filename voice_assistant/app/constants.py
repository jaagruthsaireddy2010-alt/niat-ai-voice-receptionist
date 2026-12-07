"""
constants.py
Filler phrases for the AI voice receptionist.
Played via Smallest.ai TTS only when the LLM genuinely takes longer than 1.4s.
"""

# 7 rotating English filler sets so Priya never repeats the same phrase back-to-back.
FILLER_SETS = [
    ["Just a second.", "Still checking...", "Almost there..."],
    ["Sure, one second.", "Looking that up...", "Nearly ready..."],
    ["Got it, give me a moment.", "Thanks for waiting...", "Just finalizing that..."],
    ["Hold on a sec.", "Checking the details...", "Almost done..."],
    ["Alright, checking now.", "Still looking...", "Thanks for your patience..."],
    ["Okay, one sec.", "Sorting that out...", "Nearly there..."],
    ["Right, let me check.", "Going over the details...", "Just a moment more..."],
]

# Only trigger a filler if the real reply hasn't started after 1.4 seconds
FILLER_FIRST_TRIGGER = 1.4
FILLER_INTERVAL      = 2.8