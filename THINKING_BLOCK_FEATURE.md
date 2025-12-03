# Collapsible Thinking Block Feature

## Overview
This feature adds a collapsible "thinking" section to the chat interface that displays the AI's reasoning process. The thinking content is shown in an expanded state initially and can be toggled to save screen space.

## Features

### 1. **Initial State**
- When the AI starts responding, thinking output is displayed in an **expanded/visible state**
- Shows full thinking text with label "Thinking..."
- Purple-themed styling to distinguish from regular content

### 2. **Toggle Behavior**
- **Expanded**: Shows full thinking text with "Thinking..." label
- **Collapsed**: Shows compact "Thinking" label with chevron icon
- Click anywhere on the header to toggle states
- Keyboard accessible (Enter/Space keys)

### 3. **Visual Design**
- Purple accent color (rgba(139, 92, 246, ...)) for thinking blocks
- Brain icon to indicate reasoning content
- Smooth animations for expand/collapse
- Monospace font for thinking content
- Dark theme support

## Implementation Details

### Frontend Changes

#### 1. **Type Definitions** (`frontend/src/types/index.ts`)
Added optional `thinking` field to Message interface:
```typescript
export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
  attachments?: FileAttachment[];
  displayContent?: string;
  thinking?: string; // AI's reasoning/thinking process
}
```

#### 2. **ThinkingBlock Component** (`frontend/src/components/ThinkingBlock.tsx`)
New component that handles the collapsible thinking display:
- State management for expanded/collapsed
- Accessibility features (keyboard navigation, ARIA)
- Conditional rendering based on thinking content
- Icons: Brain, ChevronDown, ChevronRight

#### 3. **ChatMessage Integration** (`frontend/src/components/ChatMessage.tsx`)
- Imports ThinkingBlock component
- Renders thinking block before main message content
- Only shows for assistant messages with thinking content

#### 4. **ChatContainer Streaming** (`frontend/src/components/ChatContainer.tsx`)
- Tracks `accumulatedThinking` separately from content
- Handles `parsed.thinking` chunks from backend
- Updates message with both content and thinking
- Saves thinking to backend after streaming completes

#### 5. **ChatContext Updates** (`frontend/src/contexts/ChatContext.tsx`)
- Updated `updateMessageById` signature to accept object with `content` and `thinking`
- Updated `saveCompletedMessage` to include thinking field
- Maintains backward compatibility

#### 6. **Styling** (`frontend/src/styles/App.css`)
Added comprehensive styles for thinking blocks:
- `.thinking-block`: Container with purple border
- `.thinking-header`: Clickable header with hover effects
- `.thinking-content`: Content area with monospace font
- Dark theme variants

### Backend Changes

#### 1. **Database Schema** (`backend/database.py`)
- Added `thinking TEXT` column to messages table
- Migration to add column to existing databases
- Updated `save_message()` to accept thinking parameter
- Updated `get_conversation()` to retrieve thinking field

#### 2. **Streaming API** (`backend/app.py`)
- Enabled `reasoning=True` in ChatOllama initialization
- Extracts thinking from `chunk.additional_kwargs['reasoning_content']`
- Sends thinking chunks as `{'thinking': text, 'done': False}`
- Sends content chunks as `{'content': text, 'done': False}`
- Updated save_message endpoint to handle thinking field

## Usage

### For Users
1. When chatting with reasoning-capable models, thinking blocks appear automatically
2. Click the thinking header to collapse/expand
3. Collapsed state shows minimal "Thinking" label
4. Expanded state shows full reasoning process

### For Developers
The feature works automatically with models that support reasoning/thinking:
- Models with extended thinking capabilities (e.g., deepseek-r1, qwen2.5)
- Models tagged with "thinking" on Ollama: https://ollama.com/search?c=thinking
- LangChain's ChatOllama with `reasoning=True`
- Thinking content is extracted from `additional_kwargs['reasoning_content']`

## Data Flow

1. **Backend**: Model generates thinking + content
2. **Backend**: Streams thinking chunks as `{thinking: "...", done: false}`
3. **Backend**: Streams content chunks as `{content: "...", done: false}`
4. **Frontend**: Accumulates thinking and content separately
5. **Frontend**: Updates UI with both fields
6. **Frontend**: Saves complete message (with thinking) after streaming
7. **Database**: Stores thinking in messages table
8. **Frontend**: Loads thinking when retrieving conversations

## Browser Compatibility
- Modern browsers with ES6+ support
- Keyboard navigation support
- Screen reader compatible (ARIA labels)

## Performance
- Minimal overhead (single state variable per message)
- Efficient rendering (conditional display)
- No impact on messages without thinking

## Future Enhancements
- Syntax highlighting for thinking content
- Copy thinking content separately
- Export thinking in PDF/DOC formats
- Configurable default state (expanded/collapsed)
- Per-message collapse state persistence

