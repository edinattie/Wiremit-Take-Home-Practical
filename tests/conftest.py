"""API tests run against a real PostgreSQL database

Tests use a separate database named <POSTGRES_DB>_test (created automatically), because
schema.sql drops and recreates the tables. Every test starts from a freshly loaded schema + seed
"""
import os
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from fastapi.testclient import TestClient

from app.config import conninfo
from app.main import app

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session", autouse=True)
def use_separate_test_database():
    """Run every test against <POSTGRES_DB>_test"""
    mp = pytest.MonkeyPatch()
    name = os.getenv("POSTGRES_DB", "wiremit")
    if not name.endswith("_test"):
        name += "_test"
        with psycopg.connect(conninfo(), autocommit=True) as conn:
            exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
            if not exists:
                conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        mp.setenv("POSTGRES_DB", name)
    yield
    mp.undo()


@pytest.fixture(autouse=True)
def fresh_database():
    script = (ROOT / "schema.sql").read_text() + "\n" + (ROOT / "seed.sql").read_text()
    with psycopg.connect(conninfo(), autocommit=True) as conn:
        conn.execute(script)


@pytest.fixture(autouse=True)
def test_settings(monkeypatch):
    """Existing API tests run with auth off; test_auth.py turns it on"""
    monkeypatch.setenv("JWT_SECRET", "test-secret-only-for-the-test-suite-0123456789")
    monkeypatch.setenv("AUTH_REQUIRED", "false")


@pytest.fixture
def client():
    return TestClient(app)
