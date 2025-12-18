#!/usr/bin/env python3
"""
Stress test: 20 concurrent inference requests through Flask backend.
Simulates 20 users sending chat requests simultaneously.
"""

import asyncio
import aiohttp
import time
import json

BACKEND_URL = "http://localhost:5000/api/chat"
MODEL = "gpt-oss:20b"  # Testing with larger model
NUM_CONCURRENT_USERS = 20

# Different prompts to simulate real users
PROMPTS = [
    "What is 2+2? One word.",
    "Name a primary color. One word.",
    "Capital of France? One word.",
    "Largest planet? One word.",
    "What is H2O? One word.",
    "Opposite of hot? One word.",
    "How many days in a week? One word.",
    "What comes after 9? One word.",
    "Color of the sky? One word.",
    "Fastest land animal? One word.",
    "Smallest prime number? One word.",
    "What is the sun? One word.",
    "Month after January? One word.",
    "Opposite of up? One word.",
    "Number of continents? One word.",
    "Color of grass? One word.",
    "Biggest ocean? One word.",
    "What is pizza? One word.",
    "Opposite of big? One word.",
    "First letter of alphabet? One word.",
]

async def simulate_user(session, user_id: int):
    """Simulate a user sending a chat request."""
    start_time = time.time()
    prompt = PROMPTS[user_id % len(PROMPTS)]
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": MODEL,
        "temperature": 0.3
    }
    
    try:
        async with session.post(BACKEND_URL, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as response:
            result = await response.json()
            elapsed = time.time() - start_time
            
            if response.status == 200:
                content = result.get("content", "")[:50]
                print(f"✅ User {user_id:2d} | {elapsed:5.2f}s | {content}")
                return {"user": user_id, "time": elapsed, "success": True}
            else:
                error = result.get("error", "Unknown")[:50]
                print(f"❌ User {user_id:2d} | {elapsed:5.2f}s | ERROR: {error}")
                return {"user": user_id, "time": elapsed, "success": False, "error": error}
    except asyncio.TimeoutError:
        elapsed = time.time() - start_time
        print(f"⏱️ User {user_id:2d} | {elapsed:5.2f}s | TIMEOUT")
        return {"user": user_id, "time": elapsed, "success": False, "error": "Timeout"}
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ User {user_id:2d} | {elapsed:5.2f}s | {str(e)[:50]}")
        return {"user": user_id, "time": elapsed, "success": False, "error": str(e)}

async def run_stress_test():
    """Run stress test with 20 concurrent users."""
    print("=" * 65)
    print("🔥 STRESS TEST: 20 Concurrent Users")
    print("=" * 65)
    print(f"Backend: {BACKEND_URL}")
    print(f"Model: {MODEL}")
    print(f"Users: {NUM_CONCURRENT_USERS}")
    print("=" * 65)
    
    start_time = time.time()
    
    connector = aiohttp.TCPConnector(limit=50)  # Allow many connections
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [simulate_user(session, i + 1) for i in range(NUM_CONCURRENT_USERS)]
        
        print(f"\n🚀 Launching {NUM_CONCURRENT_USERS} requests NOW!\n")
        results = await asyncio.gather(*tasks)
    
    total_time = time.time() - start_time
    
    # Statistics
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    
    print("\n" + "=" * 65)
    print("📊 RESULTS")
    print("=" * 65)
    print(f"Total users:      {NUM_CONCURRENT_USERS}")
    print(f"Successful:       {len(successful)} ✅")
    print(f"Failed:           {len(failed)} ❌")
    print(f"Total time:       {total_time:.2f}s")
    
    if successful:
        times = [r["time"] for r in successful]
        avg_time = sum(times) / len(times)
        min_time = min(times)
        max_time = max(times)
        
        print(f"\nResponse times:")
        print(f"  Average:        {avg_time:.2f}s")
        print(f"  Fastest:        {min_time:.2f}s")
        print(f"  Slowest:        {max_time:.2f}s")
        
        sequential_estimate = avg_time * len(successful)
        speedup = sequential_estimate / total_time if total_time > 0 else 0
        
        print(f"\nParallelism:")
        print(f"  Sequential est: {sequential_estimate:.2f}s")
        print(f"  Actual time:    {total_time:.2f}s")
        print(f"  Speedup:        {speedup:.1f}x")
        
        if speedup > 2:
            print(f"\n🎉 SUCCESS! Parallel inference working ({speedup:.1f}x speedup)")
        else:
            print(f"\n⚠️  Limited parallelism (only {speedup:.1f}x speedup)")
    
    if failed:
        print(f"\n❌ Failed requests:")
        for f in failed[:5]:
            print(f"   User {f['user']}: {f.get('error', 'Unknown')[:60]}")
        if len(failed) > 5:
            print(f"   ... and {len(failed) - 5} more")

if __name__ == "__main__":
    asyncio.run(run_stress_test())

