import sqlite3
import psycopg
from dotenv import load_dotenv
import os

from backend.settings import DATABASE_PATH

load_dotenv()

print("===== TRINITY AI USER MIGRATION CHECK =====")

local = sqlite3.connect(DATABASE_PATH)
local_users = local.execute(
    "SELECT id, email FROM users ORDER BY id"
).fetchall()

cloud = psycopg.connect(os.environ["DATABASE_URL"])

with cloud.cursor() as cur:
    cur.execute("SELECT id, email FROM users ORDER BY id")
    cloud_users = cur.fetchall()

    for table in ["users", "auth_sessions", "alerts"]:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        print(f"Cloud {table}: {cur.fetchone()[0]}")

print("\nLOCAL USERS:", len(local_users))
print("CLOUD USERS:", len(cloud_users))

print("\nMISSING CLOUD USERS:")

cloud_emails = {email for _, email in cloud_users}

for user_id, email in local_users:
    if email not in cloud_emails:
        print(user_id, email)

local.close()
cloud.close()

print("\nInspection completed!")