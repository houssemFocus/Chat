# Single Prompt System - Changes Summary

## Overview
The application now uses **only one prompt template**: `LIGHTRAG_RESPONSE_TEMPLATE` from `src/prompts.py`.

## Changes Made

### 1. **src/prompts.py** - Simplified
- ✅ Kept only `LIGHTRAG_RESPONSE_TEMPLATE`
- ❌ Removed `RAG_SYSTEM_PROMPT` (old system prompt)
- ❌ Removed `STRICT_RAG_SYSTEM_PROMPT` (alternative prompt)
- ❌ Removed `NO_CONTEXT_RESPONSE` (static fallback message)

### 2. **src/api.py** - Updated Imports and Logic
- ✅ Import changed from:
  ```python
  from .prompts import RAG_SYSTEM_PROMPT, NO_CONTEXT_RESPONSE, LIGHTRAG_RESPONSE_TEMPLATE
  ```
  to:
  ```python
  from .prompts import LIGHTRAG_RESPONSE_TEMPLATE
  ```

- ✅ Removed system prompt override in `wrapped_llm()` function (lines 65-76)
  - Now passes through LightRAG's own system prompts for keyword extraction, etc.
  - Our strict rules are enforced via the template override instead

- ✅ Replaced `NO_CONTEXT_RESPONSE` with inline message (line 528)

### 3. **src/query.py** - Deleted
- ❌ Removed obsolete standalone query script
- This file was not imported anywhere and is no longer needed

### 4. **src/ollama_support.py** - Enhanced Logging
- ✅ Added full prompt logging to `logs/last_ollama_prompt.txt`
- ✅ Added historical logging to `logs/ollama_history.log`
- ✅ Console output now shows retrieved context chunks

## How It Works Now

### Single Source of Truth
The `LIGHTRAG_RESPONSE_TEMPLATE` is used to override LightRAG's internal prompts:

```python
# In src/api.py (lines 36-44)
if hasattr(lp, "PROMPTS"):
    # Hybrid mode uses 'rag_response' which expects 'context_data'
    lp.PROMPTS["rag_response"] = LIGHTRAG_RESPONSE_TEMPLATE
    
    # Naive mode uses 'naive_rag_response' which expects 'content_data'
    lp.PROMPTS["naive_rag_response"] = LIGHTRAG_RESPONSE_TEMPLATE.replace("{context_data}", "{content_data}")
```

### Template Structure
```
---Role---
You are a highly reliable and strict document search agent.

---Rules---
1. 🚫 ABSOLUTE PROHIBITION: No training data or general knowledge
2. 🚫 NO COMPILATION: Don't invent information
3. 🚫 NO FAKE URLS: Never generate links
4. ✅ STRICT ADHERENCE: Say "I don't have enough information" if context is insufficient
5. ✅ CITATIONS: Use [1], [2] format

---Context---
{context_data}

---User Question---
{user_prompt}

---Response---
```

## Verification
✅ Import test passed: `py -c "from src.api import app; print('✅ Import successful!')"`
✅ No more `ImportError: cannot import name 'RAG_SYSTEM_PROMPT'`
✅ Application uses single, consistent prompt across all query modes

## Logging
Every LLM inference now logs to:
- **`logs/last_ollama_prompt.txt`** - Full prompt from the most recent query
- **`logs/ollama_history.log`** - Append-only history of all queries
