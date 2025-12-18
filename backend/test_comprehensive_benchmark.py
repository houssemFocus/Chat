#!/usr/bin/env python3
"""
Comprehensive benchmark: GPU VRAM, timing, tokens, and concurrent inference.
"""

import asyncio
import aiohttp
import time
import json
import subprocess
import threading
from datetime import datetime

BACKEND_URL = "http://localhost:5000/api/chat"
MODEL = "gpt-oss:20b"
NUM_CONCURRENT_USERS = 8  # Reduced for long prompts

# Long coding prompts
PROMPTS = [
    "Write a Python Flask chatbot API with user authentication, message history, and streaming responses. Include full code.",
    "Create a React TypeScript component for a chat interface with message bubbles, typing indicators, and auto-scroll.",
    "Build a WebSocket server in Python that handles multiple chat rooms with user presence and message broadcasting.",
    "Write a complete SQLite database module for storing chat conversations, users, and messages with CRUD operations.",
    "Create a Node.js Express middleware for JWT authentication with refresh tokens and session management.",
    "Build a Python async chat client using aiohttp that connects to an API and handles streaming responses.",
    "Write a Vue.js chat component with Vuex state management, real-time updates, and message pagination.",
    "Create a FastAPI backend for a chatbot with rate limiting, input validation, and error handling.",
    "Build a Docker Compose setup for a chat application with nginx, flask, redis, and postgresql.",
    "Write a Python script for fine-tuning a language model on custom chat data with training loops.",
    "Create a Kubernetes deployment manifest for a scalable chat microservices architecture.",
    "Build a GraphQL API for chat messages with subscriptions for real-time updates.",
    "Write a complete unit test suite for a chat API using pytest with mocking and fixtures.",
    "Create a Redis-based message queue system for handling async chat message processing.",
    "Build a chat analytics dashboard backend that tracks user engagement and message statistics.",
    "Write a Python decorator for caching chat responses with TTL and cache invalidation.",
    "Create a load balancer configuration for distributing chat traffic across multiple servers.",
    "Build a chat message encryption system using Python cryptography library with key exchange.",
    "Write a complete CI/CD pipeline for a chat application using GitHub Actions.",
    "Create a monitoring and alerting system for chat server health using Prometheus metrics.",
]

# Global VRAM tracking
vram_samples = []
vram_tracking = True

def get_gpu_stats():
    """Get current GPU VRAM usage."""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=memory.used,memory.total,utilization.gpu', 
             '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=5
        )
        if result.returncode == 0:
            parts = result.stdout.strip().split(', ')
            return {
                'used_mb': int(parts[0]),
                'total_mb': int(parts[1]),
                'gpu_util': int(parts[2]),
                'timestamp': time.time()
            }
    except:
        pass
    return None

def vram_monitor():
    """Background thread to monitor VRAM."""
    global vram_tracking, vram_samples
    while vram_tracking:
        stats = get_gpu_stats()
        if stats:
            vram_samples.append(stats)
        time.sleep(0.5)

def count_tokens(text):
    """Rough token count (words * 1.3)."""
    return int(len(text.split()) * 1.3)

async def benchmark_user(session, user_id: int):
    """Run benchmark for one user."""
    prompt = PROMPTS[user_id % len(PROMPTS)]
    input_tokens = count_tokens(prompt)
    
    start_time = time.time()
    start_vram = get_gpu_stats()
    
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": MODEL,
        "temperature": 0.7
    }
    
    try:
        async with session.post(BACKEND_URL, json=payload, 
                                timeout=aiohttp.ClientTimeout(total=300)) as response:
            result = await response.json()
            elapsed = time.time() - start_time
            
            if response.status == 200:
                content = result.get("content", "")
                output_tokens = count_tokens(content)
                tokens_per_sec = output_tokens / elapsed if elapsed > 0 else 0
                
                return {
                    "user": user_id,
                    "success": True,
                    "time": elapsed,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "tokens_per_sec": tokens_per_sec,
                    "response_preview": content[:100],
                    "response_length": len(content)
                }
            else:
                return {"user": user_id, "success": False, "time": elapsed,
                        "error": result.get("error", "Unknown")}
    except Exception as e:
        return {"user": user_id, "success": False, "time": time.time() - start_time,
                "error": str(e)[:100]}

