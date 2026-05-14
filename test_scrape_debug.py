import requests
import json

WEBSEARCH_SERVICE_URL = "http://localhost:8001"

def test_scrape(url):
    payload = {
        "url": url,
        "extract_images": False
    }
    try:
        response = requests.post(f"{WEBSEARCH_SERVICE_URL}/scrape", json=payload, timeout=60)
        print(f"Status: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2)}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_scrape("https://tunichnology.com/")
