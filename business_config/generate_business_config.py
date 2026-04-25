#!/usr/bin/env python3
"""
Business Config Generator for AI Voice Receptionist
====================================================

Reads a free-form text file with business details and uses an LLM
(Groq or OpenRouter) to generate:
  1. config.json       - structured business data
  2. config_loader.py  - updated system prompt for the AI receptionist
  3. VoiceAssistant.tsx - updated greeting and business name (optional)

Usage:
    python generate_business_config.py --prompt prompt.txt
    python generate_business_config.py --prompt prompt.txt --provider openrouter
    python generate_business_config.py --prompt prompt.txt --model llama-3.1-8b-instant
"""

import os
import sys
import json
import re
import argparse
import difflib
from pathlib import Path

# Force UTF-8 for Windows console
os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv
load_dotenv()


# ── Paths ──────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent.resolve()
CONFIG_JSON_PATH = SCRIPT_DIR / "config.json"
CONFIG_LOADER_PATH = SCRIPT_DIR / "config_loader.py"
FRONTEND_DIR = SCRIPT_DIR.parent.parent / "frontend" / "src" / "components"
VOICE_ASSISTANT_PATH = FRONTEND_DIR / "VoiceAssistant.tsx"

# ── Valid f-string variables in config_loader.py ───────
AVAILABLE_VARIABLES = {
    "ai_name", "business_name", "business_type", "ai_personality",
    "location", "phone", "email", "working_hours", "emergency",
    "closing_message", "services_text", "pricing_text", "faq_text",
    "lead_text", "special_text",
}

# ── Required keys in config.json ──────────────────────
REQUIRED_CONFIG_KEYS = [
    "business_name", "business_type", "services", "ai_name",
    "ai_personality", "lead_fields", "closing_message", "greeting",
]

