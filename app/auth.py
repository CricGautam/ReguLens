import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.database import get_user_by_id


AUTH_SECRET = os.environ.get("REGULENS_AUTH_SECRET", "regulens-local-dev-secret-key-2026")
TOKEN_TTL_SECONDS = 12 * 3600

ROLE_ADMIN = "Admin"
ROLE_MANAGER = "Compliance Officer"
ROLE_ANALYST = "Reviewer"
ROLE_AUDITOR = "Auditor"

ALL_ROLES = (ROLE_ADMIN, ROLE_MANAGER, ROLE_ANALYST, ROLE_AUDITOR)
OPERATOR_ROLES = (ROLE_ADMIN, ROLE_MANAGER, ROLE_ANALYST)
APPROVER_ROLES = (ROLE_ADMIN, ROLE_MANAGER)

security = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str | None) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    try:
        scheme, salt, hex_digest = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return hmac.compare_digest(candidate.hex(), hex_digest)


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: dict) -> str:
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user["role"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
    }
    payload_b64 = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(AUTH_SECRET.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    return f"{payload_b64}.{_b64encode(sig)}"


def decode_access_token(token: str) -> dict:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
    except ValueError as error:
        raise HTTPException(status_code=401, detail="Invalid authentication token") from error

    expected_sig = hmac.new(AUTH_SECRET.encode("utf-8"), payload_b64.encode("ascii"), hashlib.sha256).digest()
    try:
        actual_sig = _b64decode(sig_b64)
    except Exception as error:
        raise HTTPException(status_code=401, detail="Malformed authentication token") from error

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise HTTPException(status_code=401, detail="Invalid authentication signature")

    try:
        payload = json.loads(_b64decode(payload_b64).decode("utf-8"))
    except Exception as error:
        raise HTTPException(status_code=401, detail="Invalid token payload") from error

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(status_code=401, detail="Session expired, please sign in again")

    return payload


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)) -> dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Authentication required")

    payload = decode_access_token(credentials.credentials)
    user = get_user_by_id(int(payload["sub"]))
    if not user or user.get("status") != "ACTIVE":
        raise HTTPException(status_code=401, detail="User account is inactive or not found")

    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "status": user["status"],
    }


def require_roles(*allowed_roles: str):
    def _dependency(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Role '{current_user['role']}' is not authorized for this action",
            )
        return current_user

    return _dependency
