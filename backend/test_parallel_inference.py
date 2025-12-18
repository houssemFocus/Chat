#!/usr/bin/env python3
"""
Test script to verify parallel streaming inference is working.
Sends 10 concurrent streaming requests to Flask backend and measures timing.
"""

import asyncio
import aiohttp
import time
import json

# Test configuration
FLASK_URL = "http://127.0.0.1:5000/api/chat/stream"
MODEL = "gemma3:1b"  # Fast model for testing
NUM_CONCURRENT_REQUESTS = 10

async def stream_request(session, request_id: int):
    """Send a streaming request and track timing."""
    start_time = time.time()
    first_token_time = None
    token_count = 0

    payload = {
        "messages": [{"role": "user", "content": f"Count from 1 to 3. Request {request_id}"}],
        "model": MODEL,
        "temperature": 0.3
    }

    try:
        async with session.post(FLASK_URL, json=payload) as response:
            if response.status != 200:
                print(f"[{request_id:2d}] ❌ ERROR: Status {response.status}")
                return None

            async for line in response.content:
                line = line.decode('utf-8').strip()
                if line.startswith('data: '):
                    data = line[6:]
                    if data == '[DONE]':
                        break
                    try:
                        parsed = json.loads(data)
                        if parsed.get('content'):
                            token_count += 1
                            if first_token_time is None:
                                first_token_time = time.time()
                                ttft = first_token_time - start_time
                                print(f"[{request_id:2d}] 🟢 First token at {ttft:.2f}s")
                    except json.JSONDecodeError:
                        pass

    except Exception as e:
        print(f"[{request_id:2d}] ❌ ERROR: {e}")
        return None

    end_time = time.time()
    total_time = end_time - start_time
    print(f"[{request_id:2d}] ✅ DONE: {token_count} tokens in {total_time:.2f}s")

    return {
        'request_id': request_id,
        'start': start_time,
        'first_token': first_token_time,
        'end': end_time,
        'tokens': token_count
    }

async def main():
    print("=" * 60)
    print(f"Testing {NUM_CONCURRENT_REQUESTS} CONCURRENT Streaming Requests")
    print(f"Backend: {FLASK_URL}")
    print(f"Model: {MODEL}")
    print("=" * 60)
    print()
    print("🚀 Launching all requests simultaneously...")
    print()

    # Create a shared session - no connection limit
    connector = aiohttp.TCPConnector(limit=0)
    timeout = aiohttp.ClientTimeout(total=120)

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        start_all = time.time()

        # Launch ALL requests at the exact same time
        tasks = [stream_request(session, i) for i in range(1, NUM_CONCURRENT_REQUESTS + 1)]
        results = await asyncio.gather(*tasks)

        end_all = time.time()

    print()
    print("=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)

    valid_results = [r for r in results if r]

    if not valid_results:
        print("❌ No successful requests!")
        return

    # Analyze timing
    first_tokens = [r['first_token'] - r['start'] for r in valid_results if r['first_token']]
    total_times = [r['end'] - r['start'] for r in valid_results]
    first_token_abs = [r['first_token'] for r in valid_results if r['first_token']]

    print(f"Total requests: {len(valid_results)}/{NUM_CONCURRENT_REQUESTS}")
    print(f"Total wall time: {end_all - start_all:.2f}s")
    print()

    if first_tokens:
        print("Time to First Token (TTFT):")
        print(f"  Min: {min(first_tokens):.2f}s")
        print(f"  Max: {max(first_tokens):.2f}s")
        print(f"  Avg: {sum(first_tokens)/len(first_tokens):.2f}s")

    print()
    print("Total Request Time:")
    print(f"  Min: {min(total_times):.2f}s")
    print(f"  Max: {max(total_times):.2f}s")
    print(f"  Avg: {sum(total_times)/len(total_times):.2f}s")

    # Determine if parallel or sequential
    print()
    print("=" * 60)
    print("DIAGNOSIS")
    print("=" * 60)

    if first_token_abs:
        spread = max(first_token_abs) - min(first_token_abs)
        avg_single = sum(total_times) / len(total_times)

        if spread > avg_single * 0.5:
            print(f"❌ SEQUENTIAL: First tokens spread over {spread:.1f}s")
            print("   Requests are being processed ONE AT A TIME!")
            print()
            print("   Possible causes:")
            print("   1. Flask not using async server (gevent/waitress)")
            print("   2. Ollama OLLAMA_NUM_PARALLEL not set")
            print("   3. Model not loaded for parallel inference")
        else:
            print(f"✅ PARALLEL: First tokens within {spread:.1f}s of each other")
            print("   Concurrent inference is WORKING!")

if __name__ == "__main__":
    asyncio.run(main())

