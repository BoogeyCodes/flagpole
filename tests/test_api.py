from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from flagpole.app import create_app
from flagpole.store import FlagStore


@pytest.fixture
def client() -> TestClient:
    # A fresh store per test keeps cases isolated.
    return TestClient(create_app(FlagStore()))


def make(client: TestClient, key: str, **over) -> dict:
    body = {"key": key, "description": "test flag", **over}
    response = client.post("/api/flags", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_list_get_roundtrip(client: TestClient):
    make(client, "new-dashboard", rollout_percentage=25)
    make(client, "beta-banner", enabled=False)

    listed = client.get("/api/flags").json()
    assert [f["key"] for f in listed] == ["beta-banner", "new-dashboard"]  # sorted by key

    one = client.get("/api/flags/new-dashboard").json()
    assert one["rollout_percentage"] == 25


def test_create_rejects_duplicate(client: TestClient):
    make(client, "dup")
    again = client.post("/api/flags", json={"key": "dup"})
    assert again.status_code == 409


@pytest.mark.parametrize("key", ["Has Space", "UPPER", "a", "x" * 70, "bad!char"])
def test_create_validates_key(client: TestClient, key: str):
    response = client.post("/api/flags", json={"key": key})
    assert response.status_code == 422


def test_rollout_percentage_is_bounded(client: TestClient):
    assert client.post("/api/flags", json={"key": "k", "rollout_percentage": 150}).status_code == 422
    assert client.post("/api/flags", json={"key": "k", "rollout_percentage": -1}).status_code == 422


def test_update_and_delete(client: TestClient):
    make(client, "feature-x", rollout_percentage=10)

    updated = client.put("/api/flags/feature-x", json={"rollout_percentage": 90, "description": "wider"})
    assert updated.status_code == 200
    assert updated.json()["rollout_percentage"] == 90

    assert client.delete("/api/flags/feature-x").status_code == 204
    assert client.get("/api/flags/feature-x").status_code == 404
    assert client.put("/api/flags/feature-x", json={}).status_code == 404


def test_evaluate_endpoint_reflects_lists_and_rollout(client: TestClient):
    make(client, "checkout-v2", rollout_percentage=0, enabled_for=["ann"], disabled_for=["bob"])

    ann = client.get("/api/flags/checkout-v2/evaluate", params={"user_id": "ann"}).json()
    bob = client.get("/api/flags/checkout-v2/evaluate", params={"user_id": "bob"}).json()
    anon = client.get("/api/flags/checkout-v2/evaluate").json()

    assert ann["enabled"] is True and "enabled list" in ann["reason"]
    assert bob["enabled"] is False and "disabled list" in bob["reason"]
    assert anon["enabled"] is False


def test_evaluate_unknown_flag_is_404(client: TestClient):
    assert client.get("/api/flags/nope/evaluate").status_code == 404


def test_health(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}
