import os
import httpx
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("ELEVENLABS_API_KEY")
voice_id = os.getenv("ELEVENLABS_VOICE_ID")

print(f"API Key starts with: {api_key[:15]}...")
print(f"Voice ID: {voice_id}")

response = httpx.post(
    f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
    headers={
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": api_key,
    },
    json={
        "text": "Hello! I am your AI receptionist.",
        "model_id": "eleven_turbo_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    },
    timeout=30.0
)

print(f"Status: {response.status_code}")

if response.status_code == 200:
    with open("test_audio.mp3", "wb") as f:
        f.write(response.content)
    print(f"SUCCESS! Audio saved as test_audio.mp3")
    print(f"File size: {len(response.content)} bytes")
else:
    print(f"Error: {response.text}")