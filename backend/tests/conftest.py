"""Shared test client: in-memory store, in-memory checkpointer, demo fixtures."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("STORE_BACKEND", "memory")
os.environ.setdefault("CHECKPOINT_BACKEND", "memory")
os.environ.setdefault("LLM_PROVIDER", "template")
os.environ.pop("DATABASE_URL", None)


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def runtime(client):
    return client.app.state.runtime
