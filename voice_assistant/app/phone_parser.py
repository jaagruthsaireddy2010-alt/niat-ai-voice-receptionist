"""
Robust multilingual spoken phone-number parser for Indian voice calls.
Handles:
- Single digits in English, Telugu, Hindi, Marathi, Tamil, Kannada, Bengali
- English digit words transcribed in native scripts (e.g. "నైన్ డబల్ ఎయిట్")
- Multipliers: double, triple, quadruple (plus common STT glitches like "డబ్బా లేట్")
- Compound 2-digit numbers (e.g. "ninety eight", "seventy five", "sixteen")
- Mixed numerals and words (e.g. "9886 సెవెన్ ఫైవ్ వన్ డబల్ సిక్స్2")
- Cross-turn accumulation when caller pauses mid-number
- +91 / leading-0 stripping and mid-sentence restart recovery
"""

import re
from typing import List, Optional, Tuple

# Native script Unicode numerals -> ASCII 0-9
_UNICODE_DIGIT_TRANS = str.maketrans(
    "०१२३४५६७८९"   # Devanagari (Hindi / Marathi)
    "౦౧౨౩౪౫౬౭౮౯"   # Telugu
    "೦೧೨೩೪೫೬೭೮೯"   # Kannada
    "০১২৩৪৫৬৭৮৯"   # Bengali
    "௦௧௨௩௪௫௬௭௮௯",  # Tamil
    "0123456789" * 5,
)

# Common multi-word STT corruptions (especially Deepgram on Indian accents)
_PHRASE_FIXES = [
    # "double eight" frequently misheard as "dabba late" / "double late"
    (r"డబ్బా\s*లేట్", "double eight"),
    (r"డబల్\s*లేట్", "double eight"),
    (r"డబుల్\s*లేట్", "double eight"),
    (r"డబ్బు\s*లేట్", "double eight"),
    (r"डबल\s*लेट", "double eight"),
    (r"डब्बा\s*लेट", "double eight"),
    (r"\bdouble\s+late\b", "double eight"),
    (r"\bdabba\s+late\b", "double eight"),
    # "w 8" / "w 6" misheard for "double 8" / "double 6"
    (r"\bw\s*([0-9])\b", r"double \1"),
    # "double" spoken as "dabba" before a digit word
    (r"డబ్బా(?=\s+(?:జీరో|వన్|టూ|టు|త్రీ|ఫోర్|ఫైవ్|సిక్స్|సెవెన్|ఎయిట్|నైన్|\d))", "double"),
]

