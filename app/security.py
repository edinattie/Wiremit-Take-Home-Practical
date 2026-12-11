"""Password hashing and access tokens (standard library hashing plus PyJWT)."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt

from app.config import jwt_secret, token_minutes

ITERATIONS = 600_000  # PBKDF2-HMAC-SHA256, in line with OWASP guidance


def hash_password(password: str, salt: bytes | None = None, iterations: int = ITERATIONS) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt_hex, digest_hex = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest_hex)


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    """Checked when the email is unknown, so timing does not reveal which emails exist"""
    return hash_password("not-a-real-password")


def create_token(customer_id: int, minutes: int | None = None) -> str:
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=token_minutes() if minutes is None else minutes)
    claims = {"sub": str(customer_id), "iat": now, "exp": now + lifetime}
    return jwt.encode(claims, jwt_secret(), algorithm="HS256")


def decode_token(token: str) -> int:
    """Return the customer id, or raise jwt.PyJWTError if the token is bad or expired"""
    claims = jwt.decode(token, jwt_secret(), algorithms=["HS256"], options={"require": ["exp", "sub"]})
    return int(claims["sub"])
