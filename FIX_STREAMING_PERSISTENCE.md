# Fix: Streaming Message Persistence - UNIQUE Constraint Error

## Problem
When assistant messages were streamed, the system was trying to save the message to the database on **every chunk update**, causing:
- `UNIQUE constraint failed: messages.id` error
- Only the first chunk was being saved
- Multiple failed save attempts for the same message ID

## Root Cause
The `updateMessageById()` function was calling `saveMessageToBackend()` on every chunk:
```typescript
// ❌ WRONG: Saves on every chunk update
if (authToken && messageFound && messageFound.role === 'assistant' && content.length > 0) {
  const updatedMessage = { ...messageFound, content };
  saveMessageToBackend(prev.id, updatedMessage);  // Called 50+ times!
}
```

This caused 50+ INSERT attempts with the same message ID, violating the UNIQUE constraint.

## Solution
**Save only ONCE after streaming is complete**, not on every chunk:

### 1. Removed Backend Save from `updateMessageById()`
- `updateMessageById()` now only updates UI state
- No backend calls during streaming
- Prevents UNIQUE constraint errors

### 2. Added `saveCompletedMessage()` Function
New function that saves the complete message once:
```typescript
const saveCompletedMessage = async (conversationId: string, message: Message) => {
  if (!authToken) return;
  
  try {
    await fetch(`/api/conversations/${conversationId}/messages`, {
      method: 'POST',
      headers: getAuthHeaders(authToken),
      body: JSON.stringify({
        id: message.id,
        role: message.role,
        content: message.content,
        timestamp: message.timestamp,
        displayContent: message.displayContent,
        attachments: message.attachments || [],
      }),
    });
    console.log('Message saved to backend:', message.id);
  } catch (error) {
    console.error('Error saving message to backend:', error);
  }
};
```

### 3. Updated ChatContainer Streaming Logic
After streaming completes, save the full message once:
```typescript
// Save the complete assistant message to backend ONCE after streaming is done
if (currentConversation && accumulatedContent.length > 0) {
  const completedMessage: Message = {
    id: assistantMessageId,
    role: 'assistant',
    content: accumulatedContent,
    timestamp: Date.now(),
  };
  console.log('Saving completed assistant message to backend...');
  await saveCompletedMessage(currentConversation.id, completedMessage);
}
```

## Files Modified
1. `frontend/src/contexts/ChatContext.tsx`
   - Removed backend save from `updateMessageById()`
   - Added `saveCompletedMessage()` function
   - Updated ChatContextType interface
   - Updated provider value

2. `frontend/src/components/ChatContainer.tsx`
   - Added `useAuth` import
   - Added `saveCompletedMessage` to useChat hook
   - Updated streaming logic to save after completion

## Message Flow (Fixed)
1. User sends message
2. Both messages added to state
3. User message saved to backend immediately
4. Assistant message added with empty content
5. Stream starts receiving chunks
6. Each chunk updates UI state only (no backend call)
7. Stream completes
8. Complete message saved to backend ONCE
9. Page refresh loads all messages

## Benefits
✅ No UNIQUE constraint errors
✅ Full response saved (not just first chunk)
✅ Single database write per message
✅ Better performance (fewer API calls)
✅ Cleaner code flow

