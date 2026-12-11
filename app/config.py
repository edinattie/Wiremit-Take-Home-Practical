"""Database settings, read from environment variables"""
import os

from psycopg.conninfo import make_conninfo


def conninfo() -> str:
    return make_conninfo(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "wiremit"),
        user=os.getenv("POSTGRES_USER", "wiremit"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        connect_timeout=3,
    )


def jwt_secret() -> str:
    secret = os.getenv("JWT_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET must be set to a random string of at least 32 characters")
    return secret


def token_minutes() -> int:
    return int(os.getenv("TOKEN_MINUTES", "60"))


def auth_required() -> bool:
    """Defaults to on. AUTH_REQUIRED=false"""
    return os.getenv("AUTH_REQUIRED", "true").strip().lower() != "false"