_SINGLE_DIGITS = {
    # English
    "zero": "0", "oh": "0", "o": "0", "naught": "0", "nought": "0",
    "one": "1", "won": "1",
    "two": "2", "to": "2", "too": "2",
    "three": "3", "tree": "3",
    "four": "4", "for": "4", "fore": "4",
    "five": "5",
    "six": "6", "sicks": "6",
    "seven": "7",
    "eight": "8", "ate": "8",
    "nine": "9", "nain": "9",

    # English digits in Telugu script
    "జీరో": "0", "జిరో": "0", "జీరొ": "0", "ఓ": "0",
    "వన్": "1", "వన్ను": "1",
    "టూ": "2", "టు": "2",
    "త్రీ": "3", "త్రి": "3",
    "ఫోర్": "4", "ఫోరు": "4",
    "ఫైవ్": "5", "ఫైవు": "5", "ఫై": "5",
    "సిక్స్": "6", "సిక్సు": "6",
    "సెవెన్": "7", "సెవన్": "7", "సెవెను": "7",
    "ఎయిట్": "8", "ఏయిట్": "8", "ఎట్": "8", "ఎయిటు": "8",
    "నైన్": "9", "నైను": "9",

    # Native Telugu digits
    "సున్నా": "0", "సున్న": "0",
    "ఒకటి": "1", "ఒక్కటి": "1",
    "రెండు": "2",
    "మూడు": "3",
    "నాలుగు": "4",
    "ఐదు": "5", "అయిదు": "5",
    "ఆరు": "6",
    "ఏడు": "7",
    "ఎనిమిది": "8",
    "తొమ్మిది": "9",

    # English + Native Hindi / Marathi (Devanagari)
    "जीरो": "0", "ज़ीरो": "0", "जिरो": "0", "शून्य": "0", "ओ": "0",
    "वन": "1", "एक": "1",
    "टू": "2", "टु": "2", "दो": "2", "दोन": "2",
    "थ्री": "3", "तीन": "3",
    "फोर": "4", "फ़ोर": "4", "चार": "4",
    "फाइव": "5", "फ़ाइव": "5", "पांच": "5", "पाँच": "5", "पाच": "5",
    "सिक्स": "6", "छह": "6", "छे": "6", "छ": "6", "सहा": "6",
    "सेवन": "7", "सेवेन": "7", "सात": "7",
    "एट": "8", "एइट": "8", "आठ": "8",
    "नाइन": "9", "नौ": "9", "नऊ": "9",

    # English + Native Tamil
    "ஜீரோ": "0", "பூஜ்ஜியம்": "0",
    "ஒன்": "1", "ஒன்று": "1", "ஒண்ணு": "1",
    "டூ": "2", "இரண்டு": "2", "ரெண்டு": "2",
    "த்ரீ": "3", "மூன்று": "3", "மூணு": "3",
    "ஃபோர்": "4", "போர்": "4", "நான்கு": "4", "நாலு": "4",
    "ஃபைவ்": "5", "பைவ்": "5", "ஐந்து": "5", "அஞ்சு": "5",
    "சிக்ஸ்": "6", "ஆறு": "6",
    "செவன்": "7", "ஏழு": "7",
    "எய்ட்": "8", "எட்டு": "8",
    "நைன்": "9", "ஒன்பது": "9",

    # English + Native Kannada
    "ಜೀರೋ": "0", "ಸೊನ್ನೆ": "0",
    "ಒನ್": "1", "ಒಂದು": "1",
    "ಟೂ": "2", "ಎರಡು": "2",
    "ತ್ರೀ": "3", "ಮೂರು": "3",
    "ಫೋರ್": "4", "ನಾಲ್ಕು": "4",
    "ಫೈವ್": "5", "ಐದು": "5",
    "ಸಿಕ್ಸ್": "6", "ಆರು": "6",
    "ಸೆವೆನ್": "7", "ಏಳು": "7",
    "ಎಯ್ಟ್": "8", "ಏಟ್": "8", "ಎಂಟು": "8",
    "ನೈನ್": "9", "ಒಂಬತ್ತು": "9",

    # English + Native Bengali
    "জিরো": "0", "শূন্য": "0",
    "ওয়ান": "1", "এক": "1",
    "টু": "2", "দুই": "2",
    "থ্রি": "3", "তিন": "3",
    "ফোর": "4", "চার": "4",
    "ফাইভ": "5", "পাঁচ": "5",
    "সিক্স": "6", "ছয়": "6", "ছয়": "6",
    "সেভেন": "7", "সাত": "7",
    "এইট": "8", "আট": "8",
    "নাইন": "9", "নয়": "9", "নয়": "9",
}

# Compound teens (10-19)
_TEENS = {
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
    "fourteen": "14", "fifteen": "15", "sixteen": "16",
    "seventeen": "17", "eighteen": "18", "nineteen": "19",
    # Telugu / Hindi common spoken English teens
    "టెన్": "10", "ఎలెవన్": "11", "ట్వెల్వ్": "12", "థర్టీన్": "13",
    "ఫోర్టీన్": "14", "ఫిఫ్టీన్": "15", "సిక్స్టీన్": "16",
    "సెవెంటీన్": "17", "ఎయిటీన్": "18", "నైంటీన్": "19",
    "पది": "10", "పది": "10",
    "दस": "10", "ग्यारह": "11", "बारह": "12", "तेरह": "13",
    "चौदह": "14", "पंद्रह": "15", "सोलह": "16", "सत्रह": "17",
    "अठारह": "18", "उन्नीस": "19",
}

# Tens (20, 30, ..., 90) — can combine with a following 1-9 digit
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    # Telugu-script English tens + native Telugu tens
    "ట్వంటీ": 20, "థర్టీ": 30, "ఫార్టీ": 40, "ఫిఫ్టీ": 50,
    "సిక్స్టీ": 60, "సెవెంటీ": 70, "ఎయిటీ": 80, "నైంటీ": 90,
    "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50,
    "అరవై": 60, "డెబ్బై": 70, "ఎనభై": 80, "తొంభై": 90,
    # Hindi tens
    "ट्वेंटी": 20, "थर्टी": 30, "फोर्टी": 40, "फिफ्टी": 50,
    "सिक्स्टी": 60, "सेवंटी": 70, "एटी": 80, "नाइंटी": 90,
    "बीस": 20, "तीस": 30, "चालीस": 40, "पचास": 50,
    "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90,
}

_MULTIPLIERS = {
    "double": 2, "dbl": 2, "dabal": 2,
    "డబల్": 2, "డబుల్": 2, "డబ్బు": 2,
    "डबल": 2, "दबल": 2,
    "டபுள்": 2, "டபள்": 2,
    "ಡಬಲ್": 2, "ಡಬುಲ್": 2,
    "ডাবল": 2, "ডবল": 2,

    "triple": 3, "trible": 3, "tripal": 3,
    "ట్రిపుల్": 3, "ట్రిబల్": 3, "ట్రిపల్": 3,
    "ट्रिपल": 3, "त्रिपल": 3,
    "டிரிபிள்": 3, "ட்ரிபிள்": 3,
    "ಟ್ರಿಪಲ್": 3, "ಟ್ರಿಬಲ್": 3,
    "ট্রিপল": 3,

    "quadruple": 4,
}

