# Notification System - Quick Reference Guide

## 🚀 Quick Start

### Import the Hook
```typescript
import { useNotification } from '../contexts/NotificationContext';
```

### Use in Component
```typescript
const MyComponent = () => {
  const { confirm, success, error, warning, info } = useNotification();
  
  // Your component logic
};
```

---

## 📋 Confirmation Dialogs

### Basic Confirmation
```typescript
const confirmed = await confirm({
  title: 'Confirm Action',
  message: 'Are you sure you want to proceed?',
});

if (confirmed) {
  // User clicked confirm
}
```

### Full Options
```typescript
const confirmed = await confirm({
  title: 'Delete Item',                    // Dialog title
  message: 'This action cannot be undone', // Dialog message
  confirmText: 'Delete',                   // Confirm button text (default: 'Confirm')
  cancelText: 'Cancel',                    // Cancel button text (default: 'Cancel')
  variant: 'danger',                       // Visual style: 'danger' | 'warning' | 'info'
});
```

### Variants

#### Danger (Red) - For destructive actions
```typescript
await confirm({
  title: 'Delete Account',
  message: 'This will permanently delete your account',
  variant: 'danger',
  confirmText: 'Delete Forever',
});
```

#### Warning (Yellow) - For important actions
```typescript
await confirm({
  title: 'Logout',
  message: 'Are you sure you want to logout?',
  variant: 'warning',
  confirmText: 'Logout',
});
```

#### Info (Blue) - For informational confirmations
```typescript
await confirm({
  title: 'Switch Model',
  message: 'This will change your default AI model',
  variant: 'info',
  confirmText: 'Switch',
});
```

---

## 🔔 Toast Notifications

### Success Toast (Green)
```typescript
success('File uploaded successfully!');
success('Changes saved');
success('Account created');
```

### Error Toast (Red)
```typescript
error('Failed to delete file');
error('Network connection lost');
error('Invalid credentials');
```

### Warning Toast (Yellow)
```typescript
warning('Your session will expire soon');
warning('File size exceeds limit');
warning('Please verify your email');
```

### Info Toast (Blue)
```typescript
info('New update available');
info('Processing your request...');
info('5 new messages');
```

### Generic Toast
```typescript
showToast('Custom message', 'success');
showToast('Another message', 'error');
```

---

## 💡 Common Patterns

### Delete with Confirmation
```typescript
const handleDelete = async (item: Item) => {
  const confirmed = await confirm({
    title: 'Delete Item',
    message: `Are you sure you want to delete "${item.name}"?`,
    confirmText: 'Delete',
    variant: 'danger',
  });
  
  if (!confirmed) return;
  
  try {
    await deleteItem(item.id);
    success('Item deleted successfully');
  } catch (err) {
    error('Failed to delete item');
  }
};
```

### Save with Feedback
```typescript
const handleSave = async () => {
  try {
    await saveData();
    success('Changes saved successfully');
  } catch (err) {
    error('Failed to save changes');
  }
};
```

### Logout with Confirmation
```typescript
const handleLogout = async () => {
  const confirmed = await confirm({
    title: 'Logout',
    message: 'Are you sure you want to logout?',
    variant: 'warning',
  });
  
  if (confirmed) {
    await logout();
  }
};
```

---

## 🎨 Styling

All components use CSS variables from your app theme:
- `--bg-primary` - Background colors
- `--bg-secondary` - Secondary backgrounds
- `--text-primary` - Text colors
- `--text-secondary` - Secondary text

Custom colors for variants:
- **Danger:** `#ef4444` (red)
- **Warning:** `#fbbf24` (yellow)
- **Info:** `#60a5fa` (blue)
- **Success:** `#fbbf24` (yellow/gold)

---

## ⌨️ Keyboard Shortcuts

### Confirmation Dialog
- `ESC` - Cancel/Close dialog
- `Enter` - Confirm action (when focused on confirm button)

---

## 🔧 Advanced Usage

### Multiple Toasts
Toasts automatically stack and manage themselves:
```typescript
success('First action completed');
success('Second action completed');
error('Third action failed');
// All three will display stacked
```

### Conditional Confirmation
```typescript
const handleAction = async (requiresConfirm: boolean) => {
  if (requiresConfirm) {
    const confirmed = await confirm({
      title: 'Confirm',
      message: 'Are you sure?',
    });
    if (!confirmed) return;
  }
  
  // Proceed with action
};
```

---

## 📝 TypeScript Types

```typescript
interface ConfirmOptions {
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  variant?: 'danger' | 'warning' | 'info';
}

type ToastType = 'info' | 'success' | 'warning' | 'error';

interface NotificationContextType {
  showToast: (message: string, type?: ToastType) => void;
  success: (message: string) => void;
  error: (message: string) => void;
  warning: (message: string) => void;
  info: (message: string) => void;
  confirm: (options: ConfirmOptions) => Promise<boolean>;
}
```

---

## ✅ Best Practices

1. **Use appropriate variants:**
   - `danger` for destructive actions (delete, remove, etc.)
   - `warning` for important actions (logout, switch, etc.)
   - `info` for informational confirmations

2. **Keep messages clear and concise:**
   - Good: "Delete this conversation?"
   - Bad: "Are you absolutely certain you want to proceed with deleting this conversation from your history?"

3. **Use toasts for feedback:**
   - Always show success/error feedback after async operations
   - Don't use toasts for confirmations (use confirm dialog instead)

4. **Handle errors gracefully:**
   ```typescript
   try {
     await action();
     success('Success!');
   } catch (err) {
     error(err.message || 'Something went wrong');
   }
   ```

---

## 🚫 Don't Use

Never use these browser-native methods:
- ❌ `alert()` - Use toast notifications instead
- ❌ `confirm()` - Use `confirm()` from useNotification instead
- ❌ `prompt()` - Create a custom modal component

---

## 📚 Examples in Codebase

See these files for real-world examples:
- `frontend/src/components/Sidebar.tsx` - Delete conversation
- `frontend/src/components/ChatContainer.tsx` - Clear chat
- `frontend/src/components/FileManager.tsx` - Delete file + error toasts
- `frontend/src/components/TokenManagement.tsx` - Delete token
- `frontend/src/components/Settings.tsx` - Logout confirmation

