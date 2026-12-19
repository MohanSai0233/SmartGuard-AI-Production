
from dotenv import load_dotenv
load_dotenv()

from getpass import getpass
from backend.auth_store import (
    authenticate_user,
    create_session,
    get_session_user,
    revoke_session,
)

print("================================")
print(" TRINITY AI CLOUD AUTH TEST")
print("================================")

email = input("Enter registered email: ").strip()
password = getpass("Enter password: ")

user = authenticate_user(email, password)

if not user:
    print("Authentication failed.")
    raise SystemExit(1)

print("\nLogin successful!")
print("User ID:", user["id"])
print("Email:", user["email"])

token = create_session(user["id"])

session_user = get_session_user(token)

print("\nCloud session:", "VALID" if session_user else "INVALID")

revoke_session(token)

print("Logout:", "SUCCESS" if not get_session_user(token) else "FAILED")
