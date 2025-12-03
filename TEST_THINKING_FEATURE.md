# Testing the Thinking Block Feature

## Prerequisites
1. Backend server running (`python backend/app.py`)
2. Frontend dev server running (`npm run dev` in frontend/)
3. A reasoning-capable model available in Ollama (optional, feature gracefully handles models without reasoning)

## Test Cases

### Test 1: Basic Functionality
**Steps:**
1. Open the chat application
2. Send a message to the AI
3. Observe the response

**Expected Result:**
- If the model supports thinking/reasoning, a purple thinking block appears above the response
- The thinking block is initially expanded showing "Thinking..." label
- The thinking content is displayed in monospace font

### Test 2: Toggle Functionality
**Steps:**
1. Wait for a response with thinking content
2. Click on the thinking block header

**Expected Result:**
- Block collapses to show only "Thinking" label with right chevron icon
- Click again to expand back to full content with down chevron icon
- Smooth transition animation

### Test 3: Keyboard Accessibility
**Steps:**
1. Tab to focus the thinking block header
2. Press Enter or Space key

**Expected Result:**
- Block toggles between expanded/collapsed states
- Focus indicator visible
- Same behavior as mouse click

### Test 4: Persistence
**Steps:**
1. Send a message and receive a response with thinking
2. Refresh the page
3. Navigate to the same conversation

**Expected Result:**
- Thinking content is preserved and displayed
- Thinking block appears in expanded state by default

### Test 5: Multiple Messages
**Steps:**
1. Have a conversation with multiple back-and-forth messages
2. Some responses may have thinking, others may not

**Expected Result:**
- Only messages with thinking content show the thinking block
- Each thinking block can be toggled independently
- No thinking blocks appear for user messages

### Test 6: Dark Theme
**Steps:**
1. Switch to dark theme in settings
2. View messages with thinking blocks

**Expected Result:**
- Thinking blocks have appropriate dark theme styling
- Purple accent color is visible and readable
- Good contrast for text content

### Test 7: Long Thinking Content
**Steps:**
1. Send a complex query that generates extensive thinking
2. Observe the thinking block

**Expected Result:**
- Long thinking content is fully displayed when expanded
- Content wraps properly
- Scrolling works if needed
- Collapse functionality helps manage screen space

### Test 8: No Thinking Content
**Steps:**
1. Use a model that doesn't support reasoning
2. Send messages and receive responses

**Expected Result:**
- No thinking blocks appear
- Regular message display works normally
- No errors in console
- Feature gracefully degrades

## Manual Testing Checklist

- [ ] Thinking block appears for reasoning models
- [ ] Initial state is expanded
- [ ] Click toggles between expanded/collapsed
- [ ] Keyboard navigation works (Tab, Enter, Space)
- [ ] Thinking content persists after page refresh
- [ ] Multiple thinking blocks work independently
- [ ] Dark theme styling looks good
- [ ] Long content displays properly
- [ ] No errors for models without reasoning
- [ ] Copy message includes thinking content
- [ ] Save as PDF/DOC includes thinking (if implemented)

## Debugging

### Check Browser Console
Look for these log messages:
- "Thinking chunk: ..." - Backend sending thinking
- "Accumulated thinking: ..." - Frontend receiving thinking
- "Saving completed assistant message to backend..." - Includes thinking field

### Check Network Tab
In the streaming response, look for:
```json
{"thinking": "reasoning text here", "done": false}
{"content": "response text here", "done": false}
```

### Check Database
Query the messages table:
```sql
SELECT id, role, thinking FROM messages WHERE thinking IS NOT NULL;
```

## Known Limitations
1. Thinking blocks always start expanded (no per-message state persistence)
2. Thinking content is plain text (no markdown rendering)
3. Feature requires backend support (models with reasoning capability)

## Troubleshooting

**Issue: No thinking blocks appear**
- Check if model supports reasoning/thinking
- Verify backend has `extract_reasoning=True` enabled
- Check browser console for errors

**Issue: Thinking not persisting**
- Check database has `thinking` column
- Verify backend saves thinking field
- Check network request includes thinking

**Issue: Toggle not working**
- Check browser console for JavaScript errors
- Verify ThinkingBlock component is imported
- Check CSS is loaded properly

