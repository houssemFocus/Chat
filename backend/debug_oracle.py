
import oracledb
import os
from dotenv import load_dotenv
load_dotenv()

def debug_init():
    host = 'localhost'
    port = os.getenv('CHATAPP_ORACLE_DB_PORT', '1521')
    service = os.getenv('CHATAPP_ORACLE_DB_NAME', 'orclpdb')
    user = os.getenv('CHATAPP_ORACLE_DB_USER', 'SYS')
    password = os.getenv('CHATAPP_ORACLE_DB_PASSWORD', 'Mezzimt3.1')

    dsn = f"{host}:{port}/{service}"
    print(f"Connecting to {dsn} as {user}...")
    
    try:
        conn = oracledb.connect(
            user=user,
            password=password,
            dsn=dsn,
            mode=oracledb.AUTH_MODE_SYSDBA
        )
        cursor = conn.cursor()
        
        # Test 1: Simple Select
        print("Test 1: Simple Select...")
        cursor.execute("SELECT 1 FROM dual")
        print("Test 1 OK")
        
        # Test 2: PL/SQL Block with EXECUTE IMMEDIATE
        print("Test 2: PL/SQL Block with EXECUTE IMMEDIATE...")
        cursor.execute("""
            BEGIN
                EXECUTE IMMEDIATE 'CREATE TABLE debug_test (id NUMBER)';
            EXCEPTION WHEN OTHERS THEN
                IF SQLCODE != -955 THEN RAISE; END IF;
            END;
        """)
        print("Test 2 OK")
        
        # Test 3: MERGE with UNION ALL
        print("Test 3: MERGE with UNION ALL...")
        cursor.execute("""
            BEGIN
                EXECUTE IMMEDIATE 'CREATE TABLE debug_settings (key VARCHAR2(100) UNIQUE, val CLOB)';
            EXCEPTION WHEN OTHERS THEN NULL;
            END;
        """)
        cursor.execute("""
            MERGE INTO debug_settings t
            USING (
                SELECT 'k1' as key, 'v1' as val FROM dual
                UNION ALL
                SELECT 'k2', 'v2' FROM dual
            ) s
            ON (t.key = s.key)
            WHEN NOT MATCHED THEN
                INSERT (key, val) VALUES (s.key, s.val)
        """)
        print("Test 3 OK")
        
        # Test 4: Boolean literall fail test
        print("Test 4: Checking for boolean literals...")
        try:
            cursor.execute("SELECT 1 FROM dual WHERE 1 = TRUE")
            print("Test 4: Oracle supports TRUE? (Unexpected)")
        except oracledb.DatabaseError as e:
            print(f"Test 4: Failed as expected (Oracle doesn't like TRUE): {e}")

        conn.close()
        print("Debug tests completed successfully")
    except Exception as e:
        print(f"Debug test failed: {e}")

if __name__ == '__main__':
    debug_init()
