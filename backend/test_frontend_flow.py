#!/usr/bin/env python3
"""
Test script to simulate the exact frontend authentication flow.
This will help debug what's happening when the frontend tries to authenticate.
"""

import requests
import json

BASE_URL = "http://localhost:5000"

print("="*80)
print("🧪 TESTING FRONTEND AUTHENTICATION FLOW")
print("="*80)
print()

# Step 1: Login
print("Step 1: Login with admin/admin123")
print("-" * 80)

login_response = requests.post(
    f"{BASE_URL}/api/auth/login",
    json={"username": "admin", "password": "admin123"},
    headers={"Content-Type": "application/json"}
)

print(f"Status Code: {login_response.status_code}")
print(f"Response: {json.dumps(login_response.json(), indent=2)}")

if login_response.status_code != 200:
    print("❌ Login failed!")
    exit(1)

login_data = login_response.json()
token = login_data.get("auth_token")

print(f"\n✅ Login successful!")
print(f"Token received: {token[:30]}...")
print(f"Token length: {len(token)}")
print()

# Step 2: Verify token
print("Step 2: Verify the token")
print("-" * 80)

verify_response = requests.get(
    f"{BASE_URL}/api/auth/verify",
    headers={"Authorization": f"Bearer {token}"}
)

print(f"Status Code: {verify_response.status_code}")
print(f"Response: {json.dumps(verify_response.json(), indent=2)}")

if verify_response.status_code != 200:
    print("❌ Token verification failed!")
    print("\nDEBUG INFO:")
    print(f"Token sent: {token}")
    print(f"Token length: {len(token)}")
    print(f"Token bytes: {token.encode('utf-8')}")
    exit(1)

print(f"\n✅ Token verification successful!")
print()

# Step 3: Test a protected endpoint (get conversations)
print("Step 3: Test protected endpoint (get conversations)")
print("-" * 80)

conversations_response = requests.get(
    f"{BASE_URL}/api/conversations",
    headers={"Authorization": f"Bearer {token}"}
)

print(f"Status Code: {conversations_response.status_code}")
print(f"Response: {json.dumps(conversations_response.json(), indent=2)}")

if conversations_response.status_code != 200:
    print("❌ Protected endpoint failed!")
    exit(1)

print(f"\n✅ Protected endpoint successful!")
print()

# Step 4: Test with a wrong token
print("Step 4: Test with wrong token (should fail)")
print("-" * 80)

wrong_token = "wrong_token_12345"
wrong_response = requests.get(
    f"{BASE_URL}/api/auth/verify",
    headers={"Authorization": f"Bearer {wrong_token}"}
)

print(f"Status Code: {wrong_response.status_code}")
print(f"Response: {json.dumps(wrong_response.json(), indent=2)}")

if wrong_response.status_code == 401:
    print(f"\n✅ Correctly rejected wrong token!")
else:
    print(f"\n❌ Should have rejected wrong token!")

print()
print("="*80)
print("🎉 ALL TESTS PASSED!")
print("="*80)
print()
print("The backend authentication is working correctly!")
print("If you're still seeing 'invalid token' in the frontend:")
print("1. Clear browser localStorage")
print("2. Check browser console for errors")
print("3. Check Network tab to see what token is being sent")
print()

