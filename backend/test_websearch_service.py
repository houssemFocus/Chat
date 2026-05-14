"""
Test script to verify WebSearch service connectivity and functionality.
Run this from the backend container or locally if ports are exposed.
"""

import requests
import os
import sys

# Configuration
WEBSEARCH_URL = os.environ.get("WEBSEARCH_SERVICE_URL", "http://websearch:8001")

def test_health():
    print(f"Testing Health Check at {WEBSEARCH_URL}/health...")
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.get(f"{WEBSEARCH_URL}/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ Health Check Passed: {response.json()}")
            return True
        else:
            print(f"❌ Health Check Failed: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Health Check Error: {e}")
        return False

def test_search():
    print(f"\nTesting Standard Search at {WEBSEARCH_URL}/search...")
    try:
        payload = {
            "query": "latest AI news",
            "max_results": 1
        }
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(f"{WEBSEARCH_URL}/search", json=payload, timeout=30)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print(f"✅ Search Passed. Found {data.get('count')} results.")
                if data.get('results'):
                    print(f"   Sample: {data['results'][0]['title']}")
                return True
            else:
                print(f"❌ Search Failed (Logic): {data.get('error')}")
                return False
        else:
            print(f"❌ Search Failed (HTTP): {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Search Error: {e}")
        return False

def test_rag_search():
    print(f"\nTesting RAG Search at {WEBSEARCH_URL}/search/rag...")
    try:
        payload = {
            "query": "what is agentic coding?",
            "max_results": 1,
            "top_k": 1
        }
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(f"{WEBSEARCH_URL}/search/rag", json=payload, timeout=60)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print(f"✅ RAG Search Passed. Processed {data.get('total_chunks_processed')} chunks.")
                if data.get('chunks'):
                    print(f"   Sample Chunk: {data['chunks'][0]['content'][:100]}...")
                return True
            else:
                print(f"❌ RAG Search Failed (Logic): {data.get('error')}")
                return False
        else:
            print(f"❌ RAG Search Failed (HTTP): {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ RAG Search Error: {e}")
        return False

def test_scrape():
    print(f"\nTesting Scrape at {WEBSEARCH_URL}/scrape...")
    try:
        # User requested to verify with a simple URL
        url_to_scrape = "https://example.com"
        payload = {
            "url": url_to_scrape,
            "extract_images": False
        }
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(f"{WEBSEARCH_URL}/scrape", json=payload, timeout=60)
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print(f"✅ Scrape Passed. Title: {data.get('title')}")
                print(f"   Content Length: {data.get('content_length')}")
                return True
            else:
                print(f"❌ Scrape Failed (Logic): {data.get('error')}")
                return False
        else:
            print(f"❌ Scrape Failed (HTTP): {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ Scrape Error: {e}")
        return False

if __name__ == "__main__":
    print(f"🔍 Starting WebSearch Service Verification")
    print(f"Target URL: {WEBSEARCH_URL}")
    print("--------------------------------------------------")
    
    health_ok = test_health()
    if not health_ok:
        print("\n⚠️  Health check failed. Aborting further tests.")
        sys.exit(1)
        
    search_ok = test_search()
    rag_ok = test_rag_search()
    scrape_ok = test_scrape()
    
    print("\n--------------------------------------------------")
    if health_ok and search_ok and rag_ok and scrape_ok:
        print("🎉 All tests passed! WebSearch service is operational.")
        sys.exit(0)
    else:
        print("⚠️  Some tests failed. Check logs above.")
        sys.exit(1)
