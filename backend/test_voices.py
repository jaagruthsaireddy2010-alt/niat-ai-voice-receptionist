import os
import httpx
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("ELEVENLABS_API_KEY")

response = httpx.get(
    "https://api.elevenlabs.io/v1/voices",
    headers={"xi-api-key": api_key},
    timeout=30.0
)

print(f"Status: {response.status_code}")
data = response.json()

print("\nAvailable voices:")
for voice in data.get("voices", []):
    print(f"  Name: {voice['name']}")
    print(f"  ID:   {voice['voice_id']}")
    print(f"  Category: {voice.get('category', 'unknown')}")
    print()