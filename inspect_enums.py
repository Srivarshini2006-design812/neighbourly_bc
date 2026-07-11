import os
from dotenv import load_dotenv
load_dotenv()
import psycopg2

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

enums = ['message_type_enum', 'bargain_status_enum', 'bargain_round_status_enum', 'post_status_enum']
for e in enums:
    cur.execute("""
        SELECT enumlabel FROM pg_enum
        JOIN pg_type ON pg_enum.enumtypid = pg_type.oid
        WHERE pg_type.typname = %s
        ORDER BY enumsortorder
    """, (e,))
    rows = cur.fetchall()
    print(f"\n=== {e} ===")
    for r in rows:
        print(f"  '{r[0]}'")

# Also check if messages table has duplicate id column issue
cur.execute("""
    SELECT column_name, data_type, column_default
    FROM information_schema.columns
    WHERE table_name = 'messages'
    ORDER BY ordinal_position
""")
print("\n=== messages (full) ===")
for r in cur.fetchall():
    print(f"  {r[0]:30s} {r[1]:20s} default={r[2]}")

cur.close()
conn.close()
