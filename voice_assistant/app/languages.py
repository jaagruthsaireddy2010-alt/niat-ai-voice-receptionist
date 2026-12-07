"""Supported call languages and the opening language-choice flow."""

import re
from typing import Optional

# code -> spoken name (also the name the LLM is told to use)
LANG_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "mr": "Marathi",
    "bn": "Bengali",
}

# Spoken or written forms Gladia may return for each language.
ALIASES = {
    "en": [
        "english", "inglish", "angrezi",
        "इंग्लिश", "इंग्लीश", "अंग्रेजी", "अंग्रेज़ी",
        "ఇంగ్లీష్", "ఇంగ్లిష్", "ஆங்கிலம்", "இங்கிலீஷ்",
        "ಇಂಗ್ಲಿಷ್", "ಇಂಗ್ಲೀಷ್", "ইংরেজি", "ইংলিশ",
    ],
    "hi": [
        "hindi", "hindhi", "hinde",
        "हिंदी", "हिन्दी", "హిందీ", "హింది",
        "இந்தி", "ஹிந்தி", "ಹಿಂದಿ", "হিন্দি",
    ],
    "ta": [
        "tamil", "tamizh", "thamizh", "tamiz",
        "தமிழ்", "தமிழ", "तमिल", "తమిళ్", "తమిళం", "ತಮಿಳು", "তামিল",
    ],
    "te": [
        "telugu", "telgu", "telgo", "tellugu", "telungu", "telegu",
        "తెలుగు", "तेलुगू", "तेलुगु", "तेलगु", "தெலுங்கு", "ತೆಲುಗು", "তেলুগু", "তেলেগু",
    ],
    "kn": [
        "kannada", "kanada", "cannada", "kannad", "kanad",
        "ಕನ್ನಡ", "कन्नड़", "कन्नड", "కన్నడ", "கன்னடம்", "কন্নড়",
    ],
    "mr": [
        "marathi", "marati",
        "मराठी", "మరాఠీ", "మరాఠి", "மராத்தி", "ಮರಾಠಿ", "মারাঠি",
    ],
    "bn": [
        "bengali", "bangla", "bangali", "bengoli",
        "বাংলা", "বাঙালি", "बंगाली", "बांग्ला", "బెంగాలీ", "బెంగాలి", "வங்காளம்", "பெங்காலி", "ಬೆಂಗಾಲಿ",
    ],
}

# Languages callers ask for that this receptionist cannot speak.
OTHER_LANGUAGES = [
    "spanish", "french", "german", "arabic", "chinese", "mandarin", "japanese",
    "korean", "russian", "portuguese", "italian", "urdu", "punjabi", "panjabi",
    "gujarati", "malayalam", "malayalam", "odia", "oriya", "assamese", "dutch",
    "turkish", "vietnamese", "thai", "polish", "greek", "hebrew", "persian",
    "farsi", "swedish", "indonesian", "nepali", "sinhala", "sanskrit",
    "മലയാളം", "ਪੰਜਾਬੀ", "ગુજરાતી", "اردو",
]

LANGUAGE_LIST = "English, Hindi, Tamil, Telugu, Kannada, Marathi, or Bengali"

CONFIRM = {
    "en": "Great, we will continue in English. How can I help you today?",
    "hi": "बहुत अच्छा। अब हम हिंदी में बात करेंगे। बताइए, मैं आपकी कैसे मदद करूँ?",
    "ta": "சரி. இனி நாம் தமிழில் பேசுவோம். நான் உங்களுக்கு எப்படி உதவலாம்?",
    "te": "సరే. ఇక మనం తెలుగులో మాట్లాడుతాం. నేను మీకు ఎలా సహాయం చేయగలను?",
    "kn": "ಸರಿ. ಇನ್ನು ನಾವು ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡೋಣ. ನಾನು ನಿಮಗೆ ಹೇಗೆ ಸಹಾಯ ಮಾಡಲಿ?",
    "mr": "ठीक आहे. आता आपण मराठीत बोलूया. मी तुम्हाला कशी मदत करू?",
    "bn": "ঠিক আছে। এখন আমরা বাংলায় কথা বলব। আমি আপনাকে কীভাবে সাহায্য করতে পারি?",
}

