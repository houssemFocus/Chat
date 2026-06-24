import requests
import urllib3
import json

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

def pull_model(model_name):
    url = "http://localhost:11434/api/pull"
    headers = {
        "Authorization": "Bearer ATJ-OLLAMA-0d28d0acdf159a00b22ed8b28ffef456-wE4HtBADSkZhJSGa-PROD-2026",
        "Content-Type": "application/json"
    }
    payload = {
        "name": model_name,
        "stream": False
    }
    
    print(f"Triggering pull for model '{model_name}'...")
    try:
        response = requests.post(url, json=payload, headers=headers, verify=False, timeout=120.0)
        print(f"Response Status Code: {response.status_code}")
        print(f"Response: {response.text}")
    except Exception as e:
        print(f"Error pulling model: {e}")

if __name__ == "__main__":
    pull_model("qwen3-embedding:8b")
    pull_model("qwen3.6:35b")
