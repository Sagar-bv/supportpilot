import getpass
import json
import re
import urllib.error
import urllib.request

API_URL = "http://127.0.0.1:8000/api/v1/auth/login"


def normalize_email(value: str) -> str:
    """Convert an accidentally pasted Markdown mail link to a plain email."""
    value = value.strip()

    # Handle: [name@example.com](mailto:name@example.com)
    match = re.fullmatch(
        r"\[([^\]]+)\]\(mailto:([^)]+)\)",
        value,
        flags=re.IGNORECASE,
    )

    if match:
        visible_email = match.group(1).strip()
        linked_email = match.group(2).strip()

        if visible_email.lower() == linked_email.lower():
            value = visible_email
        else:
            raise ValueError(
                "The email in the Markdown link does not match its mailto address."
            )

    return value.strip().lower()


def main() -> None:
    try:
        email = normalize_email(input("Evaluation account email: "))
    except ValueError as exc:
        print(f"Invalid email input: {exc}")
        return

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("Invalid email format. Enter a plain email address.")
        return

    password = getpass.getpass("Evaluation account password: ")

    print("Email:", email)
    print("Password length:", len(password))

    payload = json.dumps(
        {
            "email": email,
            "password": password,
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        API_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))

            print("HTTP status:", response.status)
            print("Login successful:", bool(result.get("access_token")))
            print("Token type:", result.get("token_type"))
            print("Expires in:", result.get("expires_in"), "seconds")

    except urllib.error.HTTPError as exc:
        print("HTTP status:", exc.code)
        print(
            "Response:",
            exc.read().decode("utf-8", errors="replace"),
        )

    except urllib.error.URLError as exc:
        print("Connection failed:", exc.reason)

    finally:
        password = None


if __name__ == "__main__":
    main()
