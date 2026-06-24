import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def list_remote_models():
    # Connect DIRECTLY to the remote VPN server over port 443!
    url = "https://172.21.29.2/api/tags"
    headers = {
        "Authorization": "Bearer ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026",
        "Content-Type": "application/json"
    }
    
    print(f"Connecting DIRECTLY to remote server at {url}...")
    try:
        response = requests.get(url, headers=headers, verify=False, timeout=10.0)
        response.raise_for_status()
        data = response.json()
        models = data.get("models", [])
        
        print(f"Found {len(models)} model(s) on the remote server:\n")
        for idx, model in enumerate(models, 1):
            name = model.get("name", "Unknown")
            size = model.get("size", 0)
            size_gb = size / (1024**3) if size > 0 else 0
            print(f"{idx}. {name} ({size_gb:.2f} GB)")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_remote_models()
