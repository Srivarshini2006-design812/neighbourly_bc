import os
import psycopg2
from urllib.parse import urlparse

DATABASE_URL = "postgresql://postgres.eddsjtlnscxteoyabkxr:Neighbourly_321_@aws-0-ap-southeast-1.pooler.supabase.com:6543/postgres"

try:
    conn = psycopg2.connect(DATABASE_URL)
    print("Connection successful!")
    conn.close()
except Exception as e:
    print("Connection failed:", e)
