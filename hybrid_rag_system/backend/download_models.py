import os
from huggingface_hub import snapshot_download

def download_models():
    print("🚀 Starting model download...")
    
    models_to_download = [
        # "Qwen/Qwen3-Reranker-0.6B", # Already downloaded
    ]
    
    # GGUF Model - User requested Mungert/Qwen3-Reranker-8B-GGUF
    gguf_repo = "Mungert/Qwen3-Reranker-4B-GGUF"
    gguf_file = "Qwen3-Reranker-4B-q4_k_m.gguf"
    
    print(f"\n⬇️  Processing GGUF: {gguf_repo}")
    try:
        # We need to be careful with GGUF downloads. Using snapshot_download with ignore_patterns might work better
        # or just allow_patterns.
        # Also specifying local_dir to avoid symlink issues on Windows if possible.
        path = snapshot_download(
            repo_id=gguf_repo,
            allow_patterns=[f"*{gguf_file}*"], # Flexible match
            local_dir=f"./models/{gguf_repo.split('/')[-1]}", 
            local_dir_use_symlinks=False
        )
        print(f"✅ Download complete: {path}")
    except Exception as e:
        print(f"❌ Failed to download GGUF: {e}")

    for model_name in models_to_download:
        print(f"\n⬇️  Processing: {model_name}")
        try:
            # maintain snapshot_download for robust file fetching
            path = snapshot_download(repo_id=model_name)
            print(f"✅ Download complete: {path}")
            
            # Optional: detailed verification using transformers
            try:
                from transformers import AutoTokenizer
                print(f"🔍 Verifying tokenizer for {model_name}...")
                tokenizer = AutoTokenizer.from_pretrained(path, trust_remote_code=True)
                print(f"✅ Tokenizer loaded successfully.")
            except Exception as e:
                print(f"⚠️  Tokenizer verification warning: {e}")
                
        except Exception as e:
            print(f"❌ Failed to download {model_name}: {e}")

if __name__ == "__main__":
    download_models()
