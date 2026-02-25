#!/usr/bin/env python3
"""Reset admin password to admin123
Uses PostgreSQL database.
"""

from database_pg import get_db_connection, hash_password, UserDatabase

password = "admin123"
password_hash = hash_password(password)

print(f"Resetting admin password to: {password}")
print(f"New hash: {password_hash[:20]}...")

with get_db_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET password_hash = %s WHERE username = 'admin'", (password_hash,))
    conn.commit()
    print(f"✅ Password updated for admin user")

# Test login
result = UserDatabase.login_user('admin', 'admin123')
if result:
    print(f"✅ Login test successful!")
    print(f"   Token: {result['auth_token'][:30]}...")
else:
    print(f"❌ Login test failed")

