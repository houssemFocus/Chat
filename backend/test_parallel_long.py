#!/usr/bin/env python3
"""
Test parallel streaming with LONG prompts - FULL STREAM OUTPUT
Simulates real usage where multiple users get complete responses simultaneously.
"""

import asyncio
import aiohttp
import time
import sys
import json

# Configuration
BACKEND_URL = "http://localhost:5000/api/chat/stream"
MODEL = "gemma3:4b"
NUM_USERS = 4

# Long prompts that will generate substantial output
LONG_PROMPTS = [
    "Write a detailed 3-paragraph explanation of how photosynthesis works.",
    "Explain the history of the Roman Empire in 3 paragraphs.",
    "Describe machine learning and neural networks in 3 paragraphs.",
    "Write about the solar system and planets in 3 paragraphs.",
]

# Track real-time progress
user_progress = {}

async def stream_request(session, user_id: int, prompt: str):
    """Send a streaming request and stream FULL output."""
    start_time = time.time()
    first_token_time = None
    token_count = 0
    full_content = ""
    last_print_time = start_time

    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": MODEL,
        "temperature": 0.3
    }

    try:
        async with session.post(BACKEND_URL, json=payload, timeout=aiohttp.ClientTimeout(total=300)) as resp:
            async for line in resp.content:
                line_str = line.decode('utf-8').strip()

                for single_line in line_str.split('\n'):
                    if single_line.startswith('data:') and '[DONE]' not in single_line:
                        data_part = single_line[5:].strip()
                        if data_part and data_part != '':
                            try:
                                parsed = json.loads(data_part)
                                content = parsed.get('content', '')
                                if content:
                                    if first_token_time is None:
                                        first_token_time = time.time() - start_time
                                        print(f"  🟢 User {user_id}: FIRST TOKEN at {first_token_time:.2f}s")

                                    token_count += 1
                                    full_content += content

                                    # Print progress every 2 seconds
                                    now = time.time()
                                    if now - last_print_time > 2.0:
                                        elapsed = now - start_time
                                        words = len(full_content.split())
                                        print(f"  📝 User {user_id}: {words} words, {elapsed:.1f}s elapsed")
                                        last_print_time = now

                                # Check for done signal
                                if parsed.get('done'):
                                    break
                            except json.JSONDecodeError:
                                pass

    except asyncio.TimeoutError:
        print(f"  ⚠️  User {user_id}: Timeout after {time.time() - start_time:.1f}s")
        return None
    except Exception as e:
        print(f"  ❌ User {user_id}: Error - {e}")
        return None

    total_time = time.time() - start_time
    word_count = len(full_content.split())
    print(f"  ✅ User {user_id}: DONE - {word_count} words in {total_time:.1f}s")

    return {
        'user': user_id,
        'first_token': first_token_time,
        'total': total_time,
        'tokens': token_count,
        'words': word_count,
        'preview': full_content[:100]
    }

async def main():
    print("=" * 70)
    print("PARALLEL STREAMING TEST - FULL OUTPUT")
    print("=" * 70)
    print(f"Backend: {BACKEND_URL}")
    print(f"Model: {MODEL}")
    print(f"Users: {NUM_USERS}")
    print("=" * 70)
    print()
    print("Each user will receive a COMPLETE response (not just first token)")
    print("Watch the interleaved progress - if parallel, all users progress together")
    print()
    print("Starting all requests simultaneously...")
    print("-" * 70)

    global_start = time.time()

    async with aiohttp.ClientSession() as session:
        tasks = [
            stream_request(session, i + 1, LONG_PROMPTS[i % len(LONG_PROMPTS)])
            for i in range(NUM_USERS)
        ]
        results = await asyncio.gather(*tasks)

    total_wall_time = time.time() - global_start

    print("-" * 70)
    print()

    # Analyze results
    valid_results = [r for r in results if r and r.get('first_token')]

    if not valid_results:
        print("❌ No successful results!")
        return

    first_tokens = [r['first_token'] for r in valid_results]
    total_times = [r['total'] for r in valid_results]
    total_words = sum(r['words'] for r in valid_results)

    min_ft = min(first_tokens)
    max_ft = max(first_tokens)
    spread = max_ft - min_ft

    # Check if completions were parallel (all finished around same time)
    completion_spread = max(total_times) - min(total_times)

    print("=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)

    for r in sorted(valid_results, key=lambda x: x['total']):
        print(f"  User {r['user']}: {r['words']} words in {r['total']:.1f}s (first token: {r['first_token']:.2f}s)")

    print()
    print(f"First token spread: {spread:.2f}s (min={min_ft:.2f}s, max={max_ft:.2f}s)")
    print(f"Completion spread: {completion_spread:.1f}s")
    print(f"Total words generated: {total_words}")
    print(f"Total wall time: {total_wall_time:.1f}s")

    # Calculate theoretical sequential time
    avg_time = sum(total_times) / len(total_times)
    sequential_estimate = avg_time * len(valid_results)
    speedup = sequential_estimate / total_wall_time if total_wall_time > 0 else 0

    print(f"Estimated sequential time: {sequential_estimate:.1f}s")
    print(f"Speedup: {speedup:.2f}x")
    print()

    if spread < 2.0 and speedup > 1.5:
        print("✅ PARALLEL STREAMING CONFIRMED!")
        print(f"   {len(valid_results)} users served concurrently with {speedup:.1f}x speedup")
    elif spread < 5.0:
        print("⚠️  PARTIALLY PARALLEL")
        print(f"   Some concurrency but not optimal. Speedup: {speedup:.1f}x")
    else:
        print("❌ SEQUENTIAL PROCESSING!")
        print(f"   Requests are being queued. Speedup: {speedup:.1f}x")
        print()
        print("   Check: OLLAMA_NUM_PARALLEL, nginx proxy_buffering, Flask threads")

if __name__ == "__main__":
    asyncio.run(main())

