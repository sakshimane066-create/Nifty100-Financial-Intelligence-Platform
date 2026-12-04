"""Shared fixture for the API tests."""

import pytest
from fastapi.testclient import TestClient

from src.api.main import app


@pytest.fixture(scope="module")
def client(conn):
    """TestClient bound to the FastAPI app (the `conn` fixture guarantees the database exists)."""
    return TestClient(app)
