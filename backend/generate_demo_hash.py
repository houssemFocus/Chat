#!/usr/bin/env python3
"""Generate password hash for Demo user."""

import secrets
import hashlib

def hash_password(password: str) -> str:
    """Hash a password using SHA-256 with salt."""
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}${pwd_hash}"

if __name__ == "__main__":
    demo_hash = hash_password("Demo")
    print(f"Password hash for 'Demo': {demo_hash}")
    print(f"\nSQL to insert:")
    print(f"'{demo_hash}'")

