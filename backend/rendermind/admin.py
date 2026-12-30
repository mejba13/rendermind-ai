"""Set the administrator of the studio.

    uv run python -m rendermind.admin                     asks for a name and a password
    uv run python -m rendermind.admin --generate <name>   makes a strong password and writes it to LOGIN.txt

The .env file gets only the hash. LOGIN.txt holds the password in plain text, so git ignores it and only you can read it.
"""

import argparse
import getpass
import re
import secrets
import string
import sys
from pathlib import Path

from .auth import hash_password
from .config import ROOT

SHORTEST = 12
LETTERS = string.ascii_letters + string.digits
LOGIN_FILE = ROOT / "LOGIN.txt"


def with_values(text: str, values: dict[str, str]) -> str:
    """Replace or add keys, and leave every other line as it is."""
    for key, value in values.items():
        line = f"{key}={value}"
        text, found = re.subn(rf"^{key}=.*$", lambda _, line=line: line, text, flags=re.M)
        if not found:
            text = f"{text.rstrip()}\n{line}\n".lstrip()
    return text


def generated() -> str:
    """Four groups of five letters and digits, about 119 bits. The groups make it possible to type by hand."""
    return "-".join("".join(secrets.choice(LETTERS) for _ in range(5)) for _ in range(4))


def asked() -> str:
    password = getpass.getpass(f"Password, at least {SHORTEST} characters: ")
    if len(password) < SHORTEST:
        sys.exit(f"The password needs at least {SHORTEST} characters. Nothing was saved")
    if password != getpass.getpass("The same password again: "):
        sys.exit("The two passwords differ. Nothing was saved")
    return password


def write_private(file: Path, text: str) -> None:
    file.touch(mode=0o600)
    file.chmod(0o600)
    file.write_text(text)


def main() -> None:
    parser = argparse.ArgumentParser(description="Set the administrator of the studio")
    parser.add_argument("--generate", metavar="NAME", help="make a password and write it to LOGIN.txt")
    name = parser.parse_args().generate
    file = ROOT / ".env"
    if not file.exists():
        sys.exit(".env is missing. Run scripts/setup.sh first")
    user = (name or input("User name: ")).strip()
    if not re.fullmatch(r"[\w.@+-]{2,80}", user):
        sys.exit("Use 2 to 80 letters, digits or . @ + - _")
    password = generated() if name else asked()
    values = {
        "RENDERMIND_ADMIN_USER": user,
        "RENDERMIND_ADMIN_PASSWORD_HASH": hash_password(password),
    }
    write_private(file, with_values(file.read_text(), values))
    if name:
        write_private(
            LOGIN_FILE,
            "RenderMind AI sign-in\n\n"
            f"Address:   http://127.0.0.1:53100\nUser name: {user}\nPassword:  {password}\n\n"
            "Private. Git ignores this file. Save the password in your password manager, then delete the file.\n",
        )
        print(f"Saved. The password is in {LOGIN_FILE}. Restart the studio, then sign in.")
    else:
        print("Saved. Restart the studio, then sign in with this name and password.")


if __name__ == "__main__":
    main()
