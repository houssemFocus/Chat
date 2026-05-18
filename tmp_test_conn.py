import oracledb
import os
from dotenv import load_dotenv

load_dotenv()

def test_connection(host, port, service_name, user, password):
    print(f"Testing {host}:{port}/{service_name}...")
    try:
        conn = oracledb.connect(
            user=user,
            password=password,
            dsn=f"{host}:{port}/{service_name}"
        )
        print(f"SUCCESS: Connected to {host}:{port}")
        conn.close()
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        return False

if __name__ == "__main__":
    user = os.getenv("CHATAPP_ORACLE_DB_USER", "system")
    password = os.getenv("CHATAPP_ORACLE_DB_PASSWORD", "Mezzimt3.1")
    service_name = os.getenv("CHATAPP_ORACLE_DB_NAME", "orclpdb")
    
    hosts = ["localhost", "127.0.0.1", "host.docker.internal"]
    ports = [1521, 5500]
    
    for host in hosts:
        for port in ports:
            test_connection(host, port, service_name, user, password)
            print("-" * 20)
