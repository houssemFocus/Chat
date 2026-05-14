
import requests
import json

def list_models():
    try:
        # Use session with trust_env=False to bypass environment proxies
        with requests.Session() as session:
            session.trust_env = False
            response = session.get('http://localhost:11434/api/tags')
        models = response.json()['models']
        for model in models:
            print(f"Model: {model['name']}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    list_models()
