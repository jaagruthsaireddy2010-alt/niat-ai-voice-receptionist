"""
Debug script: traces the full LLM → sentence splitting → TTS pipeline
Run from backend/ directory: venv\Scripts\python.exe debug_pipeline.py
"""
import asyncio
import sys
import os

sys.path.insert(0, '.')
os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from dotenv import load_dotenv
load_dotenv()


async def test_llm_sentence_split():
    from voice_assistant.app.services.llm import llm_service

    ENDERS = {'.', '!', '?'}
    sentence_buf = ''
    full_response = ''
    sentence_index = 0

    print("[LLM] Streaming response to: Hey.")
    async for token in llm_service.get_response_stream([], "Hey."):
        full_response += token
        sentence_buf += token
        sys.stdout.write(token)
        sys.stdout.flush()

        if sentence_buf.rstrip() and sentence_buf.rstrip()[-1] in ENDERS and len(sentence_buf.strip()) > 8:
            snippet = sentence_buf.strip()[:60]
            print(f"\n[SENTENCE {sentence_index}] Would flush: '{snippet}'")
            sentence_index += 1
            sentence_buf = ''

        if sentence_index >= 4:
            break

    if sentence_buf.strip():
        snippet = sentence_buf.strip()[:60]
        print(f"\n[REMAINING] Would flush: '{snippet}'")
    else:
        print(f"\n[REMAINING] Nothing left in buffer")

    print(f"\n[DONE] Full response: '{full_response.strip()}'")
    print(f"[DONE] Sentences that would be sent to TTS: {sentence_index}")
    if sentence_index == 0 and not sentence_buf.strip():
        print("[WARNING] LLM produced empty response!")


async def test_tts_directly():
    from voice_assistant.app.services.tts import tts_service

    print("\n[TTS] Testing synthesis...")
    text = "Hello! How can I help you today?"
    chunks = []
    async for chunk in tts_service.synthesize_speech_stream(text):
        chunks.append(chunk)
    total = sum(len(c) for c in chunks)
    print(f"[TTS] Received {len(chunks)} chunks, {total} bytes total for: '{text}'")


async def test_full_pipeline():
    from voice_assistant.app.services.llm import llm_service
    from voice_assistant.app.services.tts import tts_service

    ENDERS = {'.', '!', '?'}
    sentence_buf = ''
    full_response = ''
    sentence_index = 0

    print("\n[FULL PIPELINE TEST] Input: 'I need a teeth cleaning'")
    async for token in llm_service.get_response_stream([], "I need a teeth cleaning"):
        full_response += token
        sentence_buf += token

        if sentence_buf.rstrip() and sentence_buf.rstrip()[-1] in ENDERS and len(sentence_buf.strip()) > 8:
            text = sentence_buf.strip()
            print(f"\n  [SENTENCE {sentence_index}] '{text}'")
            print(f"  [TTS] Synthesizing...")
            try:
                chunks = []
                async for chunk in tts_service.synthesize_speech_stream(text):
                    chunks.append(chunk)
                total = sum(len(c) for c in chunks)
                print(f"  [TTS] OK — {len(chunks)} chunks, {total} bytes")
            except Exception as e:
                print(f"  [TTS] ERROR: {e}")
            sentence_index += 1
            sentence_buf = ''

        if sentence_index >= 4:
            break

    if sentence_buf.strip():
        text = sentence_buf.strip()
        print(f"\n  [REMAINING] '{text}'")
        print(f"  [TTS] Synthesizing remaining...")
        try:
            chunks = []
            async for chunk in tts_service.synthesize_speech_stream(text):
                chunks.append(chunk)
            total = sum(len(c) for c in chunks)
            print(f"  [TTS] OK — {len(chunks)} chunks, {total} bytes")
        except Exception as e:
            print(f"  [TTS] ERROR: {e}")

    print(f"\n[FULL PIPELINE] Completed. Total sentences: {sentence_index}")


async def main():
    print("=" * 60)
    print("STEP 1: LLM sentence detection")
    print("=" * 60)
    await test_llm_sentence_split()

    print("\n" + "=" * 60)
    print("STEP 2: TTS direct test")
    print("=" * 60)
    await test_tts_directly()

    print("\n" + "=" * 60)
    print("STEP 3: Full LLM → TTS pipeline")
    print("=" * 60)
    await test_full_pipeline()


if __name__ == "__main__":
    asyncio.run(main())
