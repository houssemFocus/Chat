#!/usr/bin/env python3
"""
Check if admin exists and create one if needed.
Uses PostgreSQL database.
"""
import sys
from database_pg import UserDatabase

def main():
    print("Checking for admin account...")
    
    # Check if admin exists
    admin_exists = UserDatabase.check_admin_exists()
    
    if admin_exists:
        print("✅ Admin account exists!")
        print("\nYou can login with:")
        print("  Username: admin")
        print("  Password: (the password you set during setup)")
    else:
        print("❌ No admin account found!")
        print("\nCreating admin account...")
        
        # Create admin account
        result = UserDatabase.setup_admin("admin", "admin123")
        
        if result:
            print("✅ Admin account created successfully!")
            print("\nLogin credentials:")
            print("  Username: admin")
            print("  Password: admin123")
            print("\n⚠️  IMPORTANT: Change this password after first login!")
        else:
            print("❌ Failed to create admin account!")
            sys.exit(1)

if __name__ == "__main__":
    main()

