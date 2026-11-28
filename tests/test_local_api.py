
import pytest

from fastapi.testclient import TestClient
from unittest.mock import AsyncMock

import sellbird.dashboard as dash


BASE = "/api/local"
ORIGIN = "http://127.0.0.1:5555"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        dash, "DB_PATH", tmp_path / "test_local.db"
    )

    original_token_path = dash.token_store.path

    dash.token_store.configure(
        tmp_path / "dashboard-token"
    )

    token = dash.token_store.get()

    try:
        with TestClient(
            dash.app,
            base_url=ORIGIN,
            headers={
                "Authorization": f"Bearer {token}"
            },
        ) as c:

            worker = dash.app.state.local_worker

            # Prevent real AI inference during API tests.
            monkeypatch.setattr(
                worker,
                "execute_job",
                AsyncMock(return_value={
                    "test_result": True
                }),
            )

            yield c

    finally:
        dash.token_store.configure(
            original_token_path
        )


def create_business(client):
    response = client.post(
        f"{BASE}/businesses",
        json={
            "name": "Demo AI Solutions",
            "industry": "Software",
            "description": "Inventory AI software",
        },
    )

    assert response.status_code == 201
    return response.json()


def create_product(client, business_id):
    response = client.post(
        f"{BASE}/businesses/{business_id}/products",
        json={
            "name": "Inventory AI",
            "description": "Inventory forecasting",
            "benefits": ["Reduce stockouts"],
        },
    )

    assert response.status_code == 201
    return response.json()


def create_prospect(client, product_id):
    response = client.post(
        f"{BASE}/products/{product_id}/prospects",
        json={
            "company_name": "Demo Retail Group",
            "website": "https://example.com",
            "source_text": "Operates 25 retail stores.",
        },
    )

    assert response.status_code == 201
    return response.json()


# =========================
# Authentication
# =========================

def test_local_api_requires_token(client):
    response = client.get(
        f"{BASE}/businesses",
        headers={"Authorization": "Bearer invalid"},
    )

    assert response.status_code == 401


def test_cross_origin_rejected(client):
    response = client.get(
        f"{BASE}/businesses",
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403


def test_invalid_host_rejected(client):
    response = client.get(
        f"{BASE}/businesses",
        headers={"Host": "evil.example"},
    )

    assert response.status_code == 400


# =========================
# Business management
# =========================

def test_create_and_list_business(client):
    business = create_business(client)

    response = client.get(f"{BASE}/businesses")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == business["id"]


def test_get_business(client):
    business = create_business(client)

    response = client.get(
        f"{BASE}/businesses/{business['id']}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Demo AI Solutions"


def test_missing_business(client):
    response = client.get(
        f"{BASE}/businesses/nonexistent"
    )

    assert response.status_code == 404


def test_invalid_business(client):
    response = client.post(
        f"{BASE}/businesses",
        json={"name": ""},
    )

    assert response.status_code == 422


# =========================
# Product management
# =========================

def test_create_and_list_products(client):
    business = create_business(client)
    product = create_product(client, business["id"])

    response = client.get(
        f"{BASE}/businesses/{business['id']}/products"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == product["id"]


def test_product_isolation(client):
    first = create_business(client)
    second = create_business(client)

    create_product(client, first["id"])

    response = client.get(
        f"{BASE}/businesses/{second['id']}/products"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_empty_icp(client):
    business = create_business(client)
    product = create_product(client, business["id"])

    response = client.get(
        f"{BASE}/products/{product['id']}/icp"
    )

    assert response.status_code == 200
    assert response.json()["icp"] is None


# =========================
# Prospect management
# =========================

def test_create_and_list_prospects(client):
    business = create_business(client)
    product = create_product(client, business["id"])
    prospect = create_prospect(client, product["id"])

    response = client.get(
        f"{BASE}/products/{product['id']}/prospects"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == prospect["id"]


def test_cross_product_prospect_access(client):
    business = create_business(client)

    first = create_product(client, business["id"])
    second = create_product(client, business["id"])

    prospect = create_prospect(client, first["id"])

    response = client.get(
        f"{BASE}/products/{second['id']}"
        f"/prospects/{prospect['id']}"
    )

    assert response.status_code == 404


# =========================
# AI jobs
# =========================

def test_supported_tasks(client):
    response = client.get(f"{BASE}/tasks")

    assert response.status_code == 200
    assert len(response.json()["tasks"]) == 8
    assert response.json()["provider"] == "ollama"


def test_worker_status(client):
    response = client.get(f"{BASE}/worker/status")

    assert response.status_code == 200
    assert response.json()["running"] is True
    assert response.json()["execution_mode"] == "sequential"


def test_enqueue_and_get_job(client):
    business = create_business(client)

    response = client.post(
        f"{BASE}/jobs",
        json={
            "task": "business_profile",
            "business_id": business["id"],
        },
    )

    assert response.status_code == 202

    job = response.json()

    response = client.get(
        f"{BASE}/jobs/{job['id']}"
    )

    assert response.status_code == 200
    assert response.json()["id"] == job["id"]


def test_invalid_job_task(client):
    response = client.post(
        f"{BASE}/jobs",
        json={"task": "invalid_task"},
    )

    assert response.status_code == 400


def test_missing_job(client):
    response = client.get(
        f"{BASE}/jobs/nonexistent"
    )

    assert response.status_code == 404


# =========================
# Evidence status
# =========================

def test_evidence_status(client):
    business = create_business(client)
    product = create_product(client, business["id"])
    prospect = create_prospect(client, product["id"])

    response = client.get(
        f"{BASE}/products/{product['id']}"
        f"/prospects/{prospect['id']}/evidence/status"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["indexed_chunks"] == 0
    assert data["cached_text_available"] is True
    assert data["offline_ready"] is False


# =========================
# Deletion
# =========================

def test_delete_prospect(client):
    business = create_business(client)
    product = create_product(client, business["id"])
    prospect = create_prospect(client, product["id"])

    path = (
        f"{BASE}/products/{product['id']}"
        f"/prospects/{prospect['id']}"
    )

    assert client.delete(path).status_code == 200
    assert client.get(path).status_code == 404


def test_delete_product(client):
    business = create_business(client)
    product = create_product(client, business["id"])

    response = client.delete(
        f"{BASE}/businesses/{business['id']}"
        f"/products/{product['id']}"
    )

    assert response.status_code == 200

    assert client.get(
        f"{BASE}/products/{product['id']}"
    ).status_code == 404


def test_delete_business(client):
    business = create_business(client)

    path = f"{BASE}/businesses/{business['id']}"

    assert client.delete(path).status_code == 200
    assert client.get(path).status_code == 404


def test_delete_business_with_active_job(client):
    business = create_business(client)
    business_id = business["id"]

    response = client.post(
        f"{BASE}/jobs",
        json={
            "task": "business_profile",
            "business_id": business_id,
        },
    )

    assert response.status_code == 202

    job = response.json()

    response = client.get(
        f"{BASE}/jobs/{job['id']}"
    )

    status = response.json()["status"]

    if status in ("queued", "running"):
        response = client.delete(
            f"{BASE}/businesses/{business_id}"
        )

        if response.status_code == 409:
            assert client.get(
                f"{BASE}/businesses/{business_id}"
            ).status_code == 200
        else:
            # The mocked job may finish before deletion.
            assert response.status_code == 200
    else:
        assert status == "completed"
