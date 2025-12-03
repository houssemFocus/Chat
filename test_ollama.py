#!/usr/bin/env python3
"""
Test script to verify Ollama is working
"""
import ollama
import sys

def test_ollama():
    print("=" * 60)
    print("Testing Ollama Connection")
    print("=" * 60)
    
    try:
        # Test 1: List models
        print("\n1. Testing model list...")
        client = ollama.Client()
        models = client.list()
        print(f"✅ Found {len(models.get('models', []))} models")
        for model in models.get('models', [])[:3]:
            print(f"   - {model['name']}")
        
        # Test 2: Simple chat
        print("\n2. Testing chat with gemma3:1b...")
        response = client.chat(
            model='gemma3:1b',
            messages=[{'role': 'user', 'content': 'Say "Hello World"'}],
            stream=False,
        )
        print(f"✅ Response: {response['message']['content']}")
        
        print("\n" + "=" * 60)
        print("✅ All tests passed! Ollama is working correctly.")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        print("\n" + "=" * 60)
        print("❌ Ollama is not working properly")
        print("=" * 60)
        print("\nTroubleshooting steps:")
        print("1. Restart Ollama: sudo systemctl restart ollama")
        print("2. Check Ollama status: ollama ps")
        print("3. Try running: ollama run gemma3:1b")
        return False

if __name__ == '__main__':
    success = test_ollama()
    sys.exit(0 if success else 1)

