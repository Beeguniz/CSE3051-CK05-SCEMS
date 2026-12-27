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
import struct
from collections import defaultdict
from typing import Any

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

TOKEN_TTL_SECONDS = 30 * 60
MAX_LOGIN_FAILURES = 5
LOCKOUT_SECONDS = 5 * 60
ROLES = {"viewer", "operator", "admin"}
bearer = HTTPBearer(auto_error=False)
_revoked_tokens: set[str] = set()
_login_failures: dict[str, list[float]] = defaultdict(list)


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


def mfa_secret() -> str | None:
    value = os.getenv("SCEMS_ADMIN_MFA_SECRET", "").strip().replace(" ", "").upper()
    return value or None


def mfa_enabled(username: str, role: str) -> bool:
    return role == "admin" and username == os.getenv("SCEMS_ADMIN_USERNAME", "admin") and mfa_secret() is not None


def verify_totp(code: str, secret: str | None = None, now: int | None = None) -> bool:
    secret = secret or mfa_secret()
    if not secret or not isinstance(code, str) or not code.isdigit() or len(code) != 6:
        return False
    try:
        key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    except (ValueError, base64.binascii.Error):
        return False
    counter = int((now if now is not None else time.time()) // 30)
    for offset in (-1, 0, 1):
        digest = hmac.new(key, struct.pack(">Q", counter + offset), hashlib.sha1).digest()
        index = digest[-1] & 0x0F
        number = (struct.unpack(">I", digest[index:index + 4])[0] & 0x7FFFFFFF) % 1_000_000
        if hmac.compare_digest(f"{number:06d}", code):
            return True
    return False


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
    now = time.time()
    failures = [stamp for stamp in _login_failures[username] if now - stamp < LOCKOUT_SECONDS]
    _login_failures[username] = failures
    if len(failures) >= MAX_LOGIN_FAILURES:
        return None
    user = _users().get(username)
    if not user or not hmac.compare_digest(password, user["password"]):
        _login_failures[username].append(now)
        return None
    _login_failures.pop(username, None)
    return {"username": username, "role": user["role"]}


def create_access_token(user: dict[str, str]) -> str:
    payload = {
        "sub": user["username"],
        "role": user["role"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
        "iat": int(time.time()),
        "jti": secrets.token_urlsafe(18),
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
        jti = str(payload.get("jti", ""))
        if jti and jti in _revoked_tokens:
            raise ValueError
        if role not in ROLES or not username:
            raise ValueError
        return {"username": username, "role": role, "jti": jti}
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def dependency(user: dict[str, str] = Depends(current_user)) -> dict[str, str]:
        if user["role"] not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return dependency


def revoke_token(jti: str) -> None:
    if jti:
        _revoked_tokens.add(jti)


def clear_security_state() -> None:
    """Test helper; production code never calls this during a request."""
    _revoked_tokens.clear()
    _login_failures.clear()
