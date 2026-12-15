import pytest
from fastapi.testclient import TestClient

from backend.api.deps import get_store
from backend.core.conversations.store import ConversationStore
from backend.main import app


@pytest.fixture
def client(tmp_path):
    """A test client whose routes use a fresh, empty store in a temp folder."""
    store = ConversationStore(tmp_path)
    app.dependency_overrides[get_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()  # do not leak the fake store to other tests


def test_create_returns_201_with_size(client):
    res = client.post("/api/conversations", json={"title": "Hi"})
    assert res.status_code == 201
    assert res.json()["size_bytes"] > 0


def test_list_returns_size(client):
    # Create a conversation first
    client.post("/api/conversations", json={"title": "Hi"})
    res = client.get("/api/conversations")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["size_bytes"] > 0


def test_get_returns_size(client):
    # Create a conversation first
    create_res = client.post("/api/conversations", json={"title": "Hi"})
    conv_id = create_res.json()["id"]
    res = client.get(f"/api/conversations/{conv_id}")
    assert res.status_code == 200
    assert "messages" in res.json()
    assert res.json()["size_bytes"] > 0


def test_unknown_id_returns_404(client):
    missing_id = "0" * 32  # a valid-looking but non-existent ID
    res = client.get(f"/api/conversations/{missing_id}")
    assert res.status_code == 404
