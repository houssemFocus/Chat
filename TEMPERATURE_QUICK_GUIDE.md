# Temperature Control - Quick Reference Guide

## 🎯 What is Temperature?

Temperature controls how **creative** vs **deterministic** the AI responses are:
- **Lower values (0.1-0.3)**: More focused, predictable, and accurate
- **Higher values (0.7-0.9)**: More creative, diverse, and exploratory

---

## 🎨 Temperature Settings

### 🎯 **0.1 - Precise**
**Best for:**
- Code generation and debugging
- Technical documentation
- Mathematical calculations
- Factual Q&A
- Data analysis

**Example:** "Write a Python function to sort a list"
- Response will be straightforward, standard implementation

---

### 📊 **0.3 - Focused**
**Best for:**
- Business writing
- Summarization
- Translation
- Structured analysis
- Professional emails

**Example:** "Summarize this article"
- Response will be concise and stick to main points

---

### ⚖️ **0.5 - Balanced**
**Best for:**
- General conversation
- Explanations
- Tutorials
- Mixed tasks
- Everyday questions

**Example:** "Explain how photosynthesis works"
- Response will be clear with some variety in phrasing

---

### 🎨 **0.7 - Creative** (Default)
**Best for:**
- Brainstorming
- Content creation
- Conversational chat
- Problem-solving
- Idea generation

**Example:** "Give me ideas for a blog post"
- Response will offer diverse, interesting suggestions

---

### 🚀 **0.9 - Inventive**
**Best for:**
- Creative writing
- Story generation
- Poetry
- Unconventional ideas
- Experimental content

**Example:** "Write a short sci-fi story"
- Response will be highly creative with unexpected elements

---

## 💡 Pro Tips

1. **Start with 0.7** (default) for most tasks
2. **Lower it to 0.1-0.3** when you need precision
3. **Raise it to 0.9** when you want maximum creativity
4. **Experiment!** Try the same prompt at different temperatures
5. **Task-specific**: Switch temperatures based on what you're doing

---

## 🔄 How to Change Temperature

1. Click **Settings** icon (⚙️) in sidebar
2. Find **"Response Creativity"** section
3. Click one of the 5 temperature buttons
4. Click **"Save Settings"**
5. Done! All future messages use the new temperature

---

## 📝 Example Comparison

**Prompt:** "Describe a sunset"

**At 0.1 (Precise):**
> "A sunset is when the sun descends below the horizon, typically displaying orange and red colors due to light scattering."

**At 0.5 (Balanced):**
> "The sunset paints the sky with warm hues of orange, pink, and purple as the sun slowly dips below the horizon, creating a peaceful end to the day."

**At 0.9 (Inventive):**
> "The sky transforms into a canvas of liquid gold and crimson fire, as if the heavens themselves are bleeding beauty across the horizon. Wisps of clouds catch the dying light, becoming ethereal brushstrokes in nature's masterpiece."

---

## ⚙️ Technical Details

- **Range:** 0.0 to 1.0 (we offer 0.1, 0.3, 0.5, 0.7, 0.9)
- **Default:** 0.7 (Creative)
- **Storage:** Saved in browser localStorage
- **Persistence:** Remembered across sessions
- **Scope:** Applies to all chat messages

---

## 🎓 When to Use What

| Task Type | Recommended Temperature |
|-----------|------------------------|
| Code/Programming | 0.1 - 0.3 (Precise/Focused) |
| Technical Writing | 0.3 (Focused) |
| Business Communication | 0.3 - 0.5 (Focused/Balanced) |
| General Chat | 0.5 - 0.7 (Balanced/Creative) |
| Brainstorming | 0.7 (Creative) |
| Creative Writing | 0.7 - 0.9 (Creative/Inventive) |
| Poetry/Art | 0.9 (Inventive) |

---

**Remember:** There's no "wrong" temperature - it's all about what works best for your specific task! 🎯

