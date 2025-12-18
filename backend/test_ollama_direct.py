#!/usr/bin/env python3
"""
Test Ollama directly (bypassing Flask) with STREAMING to check parallel inference.
"""

import asyncio
import aiohttp
import time
import json

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "gemma3:1b"
NUM_REQUESTS = 5

async def stream_request(session, req_id: int):
    """Send streaming request directly to Ollama."""
    start = time.time()
    first_token = None
    tokens = 0

    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": f"Count 1 to 3. ID:{req_id}"}],
        "stream": True
    }

    try:
        async with session.post(OLLAMA_URL, json=payload) as resp:
            async for line in resp.content:
                if line:
                    try:
                        data = json.loads(line.decode('utf-8'))
                        content = data.get('message', {}).get('content', '')
                        if content:
                            tokens += 1
                            if first_token is None:
                                first_token = time.time()
                                print(f"[{req_id}] 🟢 First token at {first_token - start:.3f}s")
                        if data.get('done'):
                            break
                    except:
                        pass
    except Exception as e:
        print(f"[{req_id}] ❌ ERROR: {e}")
        return None

    end = time.time()
    print(f"[{req_id}] ✅ Done: {tokens} tokens in {end - start:.2f}s")
    return {'id': req_id, 'start': start, 'first': first_token, 'end': end, 'tokens': tokens}

async def main():
    print("=" * 60)
    print("Testing Ollama DIRECTLY with STREAMING")
    print(f"URL: {OLLAMA_URL}")
    print(f"Model: {MODEL}")
    print(f"Concurrent: {NUM_REQUESTS}")
    print("=" * 60)
    print()

    connector = aiohttp.TCPConnector(limit=0)
    timeout = aiohttp.ClientTimeout(total=120)

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        overall_start = time.time()
        tasks = [stream_request(session, i) for i in range(1, NUM_REQUESTS + 1)]
        results = await asyncio.gather(*tasks)
        total = time.time() - overall_start

    print()
    print("=" * 60)
    print("ANALYSIS")
    print("=" * 60)

    valid = [r for r in results if r and r['first']]
    if valid:
        first_times = [r['first'] for r in valid]
        spread = max(first_times) - min(first_times)

        print(f"Total wall time: {total:.2f}s")
        print(f"First token spread: {spread:.3f}s")
        print()

        if spread < 0.3:
            print("✅ OLLAMA PARALLEL IS WORKING!")
            print("   All first tokens arrived nearly simultaneously")
        else:
            print("❌ OLLAMA IS SEQUENTIAL!")
            print(f"   First tokens spread over {spread:.1f}s")
            print()
            print("   FIX: Set OLLAMA_NUM_PARALLEL environment variable:")
            print("   export OLLAMA_NUM_PARALLEL=10")
            print("   Then restart ollama: sudo systemctl restart ollama")

if __name__ == "__main__":
    asyncio.run(main())

