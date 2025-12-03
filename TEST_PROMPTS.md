# Test Prompts for Response Rendering

Use these prompts to test all the rendering improvements:

## 1. Test Headings & Typography
```
Explain the concept of REST APIs with the following structure:

# REST API Overview

REST (Representational State Transfer) is an architectural style for designing networked applications.

## Key Principles

REST is based on several key principles that make it scalable and maintainable.

### Statelessness

Each request from client to server must contain all information needed.

### Client-Server Architecture

The client and server are separated, allowing independent evolution.

#### Benefits
- Improved scalability
- Better maintainability
```

## 2. Test Code Blocks
```
Write a Python function that demonstrates error handling:

```python
def divide_numbers(a, b):
    """
    Divide two numbers with proper error handling.
    
    Args:
        a (float): The numerator
        b (float): The denominator
    
    Returns:
        float: The result of division
    
    Raises:
        ValueError: If b is zero
    """
    if b == 0:
        raise ValueError("Cannot divide by zero")
    
    result = a / b
    return result

# Example usage
try:
    result = divide_numbers(10, 2)
    print(f"Result: {result}")
except ValueError as e:
    print(f"Error: {e}")
```
```

## 3. Test Lists
```
Give me a comprehensive list of JavaScript best practices:

1. **Use const and let** instead of var
   - const for values that won't change
   - let for values that will change

2. **Write meaningful variable names**
   - Use camelCase for variables
   - Use PascalCase for classes
   - Use UPPER_CASE for constants

3. **Handle errors properly**
   - Use try-catch blocks
   - Provide meaningful error messages
   - Log errors appropriately

4. **Keep functions small and focused**
   - Single responsibility principle
   - Easy to test
   - Better maintainability
```

## 4. Test Tables
```
Create a comparison table of popular programming languages:

| Language   | Type       | Use Case           | Performance | Learning Curve |
|------------|------------|-------------------|-------------|----------------|
| Python     | Interpreted| Data Science, Web | Medium      | Easy           |
| JavaScript | Interpreted| Web Development   | Medium      | Easy           |
| Java       | Compiled   | Enterprise Apps   | High        | Medium         |
| C++        | Compiled   | System Programming| Very High   | Hard           |
| Go         | Compiled   | Cloud Services    | High        | Medium         |
| Rust       | Compiled   | System Programming| Very High   | Hard           |
```

## 5. Test Blockquotes
```
Share a famous quote about programming:

> "Any fool can write code that a computer can understand. Good programmers write code that humans can understand."
> 
> — Martin Fowler

This emphasizes the importance of code readability.
```

## 6. Test Links
```
Here are some useful resources for learning web development:

- [MDN Web Docs](https://developer.mozilla.org/) - Comprehensive web documentation
- [React Documentation](https://react.dev/) - Official React guide
- [TypeScript Handbook](https://www.typescriptlang.org/docs/) - Learn TypeScript
- [CSS Tricks](https://css-tricks.com/) - CSS tips and tricks
```

## 7. Test Inline Code
```
To install the package, run `npm install react` in your terminal. Then import it using `import React from 'react'`. You can also use `yarn add react` if you prefer Yarn.
```

## 8. Test Mixed Content
```
# Building a REST API with Express

Here's a complete guide to building a REST API.

## Setup

First, install the required packages:

```bash
npm install express body-parser cors
```

## Basic Server

Create a simple Express server:

```javascript
const express = require('express');
const bodyParser = require('body-parser');
const cors = require('cors');

const app = express();
const PORT = 3000;

// Middleware
app.use(cors());
app.use(bodyParser.json());

// Routes
app.get('/api/users', (req, res) => {
  res.json({ users: [] });
});

app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
});
```

## HTTP Methods

| Method | Purpose        | Example          |
|--------|---------------|------------------|
| GET    | Retrieve data | `/api/users`     |
| POST   | Create data   | `/api/users`     |
| PUT    | Update data   | `/api/users/:id` |
| DELETE | Delete data   | `/api/users/:id` |

### Best Practices

1. Use proper HTTP status codes
2. Implement error handling
3. Validate input data
4. Use middleware for common tasks

> **Note**: Always validate and sanitize user input to prevent security vulnerabilities.

For more information, visit the [Express documentation](https://expressjs.com/).
```

## Expected Results

After testing these prompts, you should see:

✅ **Headings** with proper hierarchy and borders
✅ **Code blocks** with language indicators and copy buttons
✅ **Line numbers** on longer code blocks
✅ **Lists** with proper spacing and indentation
✅ **Tables** with hover effects and proper styling
✅ **Blockquotes** with accent borders and backgrounds
✅ **Links** that open in new tabs with hover effects
✅ **Inline code** with colored text and backgrounds
✅ **Mixed content** rendering beautifully together
✅ **Smooth animations** during streaming
✅ **Emoji indicators** for user/assistant roles
✅ **Card-like appearance** for assistant messages

