# Temperature Control Feature

## Overview
Added user-configurable temperature settings to control the creativity and randomness of AI responses.

## Temperature Options

| Temperature | Name | Description |
|------------|------|-------------|
| **0.1** | **Precise** | Most deterministic and focused responses - ideal for factual, technical, or code-related queries |
| **0.3** | **Focused** | Focused and accurate responses - good for analytical tasks |
| **0.5** | **Balanced** | Balanced between accuracy and creativity - versatile for most tasks |
| **0.7** | **Creative** (Default) | Creative and varied responses - good for brainstorming and general conversation |
| **0.9** | **Inventive** | Most creative and diverse responses - best for creative writing and exploration |

## Changes Made

### 1. **Frontend Type Definitions** (`frontend/src/types/index.ts`)
- Added `temperature?: number` to the `Settings` interface

### 2. **Frontend Context** (`frontend/src/contexts/ChatContext.tsx`)
- Updated `DEFAULT_SETTINGS` to include `temperature: 0.7` (Creative - default)
- Temperature is automatically saved to localStorage with other settings

### 3. **Frontend Settings UI** (`frontend/src/components/Settings.tsx`)
- Added new "Response Creativity" section with 5 temperature buttons
- Each button shows the numeric value and descriptive label
- Active temperature is highlighted with gradient background
- Includes helpful tooltip descriptions for each option

### 4. **Frontend Chat Container** (`frontend/src/components/ChatContainer.tsx`)
- Updated API call to include `temperature: settings.temperature ?? 0.7`
- Temperature is sent with every chat request

### 5. **Backend API** (`backend/app.py`)
- Updated `/api/chat` endpoint to accept `temperature` parameter
- Updated `/api/chat/stream` endpoint to accept `temperature` parameter
- Both endpoints default to `0.7` if not provided
- Temperature is passed to `ChatOllama` initialization

### 6. **CSS Styling** (`frontend/src/styles/App.css`)
- Added `.temperature-options` container styling
- Added `.temperature-button` with hover effects and animations
- Added `.temp-value` and `.temp-label` styling
- Active state uses gradient background matching theme toggle buttons

## User Experience

1. **Access Settings**: Click the settings icon in the sidebar
2. **Select Temperature**: In the "Response Creativity" section, click one of the 5 temperature options
3. **Save**: Click "Save Settings" button
4. **Use**: All subsequent chat messages will use the selected temperature

## Technical Details

- **Default Value**: 0.7 (Creative)
- **Storage**: Saved in localStorage as part of settings
- **Persistence**: Temperature persists across sessions
- **Backward Compatibility**: Existing users without temperature setting will default to 0.7
- **API**: Temperature is sent with every chat request and used by LangChain's ChatOllama

## Benefits

✅ **User Control**: Users can adjust response style based on their needs  
✅ **Task-Specific**: Different temperatures for different use cases  
✅ **Intuitive UI**: Clear labels make it easy to understand each option  
✅ **Visual Feedback**: Active state clearly shows current selection  
✅ **Persistent**: Settings are saved and remembered  

## Testing

To test the feature:
1. Open Settings
2. Try different temperature values
3. Send the same prompt with different temperatures
4. Observe how responses vary in creativity and determinism

**Example Test Prompt**: "Write a short story about a robot"
- At 0.1: Very straightforward, predictable story
- At 0.9: More creative, unexpected plot elements

