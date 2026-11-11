import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 30
password_hash = PasswordHash.recommended()


def _get_jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "").strip()

    if len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured with a strong secret "
            "of at least 32 characters."
        )

    return secret


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")

    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(
    subject: str,
    tenant_id: int,
    role: str,
) -> str:
    now = datetime.now(timezone.utc)

    payload: dict[str, Any] = {
        "sub": subject,
        "tenant_id": tenant_id,
        "role": role,
        "iat": now,
        "exp": now + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }

    return jwt.encode(
        payload,
        _get_jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    return jwt.decode(
        token,
        _get_jwt_secret(),
        algorithms=[JWT_ALGORITHM],
        options={
            "require": [
                "sub",
                "exp",
                "iat",
                "tenant_id",
                "role",
            ],
            "verify_iat": True,
        },
    )
