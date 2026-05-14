#!/usr/bin/env python3
"""
Quick script to generate a registration token.
Run this to get a token you can share with users.
Uses PostgreSQL database.
"""

from database_pg import UserDatabase, TokenDatabase

def main():
    # Ensure admin exists
    if not UserDatabase.check_admin_exists():
        print("Creating admin user...")
        UserDatabase.create_admin_user('admin', 'admin123')
        print("✅ Admin user created!")
        print("   Username: admin")
        print("   Password: admin123")
        print()
        admin_id = 1
    else:
        admin_id = 1
        print("✅ Admin user already exists")
        print()

    # Generate registration token
    print("Generating registration token...")
    reg_token = TokenDatabase.create_token(admin_id)
    
    print()
    print("=" * 60)
    print("🎫 REGISTRATION TOKEN")
    print("=" * 60)
    print()
    print(f"   {reg_token}")
    print()
    print("=" * 60)
    print()
    print("📋 Share this token with users to allow them to register!")
    print("⚠️  Each token can only be used once.")
    print()
    print("To create more tokens:")
    print("  1. Login as admin on the web interface")
    print("  2. Go to Settings → Registration Tokens")
    print("  3. Click 'Create New Token'")
    print()

if __name__ == '__main__':
    main()

