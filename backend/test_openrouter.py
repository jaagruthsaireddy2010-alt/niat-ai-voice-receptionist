import os
import httpx
from dotenv import load_dotenv

load_dotenv()

key = os.getenv('OPENROUTER_API_KEY')
model = os.getenv('OPENROUTER_MODEL')

print(f'Key starts with: {key[:15]}...')
print(f'Model: {model}')

response = httpx.post(
    'https://openrouter.ai/api/v1/chat/completions',
    headers={
        'Authorization': f'Bearer {key}',
        'Content-Type': 'application/json',
        'HTTP-Referer': 'http://localhost:5173',
        'X-Title': 'AI Voice Receptionist',
    },
    json={
        'model': model,
        'messages': [{'role': 'user', 'content': 'Say hello in one sentence'}],
        'max_tokens': 50,
    },
    timeout=30.0
)

print(f'Status: {response.status_code}')
data = response.json()

if response.status_code == 200:
    print(f'Response: {data["choices"][0]["message"]["content"]}')
    print('SUCCESS!')
else:
    print(f'Error: {data}')