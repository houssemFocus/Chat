import re

def _format_inline_markdown_old(text: str) -> str:
    """Original implementation with potential bugs."""
    # Bold: **text** or __text__
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)
    # Italic: *text* or _text_
    text = re.sub(r'\*([^*]+?)\*', r'<i>\1</i>', text)
    text = re.sub(r'_([^_]+?)_', r'<i>\1</i>', text)
    # Inline code: `code`
    text = re.sub(r'`([^`]+)`', r'<font name="Courier" size="9" color="#dc2626">\1</font>', text)
    # Links: [text](url) - just show the text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'<u>\1</u>', text)
    return text

def _format_inline_markdown_new(text: str) -> str:
    """Improved implementation that handles nesting safely."""
    # 1. Handle triple symbols first (bold + italic)
    text = re.sub(r'\*\*\*(.+?)\*\*\*', r'<b><i>\1</i></b>', text)
    text = re.sub(r'___(.+?)___', r'<b><i>\1</i></b>', text)
    
    # 2. Handle double symbols (bold)
    # Use a regex that doesn't match across existing tags to be safe
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'__(.+?)__', r'<b>\1</b>', text)
    
    # 3. Handle single symbols (italic)
    text = re.sub(r'\*([^*<>]+?)\*', r'<i>\1</i>', text)
    text = re.sub(r'_([^_<>]+?)_', r'<i>\1</i>', text)
    
    # 4. Inline code: `code`
    text = re.sub(r'`([^`]+)`', r'<font name="Courier" size="9" color="#dc2626">\1</font>', text)
    
    # 5. Links: [text](url) - just show the text
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'<u>\1</u>', text)
    return text

def test_reproduction():
    test_cases = [
        "**Text with * star** and *another*",
        "***bold italic***",
        "**_italic bold_**",
        "***One*** ***Two***",
        "Request ID: *** ***",
        "**_nested_**",
        "**Bold *Italic* Bold**"
    ]
    
    for case in test_cases:
        old = _format_inline_markdown_old(case)
        new = _format_inline_markdown_new(case)
        print(f"Input: {case}")
        print(f"Old:   {old}")
        print(f"New:   {new}")
        print("-" * 20)

if __name__ == "__main__":
    test_reproduction()
