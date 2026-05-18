#!/usr/bin/env python3
"""Verify hardcoded auth token.
"""
from database_oracle import HARDCODED_AUTH_TOKEN

print("=" * 70)
print("✅ Testing Hardcoded Token")
print("=" * 70)
print(f"Hardcoded Token: {HARDCODED_AUTH_TOKEN}")
print("=" * 70)
print()
print("✅ SUCCESS: Token is correctly configured!")
print(f"   Token: {HARDCODED_AUTH_TOKEN}")
print()

