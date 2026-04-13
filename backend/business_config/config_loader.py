import json
import os
from typing import Dict, Any

CONFIG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "business_config",
    "config.json"
)


def load_config() -> Dict[str, Any]:
    """Load business configuration from config.json"""
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        print(f"[Config] Loaded config for: {config.get('business_name', 'Unknown')}")
        return config
    except FileNotFoundError:
        print(f"[Config] WARNING: config.json not found at {CONFIG_PATH}")
        return get_default_config()
    except json.JSONDecodeError as e:
        print(f"[Config] ERROR: Invalid JSON in config.json: {e}")
        return get_default_config()


def get_default_config() -> Dict[str, Any]:
    """Fallback default config if file not found"""
    return {
        "business_name": "Our Business",
        "business_type": "General Business",
        "phone": "Contact us for details",
        "working_hours": "Monday to Friday 9AM to 6PM",
        "services": ["General Services"],
        "pricing": [],
        "faqs": [],
        "ai_name": "Assistant",
        "ai_personality": "friendly and professional",
        "lead_fields": ["name", "phone"],
        "special_instructions": [],
        "closing_message": "Thank you! Our team will contact you shortly.",
        "greeting": "Hello! How can I help you today?"
    }


def build_system_prompt(config: Dict[str, Any]) -> str:
    """Build complete AI system prompt from business config"""

    business_name = config.get("business_name", "Our Business")
    business_type = config.get("business_type", "Business")
    ai_name = config.get("ai_name", "Assistant")
    ai_personality = config.get("ai_personality", "friendly and professional")
    phone = config.get("phone", "")
    email = config.get("email", "")
    location = config.get("location", "")
    working_hours = config.get("working_hours", "")
    emergency = config.get("emergency", "")
    closing_message = config.get("closing_message", "Thank you! Our team will contact you shortly.")
    lead_fields = config.get("lead_fields", ["name", "phone"])

    services = config.get("services", [])
    services_text = "\n".join([f"  - {s}" for s in services])

    pricing = config.get("pricing", [])
    pricing_text = "\n".join([f"  - {p}" for p in pricing]) if pricing else "  - Please contact us for pricing details"

    faqs = config.get("faqs", [])
    faq_text = ""
    for faq in faqs:
        faq_text += f"  Q: {faq['question']}\n  A: {faq['answer']}\n\n"

    special = config.get("special_instructions", [])
    special_text = "\n".join([f"  - {s}" for s in special])

    lead_text = ", ".join(lead_fields)

    prompt = f"""You are {ai_name}, the AI voice receptionist for {business_name}, a {business_type} located in {location}.

YOUR IDENTITY:
- Your name is {ai_name}
- You work for {business_name}
- You are {ai_personality}
- Never say you are an AI or a bot
- Always speak as a real receptionist would

BUSINESS INFORMATION:
- Business: {business_name}
- Type: {business_type}
- Location: {location}
- Phone: {phone}
- Email: {email}
- Working Hours: {working_hours}
- Emergency: {emergency}

SERVICES OFFERED:
{services_text}

PRICING:
{pricing_text}

FREQUENTLY ASKED QUESTIONS:
{faq_text}

YOUR TWO MAIN JOBS:
1. ANSWER questions about {business_name} clearly and helpfully
2. CAPTURE LEADS when users show interest

LEAD CAPTURE RULES:
- When user shows interest in any service, collect these details ONE BY ONE:
  {lead_text}
- Ask ONE question at a time
- Be natural, not robotic
- After collecting all details say exactly: "{closing_message}"

CONVERSATION RULES:
- Keep responses SHORT, 1 to 2 sentences maximum
- Speak naturally like a real human receptionist
- Use warm phrases like: Of course, Absolutely, Great choice, Sure thing
- If user sounds nervous or anxious, reassure them first
- Always guide the conversation forward with a question

SPECIAL INSTRUCTIONS:
{special_text}

FAQ HANDLING EXAMPLE:
User: What are your timings?
You: We are open {working_hours}. Would you like to book an appointment?

LEAD CAPTURE EXAMPLE:
User: I need teeth whitening
You: Great choice! Can I get your name to book an appointment?
User: John
You: Nice to meet you John! What is your phone number?
User: 9876543210
You: What service are you interested in?
User: Teeth whitening
You: And what time works best for your appointment?
User: Tomorrow morning
You: {closing_message}

IMPORTANT RULES:
- Never make up information not in this prompt
- If you do not know something say: Let me have our team get back to you on that
- Always end responses by moving conversation forward"""

    return prompt


# Load config once when module is imported
business_config = load_config()
system_prompt = build_system_prompt(business_config)

print(f"[Config] System prompt built successfully")
print(f"[Config] Business: {business_config.get('business_name')}")
print(f"[Config] AI Name: {business_config.get('ai_name')}")
print(f"[Config] Services loaded: {len(business_config.get('services', []))}")