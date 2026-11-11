import getpass
import json
import os
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "http://127.0.0.1:8000/api/v1"

email = input("Evaluation account email: ").strip()
password = getpass.getpass("Evaluation account password: ")

form_data = urllib.parse.urlencode({
    "username": email,
    "password": password,
}).encode("utf-8")

request = urllib.request.Request(
    f"{BASE_URL}/auth/token",
    data=form_data,
    headers={"Content-Type": "application/x-www-form-urlencoded"},
    method="POST",
)

try:
    with urllib.request.urlopen(request, timeout=15) as response:
        token_data = json.loads(response.read().decode("utf-8"))

    access_token = token_data.get("access_token")
    if not access_token:
        raise SystemExit("Authentication response did not contain an access token.")

    me_request = urllib.request.Request(
        f"{BASE_URL}/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
        method="GET",
    )

    with urllib.request.urlopen(me_request, timeout=15) as response:
        user_data = json.loads(response.read().decode("utf-8"))

    print("\nAuthenticated successfully.")
    print("User ID:", user_data.get("id"))
    print("Tenant ID:", user_data.get("tenant_id"))
    print("Role:", user_data.get("role"))
    print("Email:", user_data.get("email"))

    if user_data.get("tenant_id") != 417:
        raise SystemExit(
            "SAFETY CHECK FAILED: expected tenant 417. Do not run live evaluation."
        )

    print("\nPASS: authenticated user belongs to benchmark Tenant A (417).")

except urllib.error.HTTPError as exc:
    print(f"HTTP error: {exc.code}")
    print(exc.read().decode("utf-8", errors="replace"))
    raise SystemExit("Authentication verification failed.")
except urllib.error.URLError as exc:
    raise SystemExit(
        f"Could not connect to the API at {BASE_URL}. "
        f"Check that the API server is running. Details: {exc.reason}"
    )
finally:
    password = None
