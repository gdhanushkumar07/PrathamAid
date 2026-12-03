import os
from uuid import uuid4

import pytest


@pytest.fixture
def firestore_emulator(monkeypatch):
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        pytest.skip("Set FIRESTORE_EMULATOR_HOST to run Firestore integration tests")

    from app.core.config import settings
    from app.db.database import get_client

    monkeypatch.setattr(settings, "firestore_project", f"demo-test-{uuid4().hex[:12]}")
    monkeypatch.setattr(settings, "seed_demo_data", True)
    get_client.cache_clear()
    yield
    get_client.cache_clear()