async def run_benchmark():
    """Run the full benchmark."""
    global vram_tracking, vram_samples

    print("=" * 80)
    print("🔥 COMPREHENSIVE BENCHMARK: GPU + Timing + Tokens")
    print("=" * 80)
    print(f"Model:            {MODEL}")
    print(f"Concurrent users: {NUM_CONCURRENT_USERS}")
    print(f"Prompt type:      Long coding tasks")
    print("=" * 80)

    # Get initial GPU state
    initial_gpu = get_gpu_stats()
    if initial_gpu:
        print(f"\n📊 Initial GPU State:")
        print(f"   VRAM Used:     {initial_gpu['used_mb']:,} MB / {initial_gpu['total_mb']:,} MB")
        print(f"   GPU Util:      {initial_gpu['gpu_util']}%")

    # Start VRAM monitoring
    vram_samples = []
    vram_tracking = True
    monitor_thread = threading.Thread(target=vram_monitor, daemon=True)
    monitor_thread.start()

    print(f"\n🚀 Launching {NUM_CONCURRENT_USERS} concurrent requests...\n")
    print("-" * 80)
    print(f"{'User':>4} | {'Time':>7} | {'In Tok':>7} | {'Out Tok':>8} | {'Tok/s':>7} | {'Status'}")
    print("-" * 80)

    start_time = time.time()

    connector = aiohttp.TCPConnector(limit=50)
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [benchmark_user(session, i + 1) for i in range(NUM_CONCURRENT_USERS)]
        results = await asyncio.gather(*tasks)

    total_time = time.time() - start_time
    vram_tracking = False

    # Print individual results
    for r in sorted(results, key=lambda x: x.get('time', 999)):
        if r['success']:
            print(f"{r['user']:>4} | {r['time']:>6.1f}s | {r['input_tokens']:>7} | "
                  f"{r['output_tokens']:>8} | {r['tokens_per_sec']:>6.1f} | ✅")
        else:
            print(f"{r['user']:>4} | {r['time']:>6.1f}s | {'--':>7} | {'--':>8} | {'--':>7} | ❌ {r.get('error', '')[:30]}")

    # Calculate statistics
    successful = [r for r in results if r['success']]
    failed = [r for r in results if not r['success']]

    print("\n" + "=" * 80)
    print("📈 SUMMARY")
    print("=" * 80)

    print(f"\n⏱️  TIMING:")
    print(f"   Total wall time:     {total_time:.2f}s")
    print(f"   Successful requests: {len(successful)}/{NUM_CONCURRENT_USERS}")

    if successful:
        times = [r['time'] for r in successful]
        print(f"   Avg response time:   {sum(times)/len(times):.2f}s")
        print(f"   Min response time:   {min(times):.2f}s")
        print(f"   Max response time:   {max(times):.2f}s")

        seq_estimate = sum(times)
        speedup = seq_estimate / total_time
        print(f"   Sequential estimate: {seq_estimate:.2f}s")
        print(f"   Speedup factor:      {speedup:.1f}x")

    if successful:
        total_in = sum(r['input_tokens'] for r in successful)
        total_out = sum(r['output_tokens'] for r in successful)
        avg_tps = sum(r['tokens_per_sec'] for r in successful) / len(successful)
        total_tps = total_out / total_time

        print(f"\n📝 TOKENS:")
        print(f"   Total input tokens:  {total_in:,}")
        print(f"   Total output tokens: {total_out:,}")
        print(f"   Avg tokens/response: {total_out // len(successful):,}")
        print(f"   Avg tokens/sec/user: {avg_tps:.1f}")
        print(f"   Total throughput:    {total_tps:.1f} tokens/sec")

    if vram_samples:
        max_vram = max(s['used_mb'] for s in vram_samples)
        min_vram = min(s['used_mb'] for s in vram_samples)
        avg_vram = sum(s['used_mb'] for s in vram_samples) / len(vram_samples)
        max_util = max(s['gpu_util'] for s in vram_samples)
        avg_util = sum(s['gpu_util'] for s in vram_samples) / len(vram_samples)
        total_vram = vram_samples[0]['total_mb']

        print(f"\n🎮 GPU VRAM:")
        print(f"   Total VRAM:          {total_vram:,} MB")
        print(f"   Peak VRAM used:      {max_vram:,} MB ({100*max_vram/total_vram:.1f}%)")
        print(f"   Min VRAM used:       {min_vram:,} MB")
        print(f"   Avg VRAM used:       {avg_vram:,.0f} MB")
        print(f"   Peak GPU util:       {max_util}%")
        print(f"   Avg GPU util:        {avg_util:.0f}%")

    if failed:
        print(f"\n❌ FAILURES ({len(failed)}):")
        for f in failed[:5]:
            print(f"   User {f['user']}: {f.get('error', 'Unknown')[:60]}")

    print("\n" + "=" * 80)
    if len(successful) == NUM_CONCURRENT_USERS:
        print("🎉 ALL REQUESTS SUCCESSFUL!")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(run_benchmark())