# ── Meta-prompt sent to the LLM ──────────────────────
META_PROMPT = """You are an expert business configuration generator for an AI Voice Receptionist system.

Given raw, unstructured business details (in any format — bullet points, paragraphs, tables, or any mix), generate a perfectly structured JSON output.

Return a JSON object with exactly TWO keys:

1. "config_json" — A JSON object with these fields:

   REQUIRED:
   - "business_name" (string) — the official business name
   - "business_type" (string) — e.g. "Dental Clinic", "Fitness Center", "Restaurant"
   - "services" (array of strings) — all services offered
   - "ai_name" (string) — a warm, professional female name (Priya, Maya, Ananya, Sophia, etc.) if not specified
   - "ai_personality" (string) — e.g. "warm, caring, professional"
   - "lead_fields" (array of strings) — details to collect, e.g. ["name", "phone", "service_needed", "preferred_appointment_time"]
   - "closing_message" (string) — MUST say "We will contact you as soon as possible on your given number. Thank you for choosing [BUSINESS NAME]!"
   - "greeting" (string) — MUST include business name and AI name, like "Thank you for calling [Business]! This is [AI Name]. How can I help you today?"

   OPTIONAL (include if details are provided or can be reasonably inferred):
   - "owner_name" (string)
   - "location" (string)
   - "phone" (string)
   - "email" (string)
   - "website" (string)
   - "working_hours" (string)
   - "emergency" (string)
   - "language" (string, default "en-US")
   - "pricing" (array of strings, format: "Service Name → Price")
   - "faqs" (array of objects with "question" and "answer" keys — GENERATE 5-10 relevant FAQs for this business type even if not explicitly provided)
   - "special_instructions" (array of strings — GENERATE relevant instructions based on the business type)

2. "system_prompt_template" — A multi-line string that serves as the AI receptionist's complete personality and instructions.

   This string will be used INSIDE a Python f-string:  prompt = f\"\"\"<your template here>\"\"\"

   It MUST use ONLY these template variables (in curly braces):
   {ai_name}, {business_name}, {business_type}, {ai_personality},
   {location}, {phone}, {email}, {working_hours}, {emergency},
   {closing_message}, {services_text}, {pricing_text}, {faq_text},
   {lead_text}, {special_text}

   The template MUST include ALL of these sections in this order:

   a) IDENTITY: name is {ai_name}, works for {business_name}, personality is {ai_personality}, never admit being AI
   b) BUSINESS INFO: all contact details using the variables above
   c) SERVICES using {services_text}
   d) PRICING using {pricing_text}
   e) FAQs using {faq_text}
   f) TWO MAIN JOBS: answer questions + capture leads
   g) NAME COLLECTION: ask first name, accept immediately, do NOT ask them to spell it, say something warm and move on
   h) LEAD CAPTURE: collect details ONE by ONE using {lead_text}, DO NOT confirm each detail individually. Only confirm the phone number immediately after receiving it.
   i) PHONE VALIDATION: If the phone number is not exactly 10 digits (ignoring dashes/spaces/parentheses), ask them to repeat it clearly. Only accept it if it is 10 digits.
   j) AFTER LEADS: ask if they have any other questions about the services.
   k) FINAL CONFIRMATION & CLOSING: ONLY when they have no more questions, read back ALL collected details with phone digit by digit, allow corrections, only say closing after confirmation, closing MUST include phone number digit by digit
   k) CONVERSATION: keep responses 1-2 sentences, natural warm phrasing, guide forward, check {working_hours} when a time is requested and reject times outside of business hours politely.
   l) SPECIAL INSTRUCTIONS using {special_text}
   m) EXAMPLE CONVERSATION FLOW: tailored to this specific business type, from greeting through lead capture to closing
   n) IMPORTANT RULES: never make up info, if unsure say "let me have our team get back to you"

   CRITICAL RULES FOR THE TEMPLATE STRING:
   - Use ONLY the exact variable names listed above in curly braces
   - Do NOT invent new variable names — any unknown {variable} will crash Python
   - Do NOT use double curly braces like {{ or }}
   - Do NOT include triple double-quotes anywhere in the template
   - Do NOT include backslashes in the template text

Return ONLY valid JSON. No markdown fences, no explanation, no text before or after the JSON object.

RAW BUSINESS DETAILS:
---
{raw_details}
---"""


# ═══════════════════════════════════════════════════════
# LLM Calls
# ═══════════════════════════════════════════════════════

def call_llm(prompt, provider="groq", model=None):
    """Call the LLM and return response text."""
    if provider == "groq":
        return _call_groq(prompt, model)
    else:
        return _call_openrouter(prompt, model)


def _call_groq(prompt, model=None):
    """Call Groq LLM with model fallback."""
    from groq import Groq

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not found in .env file")

    model = model or "llama-3.3-70b-versatile"
    client = Groq(api_key=api_key)

    print(f"[LLM] Calling Groq ({model})...")

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a JSON generator. You output ONLY valid JSON, nothing else."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=8192,
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content
    except Exception as e:
        # Fallback to smaller model if the large one fails
        if "70b" in (model or ""):
            print(f"[LLM] {model} failed ({e}), trying llama-3.1-8b-instant...")
            return _call_groq(prompt, model="llama-3.1-8b-instant")
        raise


def _call_openrouter(prompt, model=None):
    """Call OpenRouter LLM."""
    from openai import OpenAI

    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not found in .env file")

    model = model or "meta-llama/llama-3.1-70b-instruct:free"
    client = OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
    )

    print(f"[LLM] Calling OpenRouter ({model})...")

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a JSON generator. You output ONLY valid JSON, nothing else."},
            {"role": "user", "content": prompt},
        ],
        max_tokens=8192,
        temperature=0.2,
    )
    return response.choices[0].message.content


# ═══════════════════════════════════════════════════════
# Parsing and Validation
# ═══════════════════════════════════════════════════════

