import asyncio
import httpx
import json

async def test_streaming():
    url = "http://localhost:8000/api/chat"
    payload = {
        "message": "What is LightRAG?",
        "stream": True
    }
    
    print(f"Connecting to {url}...")
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            async with client.stream("POST", url, json=payload) as response:
                print(f"Status: {response.status_code}")
                if response.status_code != 200:
                    print(await response.read())
                    return

                print("Stream started...")
                chunk_count = 0
                async for chunk in response.aiter_text():
                    if chunk:
                        print(f"Chunk {chunk_count}: {chunk[:50]}...")
                        chunk_count += 1
                
                print(f"Stream finished. Received {chunk_count} chunks.")
                
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Internal Error (is the server running?): {repr(e)}")

if __name__ == "__main__":
    asyncio.run(test_streaming())
