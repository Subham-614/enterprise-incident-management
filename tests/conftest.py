"""
Shared Pytest fixtures and test database setup.
Uses an in-memory SQLite database so tests never touch the real DB.

Key: StaticPool forces all connections to share the same in-memory database
instance. Without it, SQLite :memory: creates a fresh empty database per
connection, causing "no such table" errors even after create_all().
"""

import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

# Import models FIRST so SQLAlchemy registers them with Base before table creation
import app.models  # noqa: F401

from app.database import Base, get_db
from app.main import app

# ─── Test Database ──────────────────────────────────────────────────────────────

test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,  # All connections share the same in-memory DB
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    """
    Create fresh tables on the shared in-memory engine before each test.
    Drops all tables after the test to ensure full isolation.
    """
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db_session):
    """
    Provides a FastAPI TestClient backed by the in-memory test database.

    - Injects the test db_session via FastAPI's dependency override.
    - Patches init_db() so the lifespan handler does not run create_all()
      on the production SQLite file.
    """
    def override_get_db():
        # Expire all cached objects so each request loads fresh data from the DB.
        # This prevents stale relationship caches when tests make multiple requests
        # through the same shared session.
        db_session.expire_all()
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with patch("app.main.init_db"):
        with TestClient(app) as c:
            yield c

    app.dependency_overrides.clear()



# ─── Shared Helper Payloads ─────────────────────────────────────────────────────

SAMPLE_INCIDENT = {
    "title": "Payment gateway returning 500 errors",
    "description": "All payment requests are failing with HTTP 500. Customers cannot complete purchases.",
    "priority": "HIGH",
    "category": "PAYMENT",
    "reported_by": "ops-team@company.com",
}

SAMPLE_ENGINEER = {
    "name": "Alice Chen",
    "email": "alice.chen@testcompany.com",
    "team": "Platform Engineering",
}