SWITCH_ACK = {
    "en": "Sure, switching to English. How can I help you?",
    "hi": "ठीक है, अब हम हिंदी में बात करेंगे। बताइए।",
    "ta": "சரி, இனி தமிழில் பேசுவோம். சொல்லுங்கள்.",
    "te": "సరే, ఇక తెలుగులో మాట్లాడుతాం. చెప్పండి.",
    "kn": "ಸರಿ, ಇನ್ನು ಕನ್ನಡದಲ್ಲಿ ಮಾತನಾಡೋಣ. ಹೇಳಿ.",
    "mr": "ठीक आहे, आता मराठीत बोलूया. सांगा.",
    "bn": "ঠিক আছে, এখন বাংলায় বলছি। বলুন।",
}

# Short hold phrases in the caller's language. TTS language stays "auto".
LANGUAGE_FILLERS = {
    "en": ["One moment.", "Still checking.", "Thanks for waiting.", "Almost there."],
    "hi": ["एक पल।", "देख रही हूँ।", "धन्यवाद, रुकिए।", "लगभग हो गया।"],
    "ta": ["ஒரு நிமிடம்.", "பார்க்கிறேன்.", "காத்திருங்கள்.", "கிட்டத்தட்ட முடிந்தது."],
    "te": ["ఒక్క నిమిషం.", "చూస్తున్నాను.", "వేచి ఉండండి.", "దాదాపు అయింది."],
    "kn": ["ಒಂದು ನಿಮಿಷ.", "ನೋಡ್ತಿದ್ದೇನೆ.", "ಸ್ವಲ್ಪ ಕಾಯಿರಿ.", "ಬಹುತೇಕ ಆಯಿತು."],
    "mr": ["एक क्षण.", "बघते आहे.", "थांबा थोडं.", "जवळपास झालं."],
    "bn": ["একটু অপেক্ষা করুন।", "দেখছি।", "এক মুহূর্ত।", "প্রায় হয়ে গেছে।"],
}

RETRY = (
    f"I didn't catch the language. Please say one of these: {LANGUAGE_LIST}."
)
UNSUPPORTED = (
    f"Sorry, I don't support that language. I can speak {LANGUAGE_LIST}. Which one would you like?"
)
CLARIFY_HI_MR = "I can continue in Hindi or Marathi. Which one would you like?"

_SWITCH_HINTS = (
    "switch", "change", "speak in", "talk in", "continue in", "language",
    "మాట్లాడ", "భాష", "మార్చ",          # Telugu
    "बोल", "बात", "भाषा", "बदल",        # Hindi / Marathi
    "பேச", "மொழி", "மாற்ற",              # Tamil
    "ಮಾತನಾಡ", "ಮಾತಾಡ", "ಭಾಷೆ",          # Kannada
    "কথা", "বল", "ভাষা",                 # Bengali
)


def _mentions(original: str, lowered: str, alias: str) -> bool:
    if any(ord(ch) > 127 for ch in alias):
        return alias in original
    return re.search(rf"\b{re.escape(alias)}\b", lowered) is not None


def mentioned_codes(text: str) -> list:
    original = text.strip()
    lowered = original.lower()
    found = []
    for code, aliases in ALIASES.items():
        if any(_mentions(original, lowered, alias) for alias in aliases):
            found.append(code)
    return found


def mentioned_unsupported(text: str) -> bool:
    original = text.strip()
    lowered = original.lower()
    return any(_mentions(original, lowered, name) for name in OTHER_LANGUAGES)


