# Thinking Block Feature - Quick Start

## ✅ Fixed Implementation

The thinking block feature is now properly configured to work with reasoning-capable models.

### Key Changes Made

1. **Correct Parameter**: Changed from `extract_reasoning=True` to `reasoning=True`
2. **Correct Extraction**: Now extracts thinking from `chunk.additional_kwargs['reasoning_content']`
3. **Debug Logging**: Added comprehensive logging to track thinking data flow

### How It Works

When you use a reasoning-capable model:

1. **Backend** (`backend/app.py`):
   - Initializes ChatOllama with `reasoning=True`
   - Extracts thinking from `chunk.additional_kwargs['reasoning_content']`
   - Streams thinking as: `{"thinking": "...", "done": false}`
   - Streams content as: `{"content": "...", "done": false}`

2. **Frontend** (`frontend/src/components/ChatContainer.tsx`):
   - Receives and parses both thinking and content chunks
   - Accumulates thinking separately from content
   - Updates message with both fields
   - Saves complete message to backend

3. **UI** (`frontend/src/components/ThinkingBlock.tsx`):
   - Renders thinking in a purple collapsible block
   - Initially expanded with "Thinking..." label
   - Click to collapse to "Thinking" label
   - Keyboard accessible

## Supported Models

The feature works with models that support reasoning/thinking:

### Recommended Models

1. **DeepSeek R1** - `deepseek-r1:8b`, `deepseek-r1:14b`, `deepseek-r1:32b`
2. **Qwen 2.5** - Models with reasoning capabilities
3. **Other Thinking Models** - Check https://ollama.com/search?c=thinking

### How to Install a Reasoning Model

```bash
# Install DeepSeek R1 (8B version)
ollama pull deepseek-r1:8b

# Or install a larger version
ollama pull deepseek-r1:14b
ollama pull deepseek-r1:32b
```

## Testing the Feature

### 1. Start the Application

**Terminal 1 - Backend:**
```bash
python backend/app.py
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

### 2. Select a Reasoning Model

In the chat interface:
1. Click the settings/model selector
2. Choose a reasoning model (e.g., `deepseek-r1:8b`)

### 3. Send a Test Message

Try a question that benefits from reasoning:
- "How many 'r' letters are in the word 'strawberry'?"
- "Explain step-by-step how to solve 2x + 5 = 15"
- "What's the best approach to learn a new programming language?"

### 4. Observe the Thinking Block

You should see:
1. A purple "Thinking..." block appears above the response
2. The thinking content shows the model's reasoning process
3. Click the header to collapse/expand
4. The main response appears below the thinking block

## Debug Logs to Check

### Backend Terminal

Look for these messages:
```
=== DEBUG: Starting to stream response ===
DEBUG: Model: deepseek-r1:8b, Reasoning enabled: True

=== DEBUG: Chunk 1 ===
DEBUG: additional_kwargs found: {'reasoning_content': '...'}
✓ DEBUG: Found reasoning_content: '...'
```

### Browser Console

Look for these messages:
```
=== DEBUG: Parsed data === {thinking: "...", done: false}
DEBUG: Has thinking? true Value: ...
✓ DEBUG: Received thinking chunk: ...
✓ DEBUG: Accumulated thinking so far: ...

=== DEBUG: ChatMessage render for assistant ===
DEBUG: message.thinking: ...
✓ DEBUG: Rendering ThinkingBlock

=== DEBUG: ThinkingBlock render ===
✓ DEBUG: ThinkingBlock rendering with content
```

## Troubleshooting

### Issue: No thinking blocks appear

**Check 1: Model supports reasoning**
```bash
# Verify you're using a reasoning model
ollama list | grep -i "deepseek\|qwen\|thinking"
```

**Check 2: Backend logs**
- Look for: `✓ DEBUG: Found reasoning_content`
- If you see: `DEBUG: No 'reasoning_content' in additional_kwargs`
  → Model doesn't support reasoning or reasoning not enabled

**Check 3: Frontend logs**
- Look for: `DEBUG: Has thinking? true`
- If you see: `DEBUG: Has thinking? false`
  → Thinking not being sent from backend

**Check 4: CSS loaded**
- Open browser DevTools → Elements
- Search for `.thinking-block` styles
- If not found → CSS not loaded, refresh page

### Issue: Model doesn't support reasoning

If your current model doesn't support reasoning:

1. Install a reasoning model:
   ```bash
   ollama pull deepseek-r1:8b
   ```

2. Select it in the chat interface

3. Send a message

4. Thinking blocks should now appear

## What You Should See

### Expanded State (Default)
```
┌─────────────────────────────────────┐
│ 🧠 Thinking...                    ▼ │
├─────────────────────────────────────┤
│ Let me break this down step by     │
│ step. First, I need to count each  │
│ letter in "strawberry"...          │
└─────────────────────────────────────┘

The word "strawberry" contains 3 'r' letters.
```

### Collapsed State
```
┌─────────────────────────────────────┐
│ 🧠 Thinking                       ▶ │
└─────────────────────────────────────┘

The word "strawberry" contains 3 'r' letters.
```

## Next Steps

1. ✅ Feature is fully implemented with debug logging
2. ✅ Install a reasoning model (e.g., `deepseek-r1:8b`)
3. ✅ Test with the model and check debug logs
4. ✅ Share the debug output if you need help

The comprehensive debug logging will show you exactly where the thinking data flows through the system!

