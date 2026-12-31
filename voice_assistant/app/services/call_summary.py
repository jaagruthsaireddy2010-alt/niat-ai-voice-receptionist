"""
Post-call summary extractor, lead detector, and closing-turn detector.
"""

import json
import re
from typing import Dict, List, Optional

NATIVE_LANG_LABELS = {
    "en": "English",
    "hi": "हिंदी",
    "ta": "தமிழ்",
    "te": "తెలుగు",
    "kn": "ಕನ್ನಡ",
    "mr": "मराठी",
    "bn": "বাংলা",
}

SUMMARY_SYSTEM_PROMPT = """You are a post-call summary extractor for FitLife Gym's AI voice receptionist (Priya).
Read the ENTIRE conversation transcript from start to finish and extract the caller's details.

Return ONLY a single valid JSON object with these exact keys:
{
  "name": "",
  "phone": "",
  "email": "",
  "about": "",
  "conclusion": "",
  "priority": "Normal",
  "intent": "General",
  "is_lead": false,
  "tags": []
}

Rules:
- "name": Caller's name written in clean English letters (e.g. "Vikram"). Leave "" if never shared.
- "phone": Caller's 10-digit Indian mobile number formatted as "+91 XXXXX XXXXX". Leave "" if never shared.
- "email": Caller's email address if shared, otherwise "".
- "about": 1 short, clear sentence in English summarizing what the caller asked about or requested.
- "conclusion": 1 short, clear sentence in English stating the final outcome, preferred time if any, and next step.
- "priority": MUST be one of "Urgent", "Hot", or "Normal".
- "intent": MUST be one of "Booking", "Pricing", "Injury/Medical", "Complaint", "General".
- "is_lead": true ONLY if the caller shared a phone number OR shared an email OR asked for a booking, trial, appointment, or callback. Otherwise false.
- "tags": Array of 1 to 3 short English labels (1-2 words each).
- ALWAYS write all fields in English even if the call was in another Indian language.
- Output ONLY raw JSON. No markdown fences, no commentary."""

_CLOSING_PHRASES = (
    "contact you", "reach out to you", "get in touch", "call you back", "call you soon",
    "choosing fitlife", "thank you for choosing", "thanks for choosing",
    "have a great day", "have a wonderful day", "have a nice day", "have a good day",
    "see you soon", "goodbye",
    "संपर्क करेंगे", "संपर्क करूँगी", "कॉल करेंगे", "चुनने के लिए", "आपका दिन शुभ", "अलविदा",
    "సంప్రదిస్తాం", "సంప్రదిస్తాము", "కాల్ చేస్తాం", "కాల్ చేస్తాము", "ఫోన్ చేస్తాం", "ఫోన్ చేస్తాము", "ఎంచుకున్నందుకు", "మంచి రోజు", "శుభ దినం",
    "தொடர்பு கொள்வோம்", "தொடர்புகொள்வோம்", "அழைப்போம்", "தேர்ந்தெடுத்ததற்கு", "நல்ல நாள்",
    "ಸಂಪರ್ಕಿಸುತ್ತೇವೆ", "ಸಂಪರ್ಕಿಸ್ತೇವೆ", "ಕರೆ ಮಾಡುತ್ತೇವೆ", "ಆಯ್ಕೆ ಮಾಡಿದ್ದಕ್ಕಾಗಿ", "ಶುಭ ದಿನ",
    "संपर्क साधू", "संपर्क करू", "कॉल करू", "निवडल्याबद्दल", "तुमचा दिवस शुभ",
    "যোগাযোগ করব", "কল করব", "বেছে নেওয়ার জন্য", "আপনার দিনটি শুভ", "শুভ দিন",
)

_LEAD_KEYWORDS = (
    "book", "booking", "appointment", "callback", "call back", "call me",
    "contact me", "schedule", "free trial", "book a trial", "want to join",
    "बुक", "बुकिंग", "कॉल बैक", "कॉल करना", "संपर्क",
    "బుక్", "కాల్ బ్యాక్", "బుకింగ్",
    "புக்", "கால் பேக்",
    "ಬುಕ್", "ಕಾಲ್ ಬ್ಯಾಕ್",
    "बुक करा", "कॉल बॅक",
    "বুক", "কল ব্যাক",
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"\b[6-9]\d{9}\b")


def is_closing_reply(text: str) -> bool:
    if not text:
        return False
    stripped = text.strip()
    if stripped.endswith("?"):
        return False
    tail = stripped.rsplit("?", 1)[-1].lower()
    return any(phrase in tail for phrase in _CLOSING_PHRASES)


def _parse_json_object(raw: str) -> dict:
    if not raw:
        return {}
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    return {}