def strip_json_fences(text):
    """Remove markdown code fences if present."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]  # drop opening ```json
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]  # drop closing ```
        text = "\n".join(lines)
    return text.strip()


def validate_config(config):
    """Validate that config.json has required keys and correct types."""
    errors = []

    for key in REQUIRED_CONFIG_KEYS:
        if key not in config:
            errors.append(f"Missing required key: '{key}'")

    if "services" in config and not isinstance(config["services"], list):
        errors.append("'services' must be an array")
    if "lead_fields" in config and not isinstance(config["lead_fields"], list):
        errors.append("'lead_fields' must be an array")
    if "business_name" in config and not isinstance(config["business_name"], str):
        errors.append("'business_name' must be a string")
    if "faqs" in config:
        if not isinstance(config["faqs"], list):
            errors.append("'faqs' must be an array")
        else:
            for i, faq in enumerate(config["faqs"]):
                if not isinstance(faq, dict) or "question" not in faq or "answer" not in faq:
                    errors.append(f"FAQ #{i} must have 'question' and 'answer' keys")

    if errors:
        print("\n[Validation] Errors found:")
        for err in errors:
            print(f"  \u2717 {err}")
        return False

    print("[Validation] config.json passed \u2713")
    return True


def sanitize_template(template):
    """Replace unknown {variable} references with plain text to prevent Python crashes."""
    def _replace(match):
        var = match.group(1)
        if var in AVAILABLE_VARIABLES:
            return match.group(0)  # keep valid variable
        print(f"  [Fix] Removed unknown variable: {{{var}}}")
        return var  # strip braces, keep text

    fixed = re.sub(r"\{(\w+)\}", _replace, template)
    # Also escape any triple-double-quotes
    fixed = fixed.replace('"""', "'''")
    return fixed


# ═══════════════════════════════════════════════════════
# Diff and Confirmation
# ═══════════════════════════════════════════════════════

def show_diff(old_content, new_content, filename):
    """Display a unified diff between old and new content."""
    old_lines = old_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)
    diff_lines = list(difflib.unified_diff(
        old_lines, new_lines,
        fromfile=f"{filename} (current)",
        tofile=f"{filename} (new)",
    ))

    if not diff_lines:
        print(f"\n[{filename}] No changes needed.")
        return False

    print(f"\n{'=' * 60}")
    print(f"Changes to {filename}:")
    print(f"{'=' * 60}")
    shown = 0
    for line in diff_lines:
        if shown >= 80:
            remaining = len(diff_lines) - shown
            print(f"  ... ({remaining} more lines)")
            break
        # Colorize if terminal supports it
        if line.startswith("+") and not line.startswith("+++"):
            sys.stdout.write(f"\033[32m{line}\033[0m")
        elif line.startswith("-") and not line.startswith("---"):
            sys.stdout.write(f"\033[31m{line}\033[0m")
        else:
            sys.stdout.write(line)
        shown += 1

    return True


