import asyncio
import os
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent))

from src.api import init_rag
from lightrag import QueryParam

async def verify():
    print("🚀 Initializing RAG...")
    rag = await init_rag()
    
    query = "Quels sont les trois facteurs permettant de moduler le montant du crédit dispensé par la banque ?"
    print(f"❓ Querying: {query}")
    
    # We use a mocked or real LLM call depending on environment, 
    # but what we care about is the logging in ollama_support.py
    try:
        await rag.aquery(
            query,
            param=QueryParam(mode="hybrid")
        )
    except Exception as e:
        print(f"⚠️ Query error (might be expected if Ollama is off): {e}")

    log_file = Path("logs/last_ollama_prompt.txt")
    if log_file.exists():
        print(f"✅ Log file found: {log_file}")
        content = log_file.read_text(encoding="utf-8")
        
        print("\n--- LOG CONTENT PREVIEW ---")
        print(content[:1000])
        print("--- END PREVIEW ---\n")
        
        if "n/a" in content and "---Réponse---" in content:
            print("❌ FAIL: 'n/a' still found in response section.")
        elif query in content:
            print("✅ SUCCESS: User query found in log.")
        else:
            print("❓ WARNING: User query NOT found in log, but 'n/a' also not found. Check placeholder.")
            
        if "USER PROMPT/CONTEXT:" in content:
            print("❌ FAIL: Extra headers still present.")
        else:
            print("✅ SUCCESS: Extra headers removed.")
    else:
        print("❌ FAIL: Log file not generated.")

if __name__ == "__main__":
    asyncio.run(verify())
