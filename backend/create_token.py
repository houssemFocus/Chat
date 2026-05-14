#!/usr/bin/env python3
"""
Create a registration token for testing.
Uses PostgreSQL database.
"""
from database_pg import TokenDatabase

def main():
    print("Creating registration token...")

    # Create a token (admin user ID is 1)
    token = TokenDatabase.create_token(created_by_user_id=1)

    if token:
        print("\n" + "="*80)
        print("✅ Registration Token Created Successfully!")
        print("="*80)
        print(f"\nToken: {token}")
        print(f"\nUse this token to register a new account.")
        print("="*80)
    else:
        print("❌ Failed to create token!")

if __name__ == "__main__":
    main()

