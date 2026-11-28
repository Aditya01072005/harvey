
import pytest

from fastapi.testclient import TestClient

from sellbird import dashboard as dash
from sellbird.local_dashboard import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        dash, "DB_PATH", tmp_path / "local_test.db"
    )

    original_path = dash.token_store.path

    dash.token_store.configure(
        tmp_path / "dashboard-token"
    )

    token = dash.token_store.get()

    try:
        with TestClient(
            app,
            base_url="http://127.0.0.1:5555",
            headers={
                "Authorization": f"Bearer {token}"
            },
        ) as c:
            yield c
    finally:
        dash.token_store.configure(original_path)


@pytest.mark.parametrize("path", [
    "/api/trulyinbox/connect",
    "/api/settings/test-instantly",
    "/api/sellbird/start",
    "/api/discover/run",
    "/api/outbox/approve-all",
    "/api/sending-mode",
    "/api/sending/resume",
    "/api/settings/env",
    "/api/texts",
    "/api/profile/run",
])
def test_legacy_routes_blocked(client, path):
    response = client.post(path, json={})
    assert response.status_code == 404


def test_local_tasks_available(client):
    response = client.get("/api/local/tasks")

    assert response.status_code == 200
    assert len(response.json()["tasks"]) == 8
    assert response.json()["provider"] == "ollama"


def test_local_worker_running(client):
    response = client.get("/api/local/worker/status")

    assert response.status_code == 200
    assert response.json()["running"] is True


def test_local_storage_available(client):
    response = client.post(
        "/api/local/businesses",
        json={
            "name": "Local Test Business",
            "industry": "Software",
        },
    )

    assert response.status_code == 201

    response = client.get("/api/local/businesses")

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_invalid_token_rejected(client):
    response = client.get(
        "/api/local/businesses",
        headers={"Authorization": "Bearer invalid"},
    )

    assert response.status_code == 401


def test_cross_origin_rejected(client):
    response = client.get(
        "/api/local/businesses",
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403


def test_legacy_get_route_blocked(client):
    response = client.get("/api/companies")

    assert response.status_code == 404


def test_docs_disabled(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
