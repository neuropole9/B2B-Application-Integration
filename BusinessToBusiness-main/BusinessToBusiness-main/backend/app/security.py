from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from .config import settings

ph = PasswordHasher()


def hash_password(password: str) -> str:
    return ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: str, auth_version: int = 0, session_id: str | None = None, *, token_type: str = "access") -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "type": token_type,
        "ver": auth_version,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
    }
    if session_id is not None:
        payload["sid"] = session_id
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def access_token_claims(token: str, *, token_type: str = "access") -> dict:
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"], options={"require": ["sub", "exp"]})
    if payload.get("type") != token_type:
        raise jwt.InvalidTokenError("Wrong token type")
    return payload


def decode_access_token(token: str) -> str:
    return str(access_token_claims(token)["sub"])


def normalize_email(value: str) -> str:
    return value.strip().lower()


def temporary_expired(user) -> bool:
    expiry = user.temporary_password_expires_at
    return bool(expiry and expiry.replace(tzinfo=timezone.utc) <= datetime.now(timezone.utc))


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)
