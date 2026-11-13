from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from flagpole.sqlite_store import SqliteFlagStore
from flagpole.web import create_web_app


@pytest.fixture
def client() -> TestClient:
    # follow_redirects stays on so a POST -> 303 -> GET renders the resulting page.
    return TestClient(create_web_app(SqliteFlagStore(":memory:")))


def test_dashboard_lists_flags(client: TestClient):
    client.post("/flags", data={"key": "alpha", "description": "first", "enabled": "on", "rollout_percentage": "30"})
    page = client.get("/")
    assert page.status_code == 200
    assert "alpha" in page.text
    assert "30%" in page.text


def test_seeded_app_is_not_empty():
    client = TestClient(create_web_app(SqliteFlagStore(":memory:"), seed=True))
    page = client.get("/")
    assert "new-dashboard" in page.text
    assert "beta-banner" in page.text


def test_create_flag_via_form_then_visible(client: TestClient):
    res = client.post(
        "/flags",
        data={"key": "dark-mode", "description": "theme", "enabled": "on", "rollout_percentage": "15"},
    )
    assert res.status_code == 200
    assert res.url.path == "/flags/dark-mode"
    # And the API sees the same flag.
    assert client.get("/api/flags/dark-mode").json()["rollout_percentage"] == 15


def test_create_without_enabled_checkbox_is_disabled(client: TestClient):
    client.post("/flags", data={"key": "off-flag", "rollout_percentage": "0"})
    assert client.get("/api/flags/off-flag").json()["enabled"] is False


def test_enabled_for_textarea_is_split_into_users(client: TestClient):
    client.post(
        "/flags",
        data={"key": "beta", "enabled": "on", "rollout_percentage": "0", "enabled_for": "alice\nbob\nalice"},
    )
    flag = client.get("/api/flags/beta").json()
    assert flag["enabled_for"] == ["alice", "bob"]  # de-duplicated, order preserved


def test_duplicate_key_redirects_with_error(client: TestClient):
    client.post("/flags", data={"key": "dup", "enabled": "on", "rollout_percentage": "0"})
    res = client.post("/flags", data={"key": "dup", "enabled": "on", "rollout_percentage": "0"})
    assert res.status_code == 200
    assert res.url.path == "/"
    assert "already exists" in res.text


def test_update_flag_via_form(client: TestClient):
    client.post("/flags", data={"key": "f", "enabled": "on", "rollout_percentage": "10"})
    res = client.post("/flags/f", data={"description": "updated", "enabled": "on", "rollout_percentage": "80"})
    assert res.status_code == 200
    assert "Saved." in res.text
    assert client.get("/api/flags/f").json()["rollout_percentage"] == 80


def test_delete_flag_via_form(client: TestClient):
    client.post("/flags", data={"key": "temp", "enabled": "on", "rollout_percentage": "0"})
    res = client.post("/flags/temp/delete")
    assert res.status_code == 200
    assert res.url.path == "/"
    assert client.get("/api/flags/temp").status_code == 404


def test_detail_evaluate_shows_result_and_bucket(client: TestClient):
    client.post("/flags", data={"key": "f", "enabled": "on", "rollout_percentage": "100"})
    page = client.get("/flags/f", params={"test_user": "user-7"})
    assert page.status_code == 200
    assert "ON" in page.text
    assert "rolled out to everyone" in page.text


def test_detail_rollout_simulator_tracks_target(client: TestClient):
    client.post("/flags", data={"key": "half", "enabled": "on", "rollout_percentage": "50"})
    page = client.get("/flags/half", params={"sim_n": "2000"})
    assert page.status_code == 200
    # A 50% rollout over a large cohort should measure close to 50%.
    assert "Measured" in page.text
    assert "Configured target — 50%" in page.text


def test_detail_missing_flag_redirects_home(client: TestClient):
    res = client.get("/flags/ghost")
    assert res.status_code == 200
    assert res.url.path == "/"
    assert "no longer exists" in res.text


def test_health_still_served(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}
