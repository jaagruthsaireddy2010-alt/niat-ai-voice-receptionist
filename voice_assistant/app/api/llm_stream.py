import asyncio
import json
import time
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from voice_assistant.app.services.llm import llm_service
from voice_assistant.app.constants import FILLER_SETS, FILLER_FIRST_TRIGGER
router = APIRouter()


@router.get("/llm/stream")
async def stream_llm_response(
    user_message: str,
    history: str = "[]",
):
    try:
        conversation_history = json.loads(history)
        if not isinstance(conversation_history, list):
            conversation_history = []
    except (json.JSONDecodeError, ValueError):
        conversation_history = []

    async def generate():
        filler_sent = False
        first_token_received = False
        start_time = time.time()

        try:
            async for token in llm_service.get_response_stream(
                conversation_history, user_message
            ):
                if not token:
                    continue

                if not first_token_received:
                    elapsed = time.time() - start_time
                    if elapsed > FILLER_FIRST_TRIGGER and not filler_sent:
                        filler = FILLER_SETS[0][0]  # Just use the first filler locally
                        print(f"[SSE] Filler injected after {elapsed:.2f}s: '{filler}'")
                        yield f"event:filler\ndata:{filler}\n\n"
                        filler_sent = True
                    first_token_received = True

                safe_token = token.replace("\n", " ")
                yield f"data:{safe_token}\n\n"
                await asyncio.sleep(0)

        except asyncio.CancelledError:
            print("[SSE] Client disconnected")
            return
        except Exception as e:
            print(f"[SSE] Error: {e}")
            yield f"event:error\ndata:{str(e)}\n\n"
            return

        yield "data:[DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )