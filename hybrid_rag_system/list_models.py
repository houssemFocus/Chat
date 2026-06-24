import requests
import urllib3
import json

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def list_available_models():
    # Use our local HTTP proxy on port 11434!
    url = "http://localhost:11434/api/tags"
    headers = {
        "Authorization": "Bearer ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026",
        "Content-Type": "application/json"
    }
    
    print(f"Connecting to proxy at {url}...")
    try:
        response = requests.get(url, headers=headers, verify=False)
        response.raise_for_status()
        data = response.json()
        models = data.get("models", [])
        
        print(f"Found {len(models)} model(s):\n")
        for idx, model in enumerate(models, 1):
            name = model.get("name", "Unknown")
            size = model.get("size", 0)
            size_gb = size / (1024**3) if size > 0 else 0
            print(f"{idx}. {name} ({size_gb:.2f} GB)")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_available_models()
