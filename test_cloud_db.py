
import os
import psycopg
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL is missing from .env")

try:
    with psycopg.connect(
        DATABASE_URL,
        connect_timeout=10
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]

    print("TRINITY AI PostgreSQL connected successfully!")
    print("Database version:", version)

except Exception as error:
    print("Database connection failed.")
    print(type(error).__name__, str(error))
