import os
import sys
import oracledb
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def debug_oracle():
    print("=== Oracle Database Diagnostic Tool (AKS) ===")
    
    # Get configuration from environment
    host = os.environ.get('CHATAPP_ORACLE_DB_HOST', 'DBDEPT-scan.bank-sud.tn')
    port = os.environ.get('CHATAPP_ORACLE_DB_PORT', '1521')
    name = os.environ.get('CHATAPP_ORACLE_DB_NAME', 'DEPTABT')
    user = os.environ.get('CHATAPP_ORACLE_DB_USER', 'CHATABT')
    password = os.environ.get('CHATAPP_ORACLE_DB_PASSWORD', 'N8d2siG6jgdfFpa4h16')

    print(f"Connecting to Oracle: {host}:{port}/{name} as {user}")
    
    try:
        # 1. Connection Test
        dsn = oracledb.makedsn(host, port, service_name=name)
        conn = oracledb.connect(user=user, password=password, dsn=dsn)
        print("✅ Connection successful!")
        
        cursor = conn.cursor()
        
        # 2. Check current schema
        cursor.execute("SELECT sys_context('USERENV', 'CURRENT_SCHEMA') FROM dual")
        current_schema = cursor.fetchone()[0]
        print(f"Current Schema: {current_schema}")
        
        # 3. List all tables in current schema
        print("\nChecking for existing tables in your schema...")
        cursor.execute("SELECT table_name FROM user_tables ORDER BY table_name")
        tables = [row[0] for row in cursor.fetchall()]
        
        if tables:
            print(f"Found {len(tables)} tables:")
            for t in tables:
                print(f"  - {t}")
        else:
            print("❌ No tables found in your schema!")
            
        # 4. Check for 'USERS' table specifically
        has_users = any(t.upper() == 'USERS' for t in tables)
        if has_users:
            print("\n✅ Table 'USERS' exists!")
            cursor.execute("SELECT COUNT(*) FROM users")
            count = cursor.fetchone()[0]
            print(f"  Current row count: {count}")
        else:
            print("\n❌ Table 'USERS' NOT FOUND.")
            
        # 5. Test Permission: Try to create a dummy table
        print("\nTesting 'CREATE TABLE' permissions...")
        try:
            cursor.execute("CREATE TABLE aks_test_permission (id NUMBER)")
            print("✅ Permission test SUCCESS: You can create tables.")
            cursor.execute("DROP TABLE aks_test_permission")
            print("   (Dropped test table)")
        except oracledb.DatabaseError as e:
            error_obj, = e.args
            print(f"❌ Permission test FAILED: {e}")
            print(f"   Error code: {error_obj.code}")
            
        conn.close()
        
    except Exception as e:
        print(f"\n❌ Diagnostic failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_oracle()
