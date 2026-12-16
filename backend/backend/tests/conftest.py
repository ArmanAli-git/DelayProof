import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import Base, get_db

# Shared SQLite in-memory engine for test suite
test_engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

# Create all database tables
Base.metadata.create_all(bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Set default override for app
app.dependency_overrides[get_db] = override_get_db

# Global TestClient instance available for direct import
client = TestClient(app)


@pytest.fixture(autouse=True)
def default_environment(monkeypatch):
    """Ensure clean default environment for every test."""
    monkeypatch.setenv("DEMO_MODE", "False")
    monkeypatch.setenv("RAILRADAR_API_KEY", "test_key_12345")


@pytest.fixture(scope="session")
def test_db():
    return TestingSessionLocal


@pytest.fixture(scope="function")
def test_client():
    return client