def dominant_script(text: str) -> Optional[str]:
    """Map a unique writing system to a language. Hindi and Marathi share Devanagari."""
    counts = {"deva": 0, "bn": 0, "ta": 0, "te": 0, "kn": 0}
    for ch in text:
        o = ord(ch)
        if 0x0900 <= o <= 0x097F:
            counts["deva"] += 1
        elif 0x0980 <= o <= 0x09FF:
            counts["bn"] += 1
        elif 0x0B80 <= o <= 0x0BFF:
            counts["ta"] += 1
        elif 0x0C00 <= o <= 0x0C7F:
            counts["te"] += 1
        elif 0x0C80 <= o <= 0x0CFF:
            counts["kn"] += 1
    best = max(counts, key=counts.get)
    if counts[best] < 2:
        return None
    if best == "deva":
        return "deva"
    return best


def _is_mostly_the_name(text: str, code: str) -> bool:
    cleaned = text
    for alias in ALIASES[code]:
        cleaned = re.sub(re.escape(alias), " ", cleaned, flags=re.IGNORECASE)
    for word in (
        "please", "speak", "talk", "in", "language", "i", "want", "wanna",
        "would", "like", "prefer", "to", "continue", "can", "we", "the", "my",
        "me", "only", "just", "hello", "hi", "hey", "ok", "okay", "yes", "yeah",
        "sure", "go", "with", "use", "choose", "select", "let", "lets", "us",
        "im", "am", "comfortable", "for", "now", "will", "ill",
    ):
        cleaned = re.sub(rf"\b{word}\b", " ", cleaned, flags=re.IGNORECASE)
    for native_filler in (
        "లో", "మాట్లాడుతాను", "మాట్లాడాలి", "నాకు", "నేను",
        "में", "बोलना", "बात", "करना", "करें", "है", "हूँ", "मुझे", "मैं",
        "ದಲ್ಲಿ", "ಮಾತನಾಡೋಣ", "ಮಾತಾಡಬೇಕು", "ನನಗೆ", "ನಾನು",
        "இல்", "பேச", "பேசலாம்", "எனக்கு", "நான்",
        "त", "बोलूया", "बोलायचं", "मला", "मी",
        "য়", "কথা", "বলব", "আমি",
    ):
        cleaned = cleaned.replace(native_filler, " ")
    letters = re.sub(r"[\W_]+", "", cleaned, flags=re.UNICODE)
    return len(letters) < 4


def resolve_language_choice(text: str) -> dict:
    """Decide what the caller's first answer means.

    Returns {"kind": "chosen"|"unsupported"|"unclear"|"clarify", "code": str|None, "passthrough": bool}
    passthrough means the utterance also contains a real request to answer after locking.
    """
    codes = mentioned_codes(text)
    if len(codes) == 1:
        code = codes[0]
        return {
            "kind": "chosen",
            "code": code,
            "passthrough": not _is_mostly_the_name(text, code),
        }
    if len(codes) > 1:
        return {"kind": "unclear", "code": None, "passthrough": False}

    if mentioned_unsupported(text):
        return {"kind": "unsupported", "code": None, "passthrough": False}

    script = dominant_script(text)
    # Only auto-lock from script alone if the caller spoke a real sentence (not a 2-word mishear)
    if script == "deva":
        return {"kind": "clarify", "code": None, "passthrough": False}
    if script in LANG_NAMES and len(text.split()) >= 4 and len(text.strip()) >= 18:
        return {"kind": "chosen", "code": script, "passthrough": True}

    return {"kind": "unclear", "code": None, "passthrough": False}


def detect_language_switch(text: str) -> Optional[str]:
    """Return a language code when the caller clearly asks to change language."""
    codes = mentioned_codes(text)
    if len(codes) != 1:
        return None
    lowered = text.lower()
    explicit = any(hint in lowered for hint in _SWITCH_HINTS)
    if explicit or len(text.split()) <= 3:
        return codes[0]
    return None
