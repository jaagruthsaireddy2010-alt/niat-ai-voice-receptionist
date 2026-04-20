"""
constants.py
Filler phrases for the AI voice receptionist.
Played via Deepgram TTS while Groq LLM is still generating.

Timer series:
  0.8s → filler 1
  2.8s → filler 2
  4.8s → filler 3
  6.8s → filler 4
  ...every 2s after that
"""

import random

# ── Filler Sets ────────────────────────────────────────────────
# 7 rotating sets of fillers to make the conversation feel natural across many questions.
# Each set contains a 0.8s phrase and a 2.8s phrase.
FILLER_SETS = [
    ["Umm, just a moment.", "Still checking...", "Sorting through it now...", "Just finalizing the details..."],
    ["Sure, one second.", "Still looking...", "Sorry about the hold up...", "Just waiting for it to load..."],
    ["Got it, just a moment.", "Thanks for your patience...", "Thanks for waiting...", "Almost done checking that..."],
    ["Hold on a sec.", "Scanning the details...", "Going over the details...", "I appreciate your patience, nearly there..."],
    ["Absolutely, checking now.", "Still checking...", "Sorry about the hold up...", "Just finalizing the details..."],
    ["Okay, give me a second.", "Still looking...", "Thanks for waiting...", "Just waiting for it to load..."],
    ["Right, checking that.", "Sorting things out...", "I appreciate the wait...", "Nearly done with that..."],
]

# ── Timer series ──────────────────────────────────────────────────
FILLER_FIRST_TRIGGER = 0.2   # Wait 0.2s before the first filler (zero-latency enabled by cache)
FILLER_INTERVAL      = 2.0   # Wait 2.0s more before playing the second filler