_HUNDRED_WORDS = {"hundred", "హండ్రెడ్", "వంద", "सौ", "हंड्रेड"}

# Tiny hesitation words that shouldn't cancel a pending "double"
_HESITATION_WORDS = {"uh", "um", "er", "and", "అండ్", "ఆ", "और"}

# Keywords indicating the AI's last question asked for a phone number
_PHONE_ASK_HINTS = (
    "phone", "mobile", "number", "contact", "digit",
    "ఫోన్", "మొబైల్", "నంబర్", "అంకెల",
    "फोन", "मोबाइल", "नंबर", "क्रमांक",
    "போன்", "மொபைல்", "எண்", "நம்பர்",
    "ಫೋನ್", "ಮೊಬೈಲ್", "ನಂಬರ್", "ಸಂಖ್ಯೆ",
    "ফোন", "মোবাইল", "নম্বর", "নাম্বার",
)


def is_asking_for_phone(last_ai_message: str) -> bool:
    if not last_ai_message:
        return False
    low = last_ai_message.lower()
    return any(hint in low for hint in _PHONE_ASK_HINTS)


def extract_phone_digits(text: str) -> str:
    """Convert any spoken mix of numerals, digit words, tens, and double/triple into ASCII digits."""
    if not text:
        return ""

    cleaned = text.translate(_UNICODE_DIGIT_TRANS)
    cleaned = cleaned.replace("\u200c", "").replace("\u200d", "")

    for pattern, repl in _PHRASE_FIXES:
        cleaned = re.sub(pattern, repl, cleaned, flags=re.IGNORECASE)

    # Separate digits glued to letters/scripts: "సిక్స్2" -> "సిక్స్ 2"
    cleaned = re.sub(r"(\d+)", r" \1 ", cleaned)
    # Split hyphens/slashes
    cleaned = re.sub(r"[-/]", " ", cleaned)

    tokens = [t.strip(".,!?;:\"'()+") for t in cleaned.split()]

    digits: List[str] = []
    mult = 1
    pending_tens: Optional[int] = None

    def flush_tens():
        nonlocal pending_tens
        if pending_tens is not None:
            digits.append(str(pending_tens))
            pending_tens = None

    for tok in tokens:
        low = tok.lower()
        if not low:
            continue

        # Multipliers: double / triple
        if low in _MULTIPLIERS:
            flush_tens()
            mult = _MULTIPLIERS[low]
            continue

        # Tens: twenty .. ninety
        if low in _TENS:
            flush_tens()
            if mult > 1:
                digits.append(str(_TENS[low]) * mult)
                mult = 1
            else:
                pending_tens = _TENS[low]
            continue

        # Teens: ten .. nineteen
        if low in _TEENS:
            flush_tens()
            digits.append(_TEENS[low] * mult)
            mult = 1
            continue

        # Hundred: e.g. "five hundred" -> "500"
        if low in _HUNDRED_WORDS:
            flush_tens()
            if digits and len(digits[-1]) == 1 and digits[-1].isdigit():
                digits[-1] = digits[-1] + "00"
            mult = 1
            continue

        # Single spoken digit word
        if low in _SINGLE_DIGITS:
            d = _SINGLE_DIGITS[low]
            # Avoid false positives on English "to"/"for"/"oh" when not near other digits
            if low in ("to", "for", "o") and mult == 1 and not digits and pending_tens is None:
                continue
            if pending_tens is not None and d != "0" and mult == 1:
                digits.append(str(pending_tens + int(d)))
                pending_tens = None
            else:
                flush_tens()
                digits.append(d * mult)
                mult = 1
            continue

        # Raw ASCII numeral token (e.g., "9886", "2", "62", "88")
        if tok.isdigit():
            flush_tens()
            if mult > 1:
                if len(tok) == 1:
                    digits.append(tok * mult)
                elif len(tok) == mult and len(set(tok)) == 1:
                    # STT already repeated it (e.g. "double 88" -> keep "88")
                    digits.append(tok)
                else:
                    # STT merged next digit (e.g. "double 62" -> "662")
                    digits.append(tok[0] * mult + tok[1:])
                mult = 1
            else:
                digits.append(tok)
            continue

        # Hesitation word: keep pending multiplier alive for 1 word
        if low in _HESITATION_WORDS:
            continue

        # Any unrelated word resets pending state
        flush_tens()
        mult = 1

    flush_tens()
    return "".join(digits)


