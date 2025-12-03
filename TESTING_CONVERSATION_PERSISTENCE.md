# Testing Conversation Persistence

## Prerequisites
- Backend running: `cd backend && python3 app.py`
- Frontend running: `cd frontend && npm run dev`
- Browser DevTools open (F12)

## Test 1: Basic Message Persistence

### Steps:
1. Open http://localhost:5173
2. Login with your credentials
3. Create a new conversation
4. Send a message: "Hello, how are you?"
5. Wait for assistant response
6. **Refresh the page (F5)**
7. Click on the conversation in the sidebar

### Expected Result:
✅ Both your message and the assistant's response are visible
✅ Messages appear in correct order
✅ No console errors

### Console Check:
Look for these logs:
```
addMessages called with 2 messages
Updated conversation, message count: 2
updateMessageById called: [message_id] content length: [length]
```

## Test 2: Multiple Exchanges

### Steps:
1. Send 3-4 messages with responses
2. Refresh the page
3. Verify all messages are preserved

### Expected Result:
✅ All messages and responses are saved
✅ Conversation history is complete

## Test 3: File Attachments

### Steps:
1. Send a message with a file attachment
2. Wait for response
3. Refresh the page
4. Verify file attachment is still visible

### Expected Result:
✅ File attachment displays with filename
✅ File size is shown
✅ Image attachments display as thumbnails

## Test 4: Conversation Switching

### Steps:
1. Create Conversation A with messages
2. Create Conversation B with messages
3. Switch between them
4. Refresh the page
5. Verify each conversation has correct messages

### Expected Result:
✅ Each conversation maintains its own message history
✅ No message mixing between conversations

## Test 5: Database Verification

### Steps:
1. Send a message and get a response
2. Open terminal and run:
```bash
cd backend
sqlite3 chatapp.db "SELECT role, content FROM messages ORDER BY timestamp DESC LIMIT 5;"
```

### Expected Result:
```
assistant|[response text]
user|[your message]
```

## Debugging

### If messages don't persist:

1. **Check browser console (F12)**
   - Look for errors in red
   - Check Network tab for failed API calls

2. **Check backend logs**
   - Look for "Error saving message"
   - Verify `/api/conversations/{id}/messages` POST requests

3. **Check database**
   ```bash
   sqlite3 backend/chatapp.db ".schema messages"
   sqlite3 backend/chatapp.db "SELECT COUNT(*) FROM messages;"
   ```

4. **Check auth token**
   - Verify token is being sent in Authorization header
   - Check if token is valid

## Performance Notes
- Messages are saved asynchronously (non-blocking)
- Streaming updates happen in real-time
- Database queries are optimized with proper indexing

## Success Indicators
✅ Messages persist after page refresh
✅ Both user and assistant messages are saved
✅ File attachments are preserved
✅ Conversation history loads correctly
✅ No console errors

