
import httpx
import json
from typing import List, Any, Union, Dict, Tuple
from . import config

class ReRanker:
    """
    Handles document re-ranking using either Cohere API or a generic vLLM/local re-ranker endpoint.
    Ensures that regardless of input type (strings or dicts/chunks), the original objects 
    are returned in sorted order, while using their text content for the actual re-ranking.
    """
    
    def __init__(self):
        self.provider = config.RERANK_BINDING
        self.model = config.RERANK_MODEL
        self.host = config.RERANK_BINDING_HOST
        self.api_key = config.COHERE_API_KEY
        self.top_k = config.RERANK_TOP_K
        
        print(f"[RE-RANKER] Initialized ReRanker with provider: {self.provider}, model: {self.model}")

    async def rerank(self, query: str, documents: List[Any], top_n: int = None) -> List[Dict[str, Any]]:
        """
        Re-ranks a list of documents based on the query.
        Returns a list of dictionaries with 'index' and 'relevance_score' for LightRAG compatibility.
        Format: [{'index': int, 'relevance_score': float}, ...]
        """
        print("\n" + "="*50)
        print(f"[RE-RANKER] RERANKER CALLED: {len(documents)} docs")
        print(f"   Query: {query[:50]}")
        
        if not documents:
            return []
            
        n = top_n if top_n is not None else self.top_k
        print(f"[RE-RANKER] Re-ranking {len(documents)} documents for query: '{query[:50]}...' (Top {n})")
        
        # 1. Extract text content for the re-ranking model
        doc_contents = []
        for i, doc in enumerate(documents):
            if isinstance(doc, str):
                doc_contents.append(doc)
            elif isinstance(doc, dict):
                # Try standard keys for chunk content
                content = doc.get("content") or doc.get("text") or doc.get("page_content")
                if content:
                    doc_contents.append(str(content))
                else:
                    # Fallback to stringified dict if no known content key
                    # This might happen if 'doc' is some other object structure
                    print(f"[WARNING] Dictionary at index {i} has no 'content'/'text' key. Using str(doc). keys: {list(doc.keys())}")
                    doc_contents.append(str(doc))
            else:
                doc_contents.append(str(doc))
        
        # 2. Get ranked indices and scores
        try:
            results = []
            if self.provider in ["cohere", "vllm"]:
                results = await self._get_indices_cohere_compatible(query, doc_contents, top_n=n)
            elif self.provider in ["transformers", "local"]:
                 results = await self._get_indices_local(query, doc_contents, top_n=n)
            else:
                print(f"[WARNING] Unknown re-ranking provider: {self.provider}. Returning original order.")
                # Return dummy scores for original order
                results = [(i, 0.99 - (i * 0.01)) for i in range(min(len(documents), n))]
            
            # 3. Construct result using LightRAG expected format
            # LightRAG expects: [{"index": i, "relevance_score": s}, ...]
            formatted_results = []
            for index, score in results:
                if index < len(documents):
                    formatted_results.append({
                        "index": index,
                        "relevance_score": score
                    })

            print(f"[SUCCESS] Re-ranking complete. Returning {len(formatted_results)} scored indices.")
            return formatted_results
                
        except Exception as e:
            print(f"[ERROR] Re-ranking failed: {str(e)}")
            import traceback
            traceback.print_exc()
            # Fallback: return top_n indices in original order with dummy scores
            fallback_results = []
            for i in range(min(len(documents), n)):
                fallback_results.append({
                    "index": i,
                    "relevance_score": 0.0
                })
            return fallback_results

    async def _get_indices_local(self, query: str, doc_contents: List[str], top_n: int) -> List[Tuple[int, float]]:
        """
        Local re-ranking using HuggingFace Transformers. Returns list of (index, score) tuples.
        """
        # Check if we should use vLLM for local execution (e.g. for GGUF)
        if config.RERANK_BINDING == "vllm-local":
            return await self._get_indices_vllm_local(query, doc_contents, top_n)

        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            import torch
            
            if not hasattr(self, '_local_model'):
                print(f"[INFO] Loading local re-ranker model: {self.model}")
                self._local_tokenizer = AutoTokenizer.from_pretrained(self.model, trust_remote_code=True)
                
                # Aggressive pad_token fix
                if self._local_tokenizer.pad_token is None:
                    if self._local_tokenizer.eos_token is not None:
                        self._local_tokenizer.pad_token = self._local_tokenizer.eos_token
                    else:
                        self._local_tokenizer.add_special_tokens({'pad_token': '[PAD]'})
                
                self._local_model = AutoModelForSequenceClassification.from_pretrained(
                    self.model, 
                    trust_remote_code=True,
                    torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                    device_map="auto"
                )
                self._local_model.config.pad_token_id = self._local_tokenizer.pad_token_id
                self._local_model.eval()
                print("[SUCCESS] Local re-ranker loaded and configured.")

            pairs = [[query, doc] for doc in doc_contents]
            
            inputs = self._local_tokenizer(
                pairs, 
                padding=True, 
                truncation=True, 
                return_tensors="pt", 
                max_length=512
            ).to(self._local_model.device)
            
            with torch.no_grad():
                outputs = self._local_model(**inputs)
                if hasattr(outputs, 'logits'):
                    scores = outputs.logits.view(-1)
                else:
                    scores = outputs.view(-1)
                
            # Pair scores with INDICES
            scored_indices = zip(scores.cpu().tolist(), range(len(doc_contents)))
            # Sort by score desc
            sorted_indices = sorted(scored_indices, key=lambda x: x[0], reverse=True)
            
            # Extract top_n
            top_results = sorted_indices[:top_n]
            
            print(f"[INFO] Rerank scores: {[f'{s:.4f}' for s, i in top_results[:5]]}")
            
            # Return list of (index, score)
            return [(idx, score) for score, idx in top_results]
            
        except ImportError:
            print("[ERROR] 'transformers' or 'torch' not installed. Please run: pip install transformers torch")
            return [(i, 0.0) for i in range(min(len(doc_contents), top_n))]
        except Exception as e:
            print(f"[ERROR] Local re-ranking error: {e}")
            raise e

    async def _get_indices_vllm_local(self, query: str, doc_contents: List[str], top_n: int) -> List[Tuple[int, float]]:
        """
        Local re-ranking using vLLM (for GGUF or other supported formats).
        Note: This initializes the vLLM engine in-process. 
        """
        try:
            from vllm import LLM, SamplingParams
        except ImportError:
            print("[ERROR] 'vllm' not installed. Please ensure it is installed in your python environment.")
            return [(i, 0.0) for i in range(min(len(doc_contents), top_n))]

        if not hasattr(self, '_vllm_model'):
            print(f"[INFO] Loading vLLM re-ranker model: {self.model}")
            # Ensure model path is absolute if local
            model_path = self.model
            if os.path.exists(f"./models/{self.model.split('/')[-1]}"):
                 # Check specific GGUF file if provided
                 pass
            
            try:
                # Initialize vLLM
                # Note: vLLM usually expects a directory for GGUF or specific kwarg
                # For classification/scoring, vLLM support is specific. 
                # Assuming standard generation/scoring API availability or using it as a classifier if supported.
                # However, many rerankers are CrossEncoders which vLLM might not support directly as 'LLM' class without 'task="classify"'.
                # As of early 2025, vLLM added support for embedding/reward models.
                # Use 'task="score"' or similar if available, or fallback to generation-based scoring if it's a generation model.
                # Qwen Reranker is typically a CrossEncoder (SequenceClassification).
                # vLLM 'classify' entrypoint?
                
                # If vLLM supports this model architecture (Qwen2ForSequenceClassification), we instantiate it.
                self._vllm_model = LLM(model=self.model, task="classify", trust_remote_code=True) # Hypothetical task param
                print("[SUCCESS] vLLM re-ranker loaded.")
            except Exception as e:
                print(f"[ERROR] Failed to load vLLM: {e}")
                raise e

        # Prepare inputs
        # vLLM classify/score API details:
        # Assuming call inputs are (text_d, text_q) pairs or similar.
        # This implementation depends heavily on the specific vLLM version's API for classification.
        
        # Placeholder for actual vLLM classification call
        # results = self._vllm_model.classify(pairs)
        print("[WARNING] vLLM local reranking implemented as placeholder. Please verify vLLM API version support for classification.")
        return [(i, 0.9) for i in range(min(len(doc_contents), top_n))]


    async def _get_indices_cohere_compatible(self, query: str, doc_contents: List[str], top_n: int) -> List[Tuple[int, float]]:
        """
        Hits a Cohere-compatible /rerank endpoint. Returns list of (index, score) tuples.
        """
        url = self.host
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key if self.api_key else 'EMPTY'}"
        }
        
        payload = {
            "model": self.model,
            "query": query,
            "documents": doc_contents, # Send STRINGS
            "top_n": top_n
        }
        
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            result = response.json()
            
        ranked_results = result.get("results", [])
        
        # Log scores for debugging
        scores = [f"{r.get('relevance_score', 0):.4f}" for r in ranked_results]
        print(f"[INFO] Re-ranker scores: {scores}")
        
        # Extract indices and scores
        results = []
        for item in ranked_results:
            idx = item.get("index")
            score = item.get("relevance_score", 0.0)
            if idx is not None and 0 <= idx < len(doc_contents):
                results.append((idx, score))
                
        return results
