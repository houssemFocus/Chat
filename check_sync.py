#!/usr/bin/env python3
"""
Check if frontend and backend are synchronized.
This verifies that both are using the same hardcoded token.
"""

import os
import re

print("=" * 80)
print("🔍 FRONTEND-BACKEND SYNCHRONIZATION CHECK")
print("=" * 80)
print()

# Check backend token
backend_file = "backend/database.py"
frontend_file = "frontend/src/config/auth.ts"

print("1️⃣  Checking backend token...")
with open(backend_file, 'r') as f:
    backend_content = f.read()
    backend_match = re.search(r'HARDCODED_AUTH_TOKEN\s*=\s*["\']([^"\']+)["\']', backend_content)
    
    if backend_match:
        backend_token = backend_match.group(1)
        print(f"   ✅ Found in {backend_file}")
        print(f"   Token: {backend_token[:30]}...")
    else:
        print(f"   ❌ Token not found in {backend_file}")
        exit(1)

print()

print("2️⃣  Checking frontend token...")
with open(frontend_file, 'r') as f:
    frontend_content = f.read()
    frontend_match = re.search(r'HARDCODED_AUTH_TOKEN\s*=\s*["\']([^"\']+)["\']', frontend_content)
    
    if frontend_match:
        frontend_token = frontend_match.group(1)
        print(f"   ✅ Found in {frontend_file}")
        print(f"   Token: {frontend_token[:30]}...")
    else:
        print(f"   ❌ Token not found in {frontend_file}")
        exit(1)

print()

print("3️⃣  Comparing tokens...")
if backend_token == frontend_token:
    print("   ✅ TOKENS MATCH!")
    print(f"   Both using: {backend_token}")
else:
    print("   ❌ TOKEN MISMATCH!")
    print(f"   Backend:  {backend_token}")
    print(f"   Frontend: {frontend_token}")
    print()
    print("   This will cause authentication failures!")
    exit(1)

print()

print("4️⃣  Checking database...")
import sqlite3
db_path = "backend/chatapp.db"

if not os.path.exists(db_path):
    print(f"   ❌ Database not found: {db_path}")
    exit(1)

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

try:
    cursor.execute("SELECT username, auth_token FROM users LIMIT 5")
    users = cursor.fetchall()
    
    print(f"   Found {len(users)} users in database")
    
    all_match = True
    for user in users:
        token_matches = user['auth_token'] == backend_token
        status = "✅" if token_matches else "❌"
        print(f"   {status} {user['username']}: Token {'matches' if token_matches else 'MISMATCH'}")
        if not token_matches:
            all_match = False
            print(f"      DB Token: {user['auth_token'][:30] if user['auth_token'] else 'NULL'}...")
            print(f"      Expected: {backend_token[:30]}...")
    
    if not all_match:
        print()
        print("   ⚠️  Some users have mismatched tokens!")
        print("   Run: cd backend && python3 fix_authentication.py")
        exit(1)
    
except sqlite3.OperationalError as e:
    print(f"   ❌ Database error: {e}")
    print("   Run: cd backend && python3 fix_authentication.py")
    exit(1)
finally:
    conn.close()

print()

print("5️⃣  Checking API proxy configuration...")
vite_config = "frontend/vite.config.ts"
with open(vite_config, 'r') as f:
    vite_content = f.read()
    if "'/api'" in vite_content and "'http://localhost:5000'" in vite_content:
        print(f"   ✅ Vite proxy configured correctly")
        print(f"   /api → http://localhost:5000")
    else:
        print(f"   ⚠️  Proxy configuration may be incorrect")

print()

print("=" * 80)
print("🎉 ALL CHECKS PASSED!")
print("=" * 80)
print()
print("✅ Frontend and backend are synchronized!")
print()
print("If you're still seeing 'invalid token' errors:")
print("1. Clear browser localStorage:")
print("   - Open http://localhost:5173/clear_storage.html")
print("   - Or press F12 → Application → Local Storage → Delete 'chatapp_auth_token'")
print()
print("2. Make sure backend is running:")
print("   cd backend && python3 app.py")
print()
print("3. Make sure frontend is running:")
print("   cd frontend && npm run dev")
print()
print("4. Try logging in again")
print()

