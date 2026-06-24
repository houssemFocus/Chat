import asyncio
import ollama

async def check_dimension():
    model = "qwen3-embedding:8b"
    print(f"Checking dimension for {model}...")
    try:
        client = ollama.AsyncClient(host="http://localhost:11434")
        response = await client.embeddings(
            model=model,
            prompt="test"
        )
        embedding = response["embedding"]
        print(f"Dimension: {len(embedding)}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(check_dimension())
