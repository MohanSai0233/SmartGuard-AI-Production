import argparse
from getpass import getpass

from backend.auth_store import create_user


def main():
    parser = argparse.ArgumentParser(
        description="Create an administrator-provisioned SmartGuard account."
    )
    parser.add_argument("email", help="Email address for the account")
    args = parser.parse_args()

    password = getpass("Password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        parser.error("Passwords do not match.")

    try:
        user = create_user(args.email, password)
    except ValueError as error:
        parser.error(str(error))

    print(f"Account created for {user['email']}.")


if __name__ == "__main__":
    main()
