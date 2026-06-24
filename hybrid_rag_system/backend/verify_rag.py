import asyncio
import httpx
import json

async def test_query():
    url = "http://localhost:8000/api/chat"
    payload = {
        "message": "Comment doivent être traités les événements après la date de clôture ?"
    }
    
    print(f"Sending query: {payload['message']}")
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload)
            print(f"Status Code: {response.status_code}")
            if response.status_code == 200:
                print("Response:")
                print(json.dumps(response.json(), indent=2))
            else:
                print(f"Error: {response.text}")
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    asyncio.run(test_query())
