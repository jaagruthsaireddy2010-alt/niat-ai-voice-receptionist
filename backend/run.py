"""
Safe backend launcher — sets PYTHONIOENCODING=utf-8 BEFORE importing uvicorn
so that rupee ₹ and all Unicode chars never crash the Windows console.

Run this instead of uvicorn directly:
  python run.py
"""
import os
import sys

# Lock in UTF-8 FIRST — before any other import
os.environ["PYTHONIOENCODING"] = "utf-8"
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "voice_assistant.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
