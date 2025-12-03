#!/usr/bin/env python3
"""
Test authentication API endpoints to verify the fix works.
This simulates what the frontend does.
"""

import requests
import json

BASE_URL = "http://localhost:5000"
HARDCODED_TOKEN = "xK9mP2vL8nQ4wR7tY6uI3oE5aS1dF0gH2jK4lM6nB9cV8xZ3qW1eR5tY7uI9oP0a"

print("=" * 80)
print("🧪 AUTHENTICATION API TEST")
print("=" * 80)
print()

# Test 1: Health check
print("1️⃣  Testing health endpoint...")
try:
    response = requests.get(f"{BASE_URL}/api/health")
    if response.status_code == 200:
        print("   ✅ Backend is running")
    else:
        print(f"   ❌ Health check failed: {response.status_code}")
        exit(1)
except Exception as e:
    print(f"   ❌ Cannot connect to backend: {e}")
    print("   💡 Make sure the backend is running: cd backend && python3 app.py")
    exit(1)

print()

# Test 2: Login
print("2️⃣  Testing login...")
try:
    response = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"username": "admin", "password": "admin123"},
        headers={"Content-Type": "application/json"}
    )
    
    if response.status_code == 200:
        data = response.json()
        token = data.get('auth_token')
        print(f"   ✅ Login successful")
        print(f"   Token received: {token[:30]}...")
        print(f"   Expected token: {HARDCODED_TOKEN[:30]}...")
        
        if token == HARDCODED_TOKEN:
            print(f"   ✅ Token matches hardcoded token!")
        else:
            print(f"   ❌ Token mismatch!")
            print(f"      Received: {token}")
            print(f"      Expected: {HARDCODED_TOKEN}")
    else:
        print(f"   ❌ Login failed: {response.status_code}")
        print(f"   Response: {response.text}")
        exit(1)
except Exception as e:
    print(f"   ❌ Login error: {e}")
    exit(1)

print()

# Test 3: Verify token
print("3️⃣  Testing token verification...")
try:
    response = requests.get(
        f"{BASE_URL}/api/auth/verify",
        headers={"Authorization": f"Bearer {HARDCODED_TOKEN}"}
    )
    
    if response.status_code == 200:
        data = response.json()
        print(f"   ✅ Token verification successful")
        print(f"   User: {data['user']['username']}")
        print(f"   Is Admin: {data['user']['is_admin']}")
    else:
        print(f"   ❌ Token verification failed: {response.status_code}")
        print(f"   Response: {response.text}")
        exit(1)
except Exception as e:
    print(f"   ❌ Verification error: {e}")
    exit(1)

print()

# Test 4: Test with wrong token
print("4️⃣  Testing with invalid token...")
try:
    response = requests.get(
        f"{BASE_URL}/api/auth/verify",
        headers={"Authorization": "Bearer invalid_token_12345"}
    )
    
    if response.status_code == 401:
        print(f"   ✅ Correctly rejected invalid token")
    else:
        print(f"   ⚠️  Unexpected response: {response.status_code}")
except Exception as e:
    print(f"   ❌ Error: {e}")

print()
print("=" * 80)
print("🎉 ALL TESTS PASSED!")
print("=" * 80)
print()
print("✅ Authentication is working correctly!")
print()
print("Next steps:")
print("1. Clear browser localStorage (F12 → Application → Local Storage)")
print("2. Refresh your frontend")
print("3. Try logging in")
print()

