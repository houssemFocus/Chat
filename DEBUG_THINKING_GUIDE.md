# Debug Guide for Thinking Block Feature

## How to Debug

### 1. Start the Application

**Backend:**
```bash
cd /home/houssem/Bureau/caddy/Chatapp\ \(copy\)
python backend/app.py
```

**Frontend:**
```bash
cd /home/houssem/Bureau/caddy/Chatapp\ \(copy\)/frontend
npm run dev
```

### 2. Open Browser Console

1. Open the application in your browser
2. Open Developer Tools (F12)
3. Go to the Console tab
4. Send a message to the AI

### 3. What to Look For

#### Backend Logs (Terminal running `python backend/app.py`)

Look for these debug messages:

```
=== DEBUG: Starting to stream response ===

=== DEBUG: Chunk 1 ===
Chunk type: <class 'langchain_core.messages.ai.AIMessageChunk'>
Chunk attributes: [...]
Chunk dict: {...}
DEBUG: response_metadata found: {...}
DEBUG: Content type: <class 'str'>
DEBUG: Regular string content: 'Hello...'
```

**Key things to check:**
- ✓ Does `response_metadata` exist?
- ✓ Does it contain a `reasoning` key?
- ✓ Is `chunk.content` a list or string?
- ✓ If list, what are the item types?

#### Frontend Logs (Browser Console)

Look for these debug messages:

```
=== DEBUG: Parsed data === {content: "Hello", done: false}
DEBUG: Has thinking? false Value: undefined
DEBUG: Has content? true Value: Hello
```

**Key things to check:**
- ✓ Is `thinking` field present in parsed data?
- ✓ What is the value of `thinking`?
- ✓ Is thinking being accumulated?

```
✓ DEBUG: Received thinking chunk: This is my reasoning...
✓ DEBUG: Accumulated thinking so far: This is my reasoning...
✓ DEBUG: Updated message with thinking
```

**ChatMessage component:**
```
=== DEBUG: ChatMessage render for assistant ===
DEBUG: message.thinking: This is my reasoning...
DEBUG: Has thinking? true
✓ DEBUG: Rendering ThinkingBlock
```

**ThinkingBlock component:**
```
=== DEBUG: ThinkingBlock render ===
DEBUG: thinking prop: This is my reasoning...
DEBUG: thinking length: 25
DEBUG: thinking trimmed length: 25
✓ DEBUG: ThinkingBlock rendering with content
```

### 4. Common Issues and Solutions

#### Issue 1: No thinking in backend chunks

**Symptoms:**
- Backend logs show: `DEBUG: No 'reasoning_content' in additional_kwargs`
- Or: `DEBUG: No additional_kwargs in chunk`

**Cause:** Model doesn't support reasoning/thinking extraction

**Solution:**
- The model you're using may not support extended thinking
- Try with a reasoning-capable model (e.g., deepseek-r1, qwen2.5, or models tagged with "thinking" on Ollama)
- Check available reasoning models at: https://ollama.com/search?c=thinking
- Or manually add test thinking data (see Test Script below)

#### Issue 2: Thinking not reaching frontend

**Symptoms:**
- Backend shows thinking chunks being sent
- Frontend shows: `DEBUG: Has thinking? false`

**Cause:** Data format mismatch or streaming issue

**Solution:**
- Check backend is sending: `{"thinking": "...", "done": false}`
- Check frontend is parsing JSON correctly
- Look for network errors in Network tab

#### Issue 3: ThinkingBlock not rendering

**Symptoms:**
- Frontend receives thinking
- ChatMessage logs show `message.thinking` has value
- But ThinkingBlock doesn't appear

**Cause:** CSS not loaded or component issue

**Solution:**
- Check browser console for React errors
- Verify CSS is loaded (check Elements tab)
- Check if `thinking.trim().length === 0`

### 5. Manual Test with Hardcoded Thinking

To test the UI without relying on model support, you can temporarily hardcode thinking data:

**In `backend/app.py`, add after line 577:**

```python
# TEMPORARY TEST: Send fake thinking data
if chunk_count == 1:
    test_thinking = "This is a test thinking block. I'm analyzing the user's question and considering multiple approaches to provide the best answer."
    print(f"✓ DEBUG: Sending test thinking: {test_thinking}")
    data = json.dumps({'thinking': test_thinking, 'done': False})
    yield f"data: {data}\n\n"
```

This will send thinking data on the first chunk, allowing you to test the entire pipeline.

### 6. Check Database

After sending a message, check if thinking is saved:

```bash
sqlite3 backend/chat.db
```

```sql
SELECT id, role, substr(content, 1, 50) as content, substr(thinking, 1, 50) as thinking 
FROM messages 
WHERE role = 'assistant' 
ORDER BY timestamp DESC 
LIMIT 5;
```

### 7. Network Tab Inspection

1. Open Developer Tools → Network tab
2. Filter by "stream"
3. Click on the `/api/chat/stream` request
4. Look at the Response tab
5. You should see lines like:
   ```
   data: {"thinking": "...", "done": false}
   data: {"content": "...", "done": false}
   ```

## Expected Flow

1. ✓ Backend receives chat request
2. ✓ Backend initializes ChatOllama with `extract_reasoning=True`
3. ✓ Backend streams chunks, checking for thinking in:
   - `chunk.response_metadata.reasoning`
   - `chunk.content` (if list with type='thinking')
4. ✓ Backend sends: `{"thinking": "...", "done": false}`
5. ✓ Frontend receives and parses JSON
6. ✓ Frontend accumulates thinking
7. ✓ Frontend updates message with thinking
8. ✓ ChatMessage passes thinking to ThinkingBlock
9. ✓ ThinkingBlock renders with purple styling
10. ✓ User can click to toggle expand/collapse

## Quick Checklist

- [ ] Backend server running
- [ ] Frontend dev server running
- [ ] Browser console open
- [ ] Backend terminal visible
- [ ] Sent a test message
- [ ] Checked backend logs for chunk structure
- [ ] Checked frontend logs for parsed data
- [ ] Checked if ThinkingBlock component renders
- [ ] Verified CSS is loaded
- [ ] Checked database for saved thinking

