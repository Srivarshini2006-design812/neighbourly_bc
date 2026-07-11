import psycopg2
from psycopg2 import pool
import os
from dotenv import load_dotenv

load_dotenv()

from fastapi import HTTPException

try:
    connection_pool = psycopg2.pool.SimpleConnectionPool(
        minconn=1,
        maxconn=10,
        dsn=os.getenv("DATABASE_URL")
    )
except Exception as e:
    print(f"Warning: Failed to connect to database on startup: {e}")
    connection_pool = None

def get_db():
    if not connection_pool:
        raise HTTPException(status_code=503, detail="Database connection pool is not initialized. Please check DATABASE_URL.")
    conn = connection_pool.getconn()
    try:
        yield conn
    finally:
        connection_pool.putconn(conn)

def execute_query(conn, query: str, params=None, fetch=None):
    with conn.cursor() as cur:
        cur.execute(query, params or ())
        if fetch == "one":
            row = cur.fetchone()
            if row and cur.description:
                cols = [d[0] for d in cur.description]
                return dict(zip(cols, row))
            return None
        elif fetch == "all":
            rows = cur.fetchall()
            if rows and cur.description:
                cols = [d[0] for d in cur.description]
                return [dict(zip(cols, row)) for row in rows]
            return []
        else:
            conn.commit()
            return None