def _detect_is_lead(
    full_transcript: List[Dict[str, str]],
    result: Dict[str, object],
    raw_llm_flag: object,
    known_phone: Optional[str],
) -> bool:
    if isinstance(raw_llm_flag, bool) and raw_llm_flag:
        return True
    if isinstance(raw_llm_flag, str) and raw_llm_flag.strip().lower() == "true":
        return True
    if result.get("phone") or result.get("email") or known_phone:
        return True
    if result.get("intent") == "Booking":
        return True

    user_text = " ".join(
        (m.get("content") or "") for m in full_transcript if m.get("role") == "user"
    )
    compact_user = user_text.replace(" ", "").replace("-", "")
    if _EMAIL_RE.search(user_text) or _PHONE_RE.search(compact_user):
        return True
    lower_user = user_text.lower()
    return any(kw in lower_user for kw in _LEAD_KEYWORDS)


async def extract_call_summary(
    llm_service,
    full_transcript: List[Dict[str, str]],
    preferred_language: Optional[str] = None,
    known_phone: Optional[str] = None,
    ended_reason: str = "completed",
) -> Dict[str, object]:
    if not full_transcript:
        return {}

    lines = []
    for idx, msg in enumerate(full_transcript, start=1):
        role = "Caller" if msg.get("role") == "user" else "Priya"
        content = (msg.get("content") or "").strip()
        if content:
            lines.append(f"{idx}. {role}: {content}")

    transcript_text = "\n".join(lines)
    if not transcript_text:
        return {}

    extra_note = ""
    if ended_reason == "inactivity":
        extra_note = (
            "\n\nNOTE: This call ended early because the caller stopped responding for 15 seconds. "
            "Extract ONLY details explicitly shared before the drop."
        )

    messages = [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"COMPLETE CALL TRANSCRIPT:\n{transcript_text}{extra_note}\n\nReturn the JSON summary:",
        },
    ]

    candidate_models = [llm_service.model]
    if getattr(llm_service, "provider", "") == "groq":
        for fallback in ("openai/gpt-oss-20b",):
            if fallback != llm_service.model:
                candidate_models.append(fallback)

    data = {}
    for model_name in candidate_models:
        if not model_name:
            continue
        is_gpt_oss = "gpt-oss" in model_name
        kwargs = {
            "model": model_name,
            "messages": messages,
            "max_tokens": 1024 if is_gpt_oss else 350,
            "temperature": 0.1,
            "stream": False,
        }
        if is_gpt_oss:
            kwargs["reasoning_effort"] = "low"
            kwargs["reasoning_format"] = "hidden"

        try:
            response = await llm_service.client.chat.completions.create(**kwargs)
            raw = (response.choices[0].message.content or "").strip()
            print(f"[Summary] Raw ({model_name}): {raw}")
            parsed = _parse_json_object(raw)
            if any(str(parsed.get(k) or "").strip() for k in ("name", "about", "conclusion")):
                data = parsed
                break
        except Exception as e:
            print(f"[Summary] Model {model_name} failed: {e}")

    result: Dict[str, object] = {}
    for key in ("name", "phone", "email", "about", "conclusion"):
        val = str(data.get(key) or "").strip()
        if val:
            result[key] = val

    if not result.get("email"):
        user_text = " ".join(
            (m.get("content") or "") for m in full_transcript if m.get("role") == "user"
        )
        email_match = _EMAIL_RE.search(user_text)
        if email_match:
            result["email"] = email_match.group(0)

    raw_priority = str(data.get("priority") or "").strip().title()
    result["priority"] = raw_priority if raw_priority in {"Urgent", "Hot", "Normal"} else "Normal"

    raw_intent = str(data.get("intent") or "").strip()
    result["intent"] = (
        raw_intent
        if raw_intent in {"Booking", "Pricing", "Injury/Medical", "Complaint", "General"}
        else "General"
    )

    if not result.get("phone") and known_phone and len(known_phone) == 10:
        result["phone"] = f"+91 {known_phone[:5]} {known_phone[5:]}"

    if preferred_language and preferred_language in NATIVE_LANG_LABELS:
        result["language"] = NATIVE_LANG_LABELS[preferred_language]

    raw_tags = data.get("tags")
    if isinstance(raw_tags, list):
        clean_tags = [str(t).strip() for t in raw_tags if str(t).strip()][:3]
        if clean_tags:
            result["tags"] = clean_tags

    result["is_lead"] = _detect_is_lead(
        full_transcript=full_transcript,
        result=result,
        raw_llm_flag=data.get("is_lead"),
        known_phone=known_phone,
    )

    return result