#!/usr/bin/env python3
"""
Test script to verify multi-user inference through the Flask backend.
Simulates multiple users sending chat requests simultaneously.
"""

import asyncio
import aiohttp
import time
import json

BACKEND_URL = "http://localhost:5000/api/chat"
MODEL = "gemma3:4b"  # Using smaller model for faster testing
NUM_CONCURRENT_USERS = 4

async def simulate_user_request(session, user_id: int, message: str):
    """Simulate a user sending a chat request."""
    start_time = time.time()
    
    payload = {
        "messages": [
            {"role": "user", "content": message}
        ],
        "model": MODEL,
        "temperature": 0.3
    }
    
    try:
        async with session.post(BACKEND_URL, json=payload) as response:
            result = await response.json()
            elapsed = time.time() - start_time
            
            if response.status == 200:
                content = result.get("content", "")[:80]
                print(f"✅ User {user_id} got response in {elapsed:.2f}s")
                print(f"   Response: {content}...")
                return {"user": user_id, "time": elapsed, "success": True}
            else:
                error = result.get("error", "Unknown error")
                print(f"❌ User {user_id} failed after {elapsed:.2f}s: {error}")
                return {"user": user_id, "time": elapsed, "success": False, "error": error}
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ User {user_id} exception after {elapsed:.2f}s: {e}")
        return {"user": user_id, "time": elapsed, "success": False, "error": str(e)}

async def test_multi_user_inference():
    """Test multiple concurrent users making inference requests."""
    print("=" * 60)
    print("Testing Multi-User Inference through Flask Backend")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Model: {MODEL}")
    print(f"Concurrent users: {NUM_CONCURRENT_USERS}")
    print("=" * 60)
    
    messages = [
        "What is 2+2? Answer in one word.",
        "Name a color. One word only.",
        "Capital of France? One word.",
        "Largest planet? One word.",
    ]
    
    start_time = time.time()
    
    async with aiohttp.ClientSession() as session:
        # Simulate all users sending requests at the same time
        tasks = [
            simulate_user_request(session, i + 1, messages[i % len(messages)])
            for i in range(NUM_CONCURRENT_USERS)
        ]
        
        print(f"\n🚀 {NUM_CONCURRENT_USERS} users sending requests simultaneously...\n")
        results = await asyncio.gather(*tasks)
    
    total_time = time.time() - start_time
    
    # Calculate statistics
    successful = [r for r in results if r["success"]]
    failed = [r for r in results if not r["success"]]
    avg_time = sum(r["time"] for r in successful) / len(successful) if successful else 0
    
    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Total users: {NUM_CONCURRENT_USERS}")
    print(f"Successful: {len(successful)}")
    print(f"Failed: {len(failed)}")
    print(f"Total wall-clock time: {total_time:.2f}s")
    print(f"Average response time: {avg_time:.2f}s")
    
    # Check if parallel processing is working
    if len(successful) > 0:
        sequential_estimate = avg_time * len(successful)
        speedup = sequential_estimate / total_time if total_time > 0 else 0
        
        print(f"\nEstimated sequential time: {sequential_estimate:.2f}s")
        print(f"Actual parallel time: {total_time:.2f}s")
        print(f"Speedup factor: {speedup:.2f}x")
        
        if speedup > 1.5:
            print("\n✅ MULTI-USER INFERENCE IS WORKING!")
            print(f"   {NUM_CONCURRENT_USERS} users served concurrently ({speedup:.1f}x faster)")
        elif speedup > 1.1:
            print("\n⚠️  PARTIAL PARALLELISM")
            print("   Some concurrent processing, but not fully parallel")
        else:
            print("\n❌ SEQUENTIAL PROCESSING")
            print("   Users are being served one at a time")
            print("   Check Flask threaded=True and OLLAMA_NUM_PARALLEL")
    
    for f in failed:
        print(f"\n⚠️  User {f['user']} error: {f.get('error', 'Unknown')}")
    
    return len(successful) == NUM_CONCURRENT_USERS and (len(successful) < 2 or speedup > 1.5)

if __name__ == "__main__":
    result = asyncio.run(test_multi_user_inference())
    exit(0 if result else 1)

