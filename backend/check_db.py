import psycopg2
import json

def check():
    conn = psycopg2.connect("dbname=chatapp user=postgres password=postgres host=localhost port=5432")
    cur = conn.cursor()
    cur.execute("SELECT id, content, tool_usages FROM messages ORDER BY created_at DESC LIMIT 5;")
    rows = cur.fetchall()
    print(f"Found {len(rows)} messages")
    for row in rows:
        print(f"msg_id: {row[0]}")
        print(f"tool_usages: {row[2]}")
        print("-------------")
    conn.close()

if __name__ == '__main__':
    check()
