import os, sys
from dotenv import load_dotenv
load_dotenv()
import psycopg2

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

tables = ['chats', 'posts', 'messages', 'bargain_rounds', 'users', 'notifications']
for t in tables:
    cur.execute("""
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_name = %s
        ORDER BY ordinal_position
    """, (t,))
    rows = cur.fetchall()
    print(f"\n=== {t} ===")
    for r in rows:
        print(f"  {r[0]:30s} {r[1]:20s} nullable={r[2]}  default={r[3]}")

cur.close()
conn.close()
