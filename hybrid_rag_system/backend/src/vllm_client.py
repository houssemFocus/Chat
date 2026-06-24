import os
import openai
from . import config

from typing import AsyncIterator

class VLLMClient:
    """
    Client for interacting with vLLM (using OpenAI-compatible API).
    """
    def __init__(self):
        self.client = openai.AsyncOpenAI(
            api_key=config.VLLM_API_KEY,
            base_url=config.VLLM_API_BASE
        )
        self.model = config.LLM_MODEL

    async def complete(self, prompt: str, system_prompt: str = None, **kwargs) -> str | AsyncIterator[str]:
        """
        Generate a completion for the given prompt.
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            print(f"🚀 CALLING VLLM ({self.model})")
            if kwargs.get("stream", False):
                async def generate_response():
                    stream = await self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        max_tokens=kwargs.get("max_tokens", config.OLLAMA_MAX_NEW_TOKENS),
                        temperature=kwargs.get("temperature", 0.0),
                        stop=kwargs.get("stop", None),
                        stream=True
                    )
                    
                    async for chunk in stream:
                        if chunk.choices[0].delta.content:
                            yield chunk.choices[0].delta.content

                return generate_response()
            else:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=kwargs.get("max_tokens", config.OLLAMA_MAX_NEW_TOKENS),
                    temperature=kwargs.get("temperature", 0.0), # Low temperature for factual RAG
                    stop=kwargs.get("stop", None)
                )
                
                content = response.choices[0].message.content
                print(f"✅ VLLM Logit Response Length: {len(content)}")
                return content.strip()
            
        except Exception as e:
            print(f"❌ Error calling vLLM: {e}")
            raise e
