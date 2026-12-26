# AI Voice Receptionist — Priya

A real-time, full-duplex multilingual AI Voice Receptionist engineered from scratch over WebSockets. Built for Indian SMBs (gyms, clinics, salons, and local businesses) to eliminate missed calls, book appointments naturally across **7 Indian languages**, and log structured leads automatically at **~$0.017/min (~₹1.60/min)**—over **80% cheaper** than major Voice AI platforms.

**Live Demo:** [niat-ai-voice-receptionist.vercel.app](https://niat-ai-voice-receptionist.vercel.app)

---

## Core Capabilities

- **7 Indian Languages + Mid-Call Switching:** Speaks and renders native scripts live across **English, Hindi, Telugu, Tamil, Kannada, Marathi, and Bengali** without restarting the call.
- **Real-Time Barge-In:** Interrupt Priya mid-sentence anytime; she stops immediately and adapts naturally.
- **Sub-Millisecond Local RAG (~0.05 ms, $0 cost):** Retrieves verified pricing, schedules, and policies locally so responses never hallucinate.
- **Indian Spoken Phone-Number Parsing:** Understands natural spoken digit patterns (*"double nine eight..."*) and verifies 10-digit numbers aloud before saving.
- **Audio-Synced 1-Second Auto-Hangup:** Uses `audio_id` playback tracking so final goodbyes finish playing completely before ending the call.
- **RAM-Cached Audio Fillers:** Masks processing latency with non-repeating 1-second audio fillers without cluttering the chat transcript.
- **Automated Post-Call CRM (`INFO`) & IST Call Database:** Extracts caller details, intent, tags, and lead priority (**Hot / Urgent / Normal**) into SQLite with IST timestamps and WhatsApp-ready handoff payloads.

---

## Architecture

```text
React + Web Audio API (Mic / Real-Time Barge-In)
        │  Full-Duplex WebSockets
        ▼
FastAPI Async Orchestrator (Python)
        ├──► Deepgram Nova-3 (7-Language Streaming STT + Phone Mode)
        ├──► Local FAQ Search RAG (~0.05 ms retrieval, $0 cost)
        ├──► Groq GPT-OSS 20B (Streaming Live Replies)
        ├──► Smallest.ai Lightning v3.1 Pro (Cached Indian Voice TTS)
        └──► Post-Call CRM: Groq GPT-OSS 120B ──► SQLite Call DB (IST)
```

---

## Unit Economics vs. Major Voice AI Platforms

| Metric | Vapi / Retell / Bland | **Priya (Custom Pipeline)** |
| :--- | :--- | :--- |
| **API Cost / Min** | ~$0.10 – $0.14 / min (₹10 – ₹13) | **~$0.017 / min (~₹1.60)** |
| **Middleman Platform Tax** | ~$0.05+ / min | **$0 (Self-orchestrated)** |
| **Knowledge Base (RAG)** | External / per-minute add-on | **~0.05 ms local RAG ($0)** |
| **Indian Language UX** | Requires custom tuning | **7 languages + live switching** |
| **Business Output** | Developer toolkit only | **Built-in `INFO` CRM + Call Database** |

---

## Tech Stack

- **Frontend:** React, TypeScript, Tailwind CSS, Web Audio API (deployed on Vercel)
- **Backend:** Python, FastAPI, WebSockets, SQLite, Twilio-ready `/voice` & `/tw-media` endpoints (deployed on Render)
- **AI Pipeline:** Deepgram Nova-3 (STT), Groq GPT-OSS 20B & 120B (Live + CRM LLMs), Smallest.ai Lightning v3.1 Pro (TTS)

---

## Quick Local Setup

```bash
# 1. Backend
pip install -r requirements.txt
python run.py

# 2. Frontend
cd frontend
npm install
npm run dev
```

Configure `DEEPGRAM_API_KEY`, `GROQ_API_KEY`, and `SMALLEST_API_KEY` in your `.env` file before running locally.