def normalize_indian_phone(raw_digits: str) -> Optional[str]:
    """Return a clean 10-digit Indian mobile number if present, else None."""
    if not raw_digits:
        return None

    # Exact 10 digits
    if len(raw_digits) == 10:
        return raw_digits

    # +91 / 91 prefix (12 digits)
    if len(raw_digits) == 12 and raw_digits.startswith("91") and raw_digits[2] in "6789":
        return raw_digits[2:]

    # Leading 0 prefix (11 digits)
    if len(raw_digits) == 11 and raw_digits.startswith("0") and raw_digits[1] in "6789":
        return raw_digits[1:]

    # Caller stumbled and restarted mid-sentence -> check clean trailing 10 digits
    if len(raw_digits) > 10:
        tail = raw_digits[-10:]
        if tail[0] in "6789":
            return tail

    return None


def merge_partial_digits(existing: str, incoming: str) -> str:
    """Merge two partial phone chunks, deduplicating overlap if caller repeated 1-3 digits."""
    if not existing:
        return incoming
    if not incoming:
        return existing

    # If incoming itself is already a full valid phone number, replace old buffer
    if normalize_indian_phone(incoming):
        return incoming

    # Caller restarted from the beginning or gave a fresh 6+ digit attempt
    if (len(existing) >= 2 and len(incoming) >= 2 and incoming[:2] == existing[:2]) or len(incoming) >= 6:
        return incoming

    combined = existing + incoming
    if len(combined) <= 10:
        return combined

    # Check if caller overlapped the last k digits of existing with first k digits of incoming
    max_ov = min(len(existing), len(incoming), 5)
    for k in range(max_ov, 0, -1):
        if existing.endswith(incoming[:k]):
            deduped = existing + incoming[k:]
            if len(deduped) == 10:
                return deduped

    return combined


def format_for_speech(phone_10: str) -> str:
    """Space out digits so TTS reads '9 8 8 6 7 5 1 6 6 2' cleanly instead of 'nine billion...'."""
    return " ".join(phone_10)


def process_phone_turn(
    user_text: str,
    phone_buffer: str,
    asking_phone: bool,
) -> Tuple[Optional[str], str, Optional[str]]:
    """
    Analyze one caller utterance for phone numbers without affecting normal turns.

    Returns: (llm_hint_note, updated_phone_buffer, confirmed_10_digit_phone)
    """
    turn_digits = extract_phone_digits(user_text)

    # Not currently collecting a phone number:
    # Only trigger if this single utterance clearly contains a full phone number
    if not asking_phone and not phone_buffer:
        confirmed = normalize_indian_phone(turn_digits)
        if confirmed:
            spoken = format_for_speech(confirmed)
            note = (
                f"[CONFIRMED 10-DIGIT PHONE NUMBER: {confirmed} "
                f"(read aloud as: {spoken}) — DO NOT recount or ask to repeat; "
                f"confirm it and move to the next step]"
            )
            return note, "", confirmed
        return None, "", None

    # Currently in phone-collection mode:
    # If caller changed topic (no digits at all), reset buffer cleanly
    if not turn_digits:
        return None, "", None

    # Check if this turn alone is already a complete 10-digit number
    direct = normalize_indian_phone(turn_digits)
    if direct:
        spoken = format_for_speech(direct)
        note = (
            f"[CONFIRMED 10-DIGIT PHONE NUMBER: {direct} "
            f"(read aloud as: {spoken}) — DO NOT recount or ask to repeat; "
            f"confirm it and move to the next step]"
        )
        return note, "", direct

    # Otherwise accumulate with previous partial digits
    merged = merge_partial_digits(phone_buffer, turn_digits)
    confirmed = normalize_indian_phone(merged)
    if confirmed:
        spoken = format_for_speech(confirmed)
        note = (
            f"[CONFIRMED 10-DIGIT PHONE NUMBER: {confirmed} "
            f"(read aloud as: {spoken}) — DO NOT recount or ask to repeat; "
            f"confirm it and move to the next step]"
        )
        return note, "", confirmed

    # Still incomplete (< 10 digits): keep in buffer and guide LLM
    if len(merged) < 10:
        remaining = 10 - len(merged)
        note = (
            f"[PARTIAL PHONE SO FAR: {format_for_speech(merged)} "
            f"({len(merged)}/10 digits) — ask the caller ONLY for the remaining "
            f"{remaining} digits]"
        )
        return note, merged, None

    # >10 digits that still didn't match a valid mobile number -> reset buffer and ask again
    note = (
        f"[PHONE NUMBER UNCLEAR: heard {len(merged)} digits ({merged}) — "
        f"politely ask caller to repeat their 10-digit mobile number]"
    )
    return note, "", None