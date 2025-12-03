#!/usr/bin/env python3
from database import HARDCODED_AUTH_TOKEN, generate_auth_token

print("=" * 70)
print("✅ Testing Hardcoded Token")
print("=" * 70)
print(f"Hardcoded Token: {HARDCODED_AUTH_TOKEN}")
print(f"Generated Token: {generate_auth_token()}")
print(f"Match: {HARDCODED_AUTH_TOKEN == generate_auth_token()}")
print("=" * 70)
print()
if HARDCODED_AUTH_TOKEN == generate_auth_token():
    print("✅ SUCCESS: Token is correctly hardcoded!")
    print(f"   Token: {HARDCODED_AUTH_TOKEN}")
else:
    print("❌ FAILURE: Tokens don't match!")
print()

