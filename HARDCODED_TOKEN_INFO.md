# Hardcoded Authentication Token

## Overview
This application now uses a **single hardcoded authentication token** for all login operations. This is useful for development and testing purposes.

## The Token
```
nIm_6kbczA-i5o0_0tiUpQLKcqG_1z8tYRf90bGr5nE
```

## How It Works

### Backend (Python)
- Location: `backend/database.py`
- The `generate_auth_token()` function now returns the hardcoded token instead of generating a random one
- Every user login/registration will receive this same token

### Frontend (TypeScript/React)
- Location: `frontend/src/config/auth.ts`
- The hardcoded token is exported as `HARDCODED_AUTH_TOKEN`
- The AuthContext logs the token to the browser console for verification
- When users login/register, the console will show:
  - The token received from the backend
  - The expected hardcoded token
  - Whether they match

## Usage

1. **Start the backend:**
   ```bash
   cd backend
   python3 app.py
   ```

2. **Start the frontend:**
   ```bash
   cd frontend
   npm run dev
   ```

3. **Login with any user:**
   - All users will receive the same hardcoded token
   - Check the browser console to verify the token

4. **Manual API Testing:**
   You can use the hardcoded token directly in API requests:
   ```bash
   curl -H "Authorization: Bearer nIm_6kbczA-i5o0_0tiUpQLKcqG_1z8tYRf90bGr5nE" \
        http://localhost:5000/api/auth/verify
   ```

## Verification

Open the browser console (F12) and you'll see:
- `🔑 Hardcoded Auth Token: nIm_6kbczA-i5o0_0tiUpQLKcqG_1z8tYRf90bGr5nE`
- After login: `✅ Tokens match: true`

## Important Notes

⚠️ **DO NOT USE IN PRODUCTION!**
- This setup is for development/testing only
- In production, you should use randomly generated tokens for security
- To revert to random tokens, uncomment the original implementation in `backend/database.py`

## Files Modified

1. `backend/database.py` - Hardcoded token constant and modified `generate_auth_token()`
2. `frontend/src/config/auth.ts` - Frontend token constant (NEW FILE)
3. `frontend/src/contexts/AuthContext.tsx` - Added token verification logging

