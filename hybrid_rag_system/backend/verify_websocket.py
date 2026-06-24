import asyncio
import websockets
import json
import uuid

async def test_websocket():
    client_id = f"test_client_{uuid.uuid4().hex[:8]}"
    uri = f"ws://localhost:15002/ws/{client_id}"
    
    print(f"Connecting to {uri}...")
    try:
        async with websockets.connect(uri) as websocket:
            print("Connected!")
            
            # Wait for connection confirmation
            greeting = await websocket.recv()
            data = json.loads(greeting)
            print(f"Received: {data}")
            
            if data["type"] == "connection_established":
                print("✅ Connection established successfully")
            else:
                print("❌ Unexpected message type")
                return

            print("Waiting for messages (ctrl+c to stop)...")
            try:
                while True:
                    msg = await websocket.recv()
                    print(f"Update received: {json.loads(msg)}")
            except asyncio.CancelledError:
                pass

    except Exception as e:
        print(f"❌ Connection failed: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(test_websocket())
    except KeyboardInterrupt:
        print("\nTest stopped")
