import os
import sys
from openai import OpenAI
import httpx
from llm_config import get_llmverse_base_url, get_llmverse_api_key, get_llmverse_verify_ssl, get_default_model

base_url = get_llmverse_base_url()
api_key = get_llmverse_api_key()
verify_ssl = get_llmverse_verify_ssl()
model = get_default_model()

print(f"URL: {base_url}")
print(f"Model: {model}")

client = OpenAI(
    base_url=f"{base_url}/v1",
    api_key=api_key,
    http_client=httpx.Client(verify=verify_ssl)
)

try:
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "hello " * 40000}],
        max_tokens=10
    )
    print("Success?")
except Exception as e:
    print("ERROR CAUGHT:")
    print(repr(e))
    print(str(e))
