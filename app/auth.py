"""Small, dependency-free authentication layer for the local SCEMS demo.

Passwords are stored as PBKDF2 hashes in environment variables (or generated
from the documented demo defaults). Access tokens are signed, short-lived
payloads; they are not a replacement for an external identity provider.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

TOKEN_TTL_SECONDS = 8 * 60 * 60
ROLES = {"viewer", "operator", "admin"}
bearer = HTTPBearer(auto_error=False)


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 180_000)
    return f"pbkdf2_sha256$180000${_b64(salt)}${_b64(digest)}"


def _verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, rounds, salt, expected = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), _unb64(salt), int(rounds)
        )
        return hmac.compare_digest(_b64(actual), expected)
    except (ValueError, TypeError):
        return False


def _secret() -> bytes:
    return os.getenv("SCEMS_AUTH_SECRET", "scems-local-demo-change-me").encode()


def _users() -> dict[str, dict[str, str]]:
    # Override these in a real deployment with *_PASSWORD and SCEMS_AUTH_SECRET.
    return {
        os.getenv("SCEMS_VIEWER_USERNAME", "viewer"): {
            "role": "viewer",
            "password": os.getenv("SCEMS_VIEWER_PASSWORD", "scems-viewer-demo"),
        },
        os.getenv("SCEMS_OPERATOR_USERNAME", "operator"): {
            "role": "operator",
            "password": os.getenv("SCEMS_OPERATOR_PASSWORD", "scems-operator-demo"),
        },
        os.getenv("SCEMS_ADMIN_USERNAME", "admin"): {
            "role": "admin",
            "password": os.getenv("SCEMS_ADMIN_PASSWORD", "scems-admin-demo"),
        },
    }


def authenticate(username: str, password: str) -> dict[str, str] | None:
    user = _users().get(username)
    if not user or not hmac.compare_digest(password, user["password"]):
        return None
    return {"username": username, "role": user["role"]}


def create_access_token(user: dict[str, str]) -> str:
    payload = {
        "sub": user["username"],
        "role": user["role"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    encoded = _b64(json.dumps(payload, separators=(",", ":")).encode())
    signature = _b64(hmac.new(_secret(), encoded.encode(), hashlib.sha256).digest())
    return f"{encoded}.{signature}"


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict[str, str]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        encoded, signature = credentials.credentials.split(".", 1)
        expected = _b64(hmac.new(_secret(), encoded.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        payload: dict[str, Any] = json.loads(_unb64(encoded))
        if int(payload["exp"]) <= int(time.time()):
            raise ValueError
        role = str(payload["role"])
        username = str(payload["sub"])
        if role not in ROLES or not username:
            raise ValueError
        return {"username": username, "role": role}
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def dependency(user: dict[str, str] = Depends(current_user)) -> dict[str, str]:
        if user["role"] not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return dependency
