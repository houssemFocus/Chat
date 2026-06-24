from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
import sys
import os

# Add parent dir to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.rerank import ReRanker
from src import config

app = FastAPI(title="Local vLLM-Compatible Re-ranker")

# Initialize the local re-ranker
# We force it to 'transformers' mode for this server
config.RERANK_BINDING = "transformers"
reranker_logic = ReRanker()

class RerankRequest(BaseModel):
    model: str
    query: str
    documents: List[str]
    top_n: Optional[int] = 5

@app.post("/v1/rerank")
@app.post("/rerank")
async def rerank(request: RerankRequest):
    try:
        # Use our existing local re-ranker logic
        # This handles the Qwen padding fix and ranking
        results = await reranker_logic.rerank(request.query, request.documents, top_n=request.top_n)
        
        # We need to return data in the format Cohere/vLLM expects
        # { "results": [ { "index": int, "relevance_score": float }, ... ] }
        # Note: Our rerank() method currently returns List[str], but we need scores for the API format.
        # Let's adjust slightly for API compatibility if needed, 
        # but the main ReRanker class is what we'll use.
        # results is a list of {"index": idx, "relevance_score": score}
        # The Cohere/vLLM format expects: 
        # { "results": [ { "index": int, "relevance_score": float }, ... ] }
        # Our internal ReRanker.rerank already returns this exact format!
        
        return {"results": results}
    except Exception as e:
        print(f"Server Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    print("🚀 Starting Re-ranker Server on port 15003...")
    uvicorn.run(app, host="0.0.0.0", port=15003)
