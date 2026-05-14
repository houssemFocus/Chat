#!/usr/bin/env python3
import secrets

# Generate a fresh, valid token
new_token = secrets.token_urlsafe(32)

print("=" * 70)
print("🔑 NEW VALID TOKEN GENERATED")
print("=" * 70)
print(f"Token: {new_token}")
print(f"Length: {len(new_token)} characters")
print("=" * 70)
print()
print("Copy this token and use it in both:")
print("1. backend/database.py - HARDCODED_AUTH_TOKEN")
print("2. frontend/src/config/auth.ts - HARDCODED_AUTH_TOKEN")
print()

