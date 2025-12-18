#!/usr/bin/env python3
"""
Test Flask with simple short prompts to isolate the parallelism issue.
"""

import asyncio
import aiohttp
import time

FLASK_URL = "http://localhost:5000/api/chat"
MODEL = "gemma3:12b"  # Mid-size model
NUM_REQUESTS = 8

async def send_request(session, req_id: int):
    """Send request to Flask."""
    start = time.time()
    
    payload = {
        "messages": [{"role": "user", "content": f"What is {req_id} + {req_id}? Answer in one word."}],
        "model": MODEL,
        "temperature": 0.3
    }
    
    try:
        async with session.post(FLASK_URL, json=payload, 
                                timeout=aiohttp.ClientTimeout(total=60)) as resp:
            result = await resp.json()
            elapsed = time.time() - start
            content = result.get("content", "")[:30]
            print(f"✅ Req {req_id}: {elapsed:.2f}s | {content}")
            return {"id": req_id, "time": elapsed, "success": True}
    except Exception as e:
        elapsed = time.time() - start
        print(f"❌ Req {req_id}: {elapsed:.2f}s | Error: {e}")
        return {"id": req_id, "time": elapsed, "success": False}

async def main():
    print("=" * 60)
    print("Testing Flask API with SHORT prompts")
    print(f"Model: {MODEL}")
    print(f"Concurrent requests: {NUM_REQUESTS}")
    print("=" * 60)
    
    start = time.time()
    
    connector = aiohttp.TCPConnector(limit=50)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [send_request(session, i+1) for i in range(NUM_REQUESTS)]
        print(f"\n🚀 Sending {NUM_REQUESTS} requests...\n")
        results = await asyncio.gather(*tasks)
    
    total = time.time() - start
    successful = [r for r in results if r["success"]]
    
    print("\n" + "=" * 60)
    
    if successful:
        times = sorted([r["time"] for r in successful])
        avg = sum(times) / len(times)
        
        print(f"Total time:      {total:.2f}s")
        print(f"Avg response:    {avg:.2f}s")
        print(f"First finished:  {times[0]:.2f}s")
        print(f"Last finished:   {times[-1]:.2f}s")
        print(f"Time spread:     {times[-1] - times[0]:.2f}s")
        
        # If parallel, all should finish around the same time
        # If sequential, they finish one after another
        if times[-1] - times[0] < avg * 0.5:
            print(f"\n✅ PARALLEL! Responses came in together")
        else:
            print(f"\n❌ SEQUENTIAL! Responses came one after another")

if __name__ == "__main__":
    asyncio.run(main())

