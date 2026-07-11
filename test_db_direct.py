import psycopg2
import os

DATABASE_URL = "postgresql://postgres:Neighbourly_321_@db.eddsjtlnscxteoyabkxr.supabase.co:5432/postgres"

try:
    conn = psycopg2.connect(DATABASE_URL)
    print("Direct connection successful!")
    conn.close()
except Exception as e:
    print("Direct connection failed:", e)
