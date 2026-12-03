from argparse import ArgumentParser
from getpass import getpass

from app.config import Settings
from app.services.container import Services
from app.utils.errors import AppError


def main() -> None:
    parser = ArgumentParser(description="Create a local DataBridge account")
    parser.add_argument("username")
    args = parser.parse_args()
    password = getpass("Password: ")
    if password != getpass("Repeat password: "):
        parser.exit(1, "Passwords differ.\n")
    try:
        services = Services(Settings())
        services.auth.create_user(args.username, password)
    except AppError as error:
        parser.exit(1, error.message + "\n")
    print("Account created.")


if __name__ == "__main__":
    main()
