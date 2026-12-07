"""
Post-call summary extractor and closing-turn detector.
Reads the entire conversation transcript after the call concludes and returns
structured English fields for the Call Summary card.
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
  "about": "",
  "conclusion": "",
  "priority": "Normal",
  "intent": "General",
  "tags": []
}

Rules:
- "name": Caller's name written in clean English letters (e.g. "Vikram"). Leave "" if never shared.
- "phone": Caller's 10-digit Indian mobile number formatted as "+91 XXXXX XXXXX" (e.g. "+91 77600 21662"). Extract from digits or spoken words like "double seven six...". Leave "" if never shared.
- "about": 1 short, clear sentence in English summarizing what the caller asked about or requested.
- "conclusion": 1 short, clear sentence in English stating the final outcome, preferred time if any, and next step.
- "priority": MUST be exactly one of:
  - "Urgent" (caller mentions an injury, pain, medical/physio issue, complaint, or needs immediate same-day attention)
  - "Hot" (caller wants to join, book a membership/PT/trial today or tomorrow, or confirmed callback details)
  - "Normal" (general enquiry, checking prices/timings, or casual browsing)
- "intent": MUST be exactly one of: "Booking", "Pricing", "Injury/Medical", "Complaint", "General".
- "tags": Array of 1 to 3 short English labels (1-2 words each, e.g. ["Annual Plan", "Callback", "Confirmed"]).
- ALWAYS write all fields in English even if the call was in Hindi, Telugu, Tamil, Kannada, Marathi, or Bengali.
- Output ONLY raw JSON. No markdown fences, no commentary."""

# Closing phrases across all 7 languages — works even when a phone number or gym name sits in the sentence
_CLOSING_PHRASES = (
    # English
    "contact you",
    "reach out to you",
    "get in touch",
    "call you back",
    "call you soon",
    "choosing fitlife",
    "thank you for choosing",
    "thanks for choosing",
    "have a great day",
    "have a wonderful day",
    "have a nice day",
    "have a good day",
    "see you soon",
    "goodbye",
    # Hindi
    "संपर्क करेंगे",
    "संपर्क करूँगी",
    "कॉल करेंगे",
    "चुनने के लिए",
    "आपका दिन शुभ",
    "अलविदा",
    # Telugu
    "సంప్రదిస్తాం",
    "సంప్రదిస్తాము",
    "కాల్ చేస్తాం",
    "కాల్ చేస్తాము",
    "ఫోన్ చేస్తాం",
    "ఫోన్ చేస్తాము",
    "ఎంచుకున్నందుకు",
    "మంచి రోజు",
    "శుభ దినం",
    # Tamil
    "தொடர்பு கொள்வோம்",
    "தொடர்புகொள்வோம்",
    "அழைப்போம்",
    "தேர்ந்தெடுத்ததற்கு",
    "நல்ல நாள்",
    # Kannada
    "ಸಂಪರ್ಕಿಸುತ್ತೇವೆ",
    "ಸಂಪರ್ಕಿಸ್ತೇವೆ",
    "ಕರೆ ಮಾಡುತ್ತೇವೆ",
    "ಆಯ್ಕೆ ಮಾಡಿದ್ದಕ್ಕಾಗಿ",
    "ಶುಭ ದಿನ",
    # Marathi
    "संपर्क साधू",
    "संपर्क करू",
    "कॉल करू",
    "निवडल्याबद्दल",
    "तुमचा दिवस शुभ",
    # Bengali
    "যোগাযোগ করব",
    "কল করব",
    "বেছে নেওয়ার জন্য",
    "আপনার দিনটি শুভ",
    "শুভ দিন",
)


def is_closing_reply(text: str) -> bool:
    """Return True when Priya ends with the final callback/closing message (not a question)."""
    if not text:
        return False
    stripped = text.strip()
    if stripped.endswith("?"):
        return False
    # Check everything after the last question mark so an earlier question doesn't block a real closing
    tail = stripped.rsplit("?", 1)[-1].lower()
    return any(phrase in tail for phrase in _CLOSING_PHRASES)


def _parse_json_object(raw: str) -> dict:
    """Safely extract a JSON object from raw LLM output."""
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


async def extract_call_summary(
    llm_service,
    full_transcript: List[Dict[str, str]],
    preferred_language: Optional[str] = None,
    known_phone: Optional[str] = None,
    ended_reason: str = "completed",
) -> Dict[str, object]:
    """Send the complete call transcript to the LLM and parse structured JSON fields."""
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
            "Extract ONLY details explicitly shared before the drop, leave unshared fields as empty strings \"\", "
            "and mention in 'conclusion' that the call ended due to caller inactivity."
        )

    messages = [
        {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"COMPLETE CALL TRANSCRIPT:\n{transcript_text}{extra_note}\n\nReturn the JSON summary:",
        },
    ]

    # Always try the already-working main model first, then fast Groq fallbacks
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
    for key in ("name", "phone", "about", "conclusion"):
        val = str(data.get(key) or "").strip()
        if val:
            result[key] = val

    raw_priority = str(data.get("priority") or "").strip().title()
    if raw_priority in {"Urgent", "Hot", "Normal"}:
        result["priority"] = raw_priority

    raw_intent = str(data.get("intent") or "").strip()
    if raw_intent in {"Booking", "Pricing", "Injury/Medical", "Complaint", "General"}:
        result["intent"] = raw_intent

    raw_priority = str(data.get("priority") or "").strip().title()
    if raw_priority in {"Urgent", "Hot", "Normal"}:
        result["priority"] = raw_priority

    raw_intent = str(data.get("intent") or "").strip()
    if raw_intent in {"Booking", "Pricing", "Injury/Medical", "Complaint", "General"}:
        result["intent"] = raw_intent

    if not result.get("phone") and known_phone and len(known_phone) == 10:
        result["phone"] = f"+91 {known_phone[:5]} {known_phone[5:]}"

    if preferred_language and preferred_language in NATIVE_LANG_LABELS:
        result["language"] = NATIVE_LANG_LABELS[preferred_language]

    raw_tags = data.get("tags")
    if isinstance(raw_tags, list):
        clean_tags = [str(t).strip() for t in raw_tags if str(t).strip()][:3]
        if clean_tags:
            result["tags"] = clean_tags

    return result