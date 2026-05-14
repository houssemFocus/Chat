from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from web_search_engine import WebSearchTool, WebSearchRAG, WebScraper
import os

app = FastAPI(title="WebSearch Service", version="1.0.0")

class SearchRequest(BaseModel):
    query: str
    max_results: int = 5
    timelimit: Optional[str] = None

class RAGSearchRequest(BaseModel):
    query: str
    max_results: int = 5
    top_k: int = 5
    timelimit: Optional[str] = None

class ScrapeRequest(BaseModel):
    url: str
    extract_images: bool = True
    max_length: int = 50000

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "websearch"}

@app.post("/search")
def search(request: SearchRequest):
    try:
        results = WebSearchTool.search(
            query=request.query,
            max_results=request.max_results,
            timelimit=request.timelimit
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search/rag")
def search_rag(request: RAGSearchRequest):
    try:
        results = WebSearchRAG.search_with_rag(
            query=request.query,
            max_results=request.max_results,
            top_k=request.top_k,
            timelimit=request.timelimit
        )
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/scrape")
def scrape(request: ScrapeRequest):
    try:
        results = WebScraper.scrape_url(
            url=request.url,
            extract_images=request.extract_images
        )
        return results
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"Scrape failed: {error_details}")
        # Return a 200 with error details instead of 500 to debug via application logic
        return {
            "success": False,
            "url": request.url,
            "error": str(e),
            "details": error_details
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
