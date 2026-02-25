
import requests
import json

def pull_model():
    model_name = "qwen3:0.6b"
    print(f"Attempting to pull model: {model_name}")
    try:
        # Use session with trust_env=False to bypass environment proxies
        with requests.Session() as session:
            session.trust_env = False
            response = session.post('http://172.21.29.2:11434/api/pull', 
                                     json={"name": model_name, "stream": False},
                                     timeout=600) # Long timeout for pull
        if response.status_code == 200:
            print("Pull successful!")
            print(response.json())
        else:
            print(f"Pull failed with status {response.status_code}")
            print(response.text)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    pull_model()
