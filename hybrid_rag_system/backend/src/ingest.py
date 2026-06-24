import os
import asyncio
from pathlib import Path
import fitz  # PyMuPDF
from lightrag import LightRAG, QueryParam
from lightrag.utils import EmbeddingFunc
import config

def clean_text(text: str) -> str:
    """
    Clean text by removing running headers/footers and fixing hyphenation.
    """
    import re
    
def clean_text(text: str) -> str:
    """
    Clean text by removing running headers/footers and fixing hyphenation.
    Specific to Banque Centrale de Tunisie documents.
    """
    import re
    
    # 1. Remove repeated headers/footers
    # "Banque Centrale de Tunisie - Page 1" or "Page 1 / 5"
    text = re.sub(r"(Banque Centrale de Tunisie|BCT)\s*[-–]?\s*(Page)?\s*\d+(\s*/\s*\d+)?", "", text, flags=re.IGNORECASE)
    
    # Remove standalone page numbers at bottom/top
    text = re.sub(r"^\s*\d+\s*$", "", text, flags=re.MULTILINE)
    
    # 2. Fix hyphenated words at end of lines
    text = re.sub(r"(\w+)-\n(\w+)", r"\1\2", text)
    
    # 3. Normalize whitespace (preserve paragraph breaks)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n", "\n\n", text).strip()
    
    return text

async def ingest_data():
    # Initialize LightRAG with Ollama
    from ollama_support import ollama_model_complete, ollama_embedding, ollama_image_caption
    from prompts import ENTITY_TYPES, apply_french_prompts
    
    # Apply global French prompts
    apply_french_prompts()

    # Wrap LLM function to pass model and host from config
    async def wrapped_llm(prompt, system_prompt=None, history_messages=[], **kwargs):
        return await ollama_model_complete(
            prompt, 
            system_prompt=system_prompt, 
            history_messages=history_messages,
            model=config.LLM_MODEL,
            host=config.OLLAMA_HOST,
            **kwargs
        )
    
    # Wrap embedding function with EmbeddingFunc
    wrapped_embed = EmbeddingFunc(
        embedding_dim=config.EMBEDDING_DIMENSION,
        max_token_size=8192,
        func=lambda texts: ollama_embedding(texts, model=config.EMBEDDING_MODEL, host=config.OLLAMA_HOST)
    )
    
    llm_func = wrapped_llm
    embed_func = wrapped_embed
    print(f"Using Ollama: LLM={config.LLM_MODEL}, Embed={config.EMBEDDING_MODEL}")

    rag_kwargs = {
        "working_dir": str(config.LIGHTRAG_WORK_DIR),
        "llm_model_name": config.LLM_MODEL,
        "graph_storage": "Neo4JStorage",
        "log_level": "INFO",
        "default_embedding_timeout": config.EMBEDDING_TIMEOUT,
        "default_llm_timeout": config.LLM_TIMEOUT,
        "addon_params": {"language": "French", "entity_types": ENTITY_TYPES},
        "vector_storage": "MilvusVectorDBStorage",
        "vector_db_storage_cls_kwargs": {
            "uri": config.MILVUS_URI,
            "user": config.MILVUS_USER,
            "password": config.MILVUS_PASSWORD,
            "db_name": config.MILVUS_DB_NAME,
            "collection_name": config.MILVUS_COLLECTION
        }
    }
    
    if llm_func is not None:
        rag_kwargs["llm_model_func"] = llm_func
    if embed_func is not None:
        rag_kwargs["embedding_func"] = embed_func
    
    rag = LightRAG(**rag_kwargs)
    
    # CRITICAL: Initialize storages as required by LightRAG
    await rag.initialize_storages()

    input_files = list(Path(config.INPUT_DIR).rglob("*"))
    print(f"Found {len(input_files)} files in {config.INPUT_DIR}")

    for file_path in input_files:
        if not file_path.is_file():
            continue
            
        try:
            content = f"Source: {file_path.name}\n\n"
            print(f"Processing {file_path.name}...")
            
            if file_path.suffix.lower() == '.pdf':
                doc = fitz.open(file_path)
                for page_index, page in enumerate(doc):
                    print(f"  - Page {page_index + 1}/{len(doc)}")
                    # Get blocks (text and images)
                    # blocks is a list of items: (x0, y0, x1, y1, "lines"|"image", block_no, block_type)
                    page_dict = page.get_text("dict")
                    blocks = page_dict.get("blocks", [])
                    
                    # Sort blocks vertically
                    blocks.sort(key=lambda b: b["bbox"][1]) 

                    for block in blocks:
                        if block["type"] == 0: # Text
                            for line in block["lines"]:
                                for span in line["spans"]:
                                    content += span["text"] + " "
                                content += "\n"
                            content += "\n"
                        
                        elif block["type"] == 1: # Image
                            # Extract image
                            image_bytes = block["image"]
                            # Generate description
                            print(f"    - Found image, generating caption with {config.VISION_MODEL}...")
                            try:
                                description = await ollama_image_caption(image_bytes, model=config.VISION_MODEL)
                                print(f"      Caption: {description[:50]}...")
                                content += f"\n[IMAGE DESCRIPTION: {description}]\n"
                            except Exception as e:
                                print(f"      ❌ Image captioning failed: {e}")
                
                doc.close()

            elif file_path.suffix.lower() in ['.txt', '.md']:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            
            if content:
                # Apply text cleaning
                cleaned_content = clean_text(content)
                print(f"Ingesting {file_path.name} ({len(cleaned_content)} chars)...")
                await rag.ainsert(cleaned_content, file_paths=[str(file_path)])
                print(f"Done.")
                
        except Exception as e:
            print(f"Error processing {file_path.name}: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(ingest_data())