def confirm(message):
    """Ask user for y/N confirmation."""
    while True:
        try:
            resp = input(f"\n{message} (y/N): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if resp in ("y", "yes"):
            return True
        if resp in ("n", "no", ""):
            return False


# ═══════════════════════════════════════════════════════
# File Updaters
# ═══════════════════════════════════════════════════════

def update_config_loader(loader_path, new_prompt_template):
    """Read config_loader.py and replace only the system prompt f-string content."""
    content = loader_path.read_text(encoding="utf-8")

    marker = '    prompt = f"""'
    start = content.find(marker)
    if start == -1:
        raise ValueError(
            "Cannot find '    prompt = f\"\"\"' in config_loader.py.\n"
            "Please ensure config_loader.py has the standard format."
        )

    prompt_begin = start + len(marker)

    # Find the closing triple-double-quote after the opening one
    end = content.find('"""', prompt_begin)
    if end == -1:
        raise ValueError("Cannot find closing triple-quote in config_loader.py.")

    # Sanitize the new template
    safe = sanitize_template(new_prompt_template.rstrip())

    new_content = content[:prompt_begin] + safe + content[end:]
    return new_content


def update_frontend(tsx_path, config):
    """Update VoiceAssistant.tsx with new greeting and business name."""
    if not tsx_path.exists():
        print(f"[Frontend] VoiceAssistant.tsx not found at {tsx_path}")
        return None

    content = tsx_path.read_text(encoding="utf-8")
    original = content

    # 1. Update the startup greeting in startSession
    greeting = config.get("greeting", "")
    if greeting:
        # The greeting line is addMessage('assistant', "...") right after type: 'start'
        start_marker_idx = content.find("type: 'start'")
        if start_marker_idx != -1:
            pattern = re.compile(r"""addMessage\('assistant',\s*"([^"]*)"\)""")
            match = pattern.search(content, start_marker_idx)
            if match:
                old_greeting = match.group(1)
                if old_greeting != greeting:
                    replacement = f'addMessage(\'assistant\', "{greeting}")'
                    content = content[:match.start()] + replacement + content[match.end():]

    # 2. Update the header subtitle (BusinessName • AiName)
    business_name = config.get("business_name", "")
    ai_name = config.get("ai_name", "")
    if business_name and ai_name:
        # Match: <p ...>SomeText • SomeText</p> in the header
        header_pattern = re.compile(
            r"""(<p\s+className="text-xs text-gray-400">)([^<]*?)\s*\u2022\s*([^<]*?)(</p>)"""
        )
        match = header_pattern.search(content)
        if match:
            replacement = f"{match.group(1)}{business_name} \u2022 {ai_name}{match.group(4)}"
            content = content[:match.start()] + replacement + content[match.end():]

    if content != original:
        return content
    return None


# ═══════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Generate business config for AI Voice Receptionist",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python generate_business_config.py --prompt prompt.txt
  python generate_business_config.py --prompt details.txt --provider openrouter
  python generate_business_config.py --prompt info.txt --model llama-3.1-8b-instant
  python generate_business_config.py --prompt prompt.txt --yes
        """,
    )
    parser.add_argument("--prompt", required=True, help="Path to business details text file")
    parser.add_argument("--provider", choices=["groq", "openrouter"], default="groq",
                        help="LLM provider (default: groq)")
    parser.add_argument("--model", help="Override the LLM model name")
    parser.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompts")

    args = parser.parse_args()

    # ── 1. Read prompt file ──
    prompt_path = Path(args.prompt)
    if not prompt_path.is_absolute():
        prompt_path = Path.cwd() / prompt_path
    if not prompt_path.exists():
        print(f"[Error] Prompt file not found: {prompt_path}")
        sys.exit(1)

    raw_details = prompt_path.read_text(encoding="utf-8").strip()
    if not raw_details:
        print("[Error] Prompt file is empty.")
        sys.exit(1)

    print(f"[Input] Read {len(raw_details)} characters from {prompt_path.name}")

    # ── 2. Call LLM ──
    full_prompt = META_PROMPT.replace("{raw_details}", raw_details)

    result = None
    max_retries = 2
    response_text = ""

    for attempt in range(max_retries + 1):
        try:
            response_text = call_llm(full_prompt, provider=args.provider, model=args.model)
            response_text = strip_json_fences(response_text)
            result = json.loads(response_text)
            break
        except json.JSONDecodeError as e:
            print(f"[Retry {attempt + 1}/{max_retries + 1}] Invalid JSON from LLM: {e}")
            if attempt == max_retries:
                print("[Error] LLM failed to return valid JSON after retries.")
                print("Raw response (first 500 chars):")
                print(response_text[:500])
                sys.exit(1)
        except Exception as e:
            print(f"[Error] LLM call failed: {e}")
            sys.exit(1)

    # ── 3. Extract ──
    config_json = result.get("config_json")
    system_prompt_template = result.get("system_prompt_template")

    if not config_json:
        print("[Error] LLM response missing 'config_json' key.")
        print("Keys found:", list(result.keys()))
        sys.exit(1)
    if not system_prompt_template:
        print("[Error] LLM response missing 'system_prompt_template' key.")
        print("Keys found:", list(result.keys()))
        sys.exit(1)

    print(f"[LLM] Generated config for: {config_json.get('business_name', '?')}")
    print(f"[LLM] AI Name: {config_json.get('ai_name', '?')}")
    print(f"[LLM] Services: {len(config_json.get('services', []))}")
    print(f"[LLM] Prompt template: {len(system_prompt_template)} chars")

    # ── 4. Validate config ──
    is_valid = validate_config(config_json)
    if not is_valid and not args.yes:
        if not confirm("Config has validation errors. Continue anyway?"):
            print("Aborted.")
            sys.exit(1)

    # ── 5. Write config.json ──
    new_config_text = json.dumps(config_json, indent=2, ensure_ascii=False) + "\n"
    old_config_text = ""
    if CONFIG_JSON_PATH.exists():
        old_config_text = CONFIG_JSON_PATH.read_text(encoding="utf-8")

    has_changes = show_diff(old_config_text, new_config_text, "config.json")
    if has_changes:
        if args.yes or confirm("Write config.json?"):
            CONFIG_JSON_PATH.write_text(new_config_text, encoding="utf-8")
            print("[\u2713] config.json written")
        else:
            print("[Skipped] config.json")

    # ── 6. Update config_loader.py ──
    if CONFIG_LOADER_PATH.exists():
        try:
            new_loader_text = update_config_loader(CONFIG_LOADER_PATH, system_prompt_template)
            old_loader_text = CONFIG_LOADER_PATH.read_text(encoding="utf-8")

            has_changes = show_diff(old_loader_text, new_loader_text, "config_loader.py")
            if has_changes:
                if args.yes or confirm("Write config_loader.py?"):
                    CONFIG_LOADER_PATH.write_text(new_loader_text, encoding="utf-8")
                    print("[\u2713] config_loader.py updated")
                else:
                    print("[Skipped] config_loader.py")
        except ValueError as e:
            print(f"[Error] {e}")
            print("[Skipped] config_loader.py — please update manually.")
    else:
        print("[Warning] config_loader.py not found — cannot update system prompt.")
        print(f"  Expected at: {CONFIG_LOADER_PATH}")

    # ── 7. Update frontend (optional) ──
    new_tsx = update_frontend(VOICE_ASSISTANT_PATH, config_json)
    if new_tsx:
        old_tsx = VOICE_ASSISTANT_PATH.read_text(encoding="utf-8")
        has_changes = show_diff(old_tsx, new_tsx, "VoiceAssistant.tsx")
        if has_changes:
            if args.yes or confirm("Update VoiceAssistant.tsx?"):
                VOICE_ASSISTANT_PATH.write_text(new_tsx, encoding="utf-8")
                print("[\u2713] VoiceAssistant.tsx updated")
            else:
                print("[Skipped] VoiceAssistant.tsx")

    # ── 8. Summary ──
    print(f"\n{'=' * 60}")
    print("DONE! Summary:")
    print(f"{'=' * 60}")
    print(f"  Business: {config_json.get('business_name')}")
    print(f"  AI Name:  {config_json.get('ai_name')}")
    print(f"  Type:     {config_json.get('business_type')}")
    print(f"  Services: {len(config_json.get('services', []))}")
    print(f"  FAQs:     {len(config_json.get('faqs', []))}")
    print(f"  Provider: {args.provider}")
    print(f"\nNext steps:")
    print(f"  1. Restart the backend:   python run.py")
    print(f"  2. Open the frontend:     npm run dev  (in frontend/)")
    print(f"  3. Test the voice assistant with the new business config!")


if __name__ == "__main__":
    main()
