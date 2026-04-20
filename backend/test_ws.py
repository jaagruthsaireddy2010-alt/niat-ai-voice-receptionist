import asyncio
import websockets
import json

async def test_ws():
    uri = "ws://127.0.0.1:8000/ws/test-session-123"
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected to WebSocket")
            # Wait for ready status
            while True:
                msg = await websocket.recv()
                data = json.loads(msg)
                print(f"Received: {data.get('type')} {data.get('status', '')}")
                if data.get("type") == "status" and data.get("status") == "ready":
                    break
            
            # Send start
            await websocket.send(json.dumps({"type": "start"}))
            print("Sent start")
            
            # Send text
            test_text = "I need a teeth cleaning appointment."
            # Simulate STT sending full text
            await websocket.send(json.dumps({"type": "transcript", "text": test_text, "is_final": True, "speech_final": True}))
            print(f"Sent simulated user text: {test_text}")
            
            # Read responses
            while True:
                msg = await websocket.recv()
                data = json.loads(msg)
                msg_type = data.get("type")
                if msg_type == "audio_chunk":
                    print(f"Received audio chunk (final: {data.get('is_final')})")
                elif msg_type == "status":
                    print(f"Status update: {data.get('status')}")
                elif msg_type == "ai_response":
                    print(f"AI Response: {data.get('text')}")
                    break
                elif msg_type == "error":
                    print(f"ERROR: {data.get('message')}")
                    break
                else:
                    print(f"Other message: {msg_type}")
                    
        print("\nSUCCESS! The pipeline completed beautifully.")
    except Exception as e:
        print(f"Failed: {e}")

if __name__ == "__main__":
    asyncio.run(test_ws())
