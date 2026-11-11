import getpass
import json
import urllib.error
import urllib.request

from sqlalchemy.orm import Session

from app.api.v1.endpoints.auth import authenticate_user
from app.db.session import engine

API_URL = "http://127.0.0.1:8000/api/v1/auth/login"


def main():
    email = input("Evaluation account email: ").strip().lower()
    password = getpass.getpass("Evaluation account password: ")

    # Test A: call the authentication function directly.
    try:
        with Session(engine) as db:
            user = authenticate_user(db, email, password)
            print("\nDirect authentication: PASS")
            print("User ID:", user.id)
            print("Tenant ID:", user.tenant_id)
    except Exception as exc:
        print("\nDirect authentication: FAIL")
        print("Exception type:", type(exc).__name__)
        print("Exception:", str(exc))
        return

    # Test B: send the same credentials to the running API.
    payload = json.dumps(
        {"email": email, "password": password}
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
            print("\nHTTP authentication: PASS")
            print("Status:", response.status)
            print("Token received:", bool(result.get("access_token")))
    except urllib.error.HTTPError as exc:
        print("\nHTTP authentication: FAIL")
        print("Status:", exc.code)
        print("Response:", exc.read().decode("utf-8", errors="replace"))
    except urllib.error.URLError as exc:
        print("\nHTTP connection failed:", exc.reason)
    finally:
        password = None


if __name__ == "__main__":
    main()
