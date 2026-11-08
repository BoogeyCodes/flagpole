from __future__ import annotations

import pytest

from flagpole.models import Flag
from flagpole.sqlite_store import SqliteFlagStore
from flagpole.store import FlagExistsError, FlagNotFoundError


@pytest.fixture
def store() -> SqliteFlagStore:
    return SqliteFlagStore(":memory:")


def make(**over) -> Flag:
    base = {"key": "feature", "description": "a flag"}
    base.update(over)
    return Flag(**base)


def test_create_and_get_roundtrip(store: SqliteFlagStore):
    store.create(make(key="new-ui", rollout_percentage=40, enabled_for=["alice"], disabled_for=["bot"]))
    got = store.get("new-ui")
    assert got.rollout_percentage == 40
    assert got.enabled_for == ["alice"]
    assert got.disabled_for == ["bot"]
    assert got.enabled is True


def test_list_is_sorted_by_key(store: SqliteFlagStore):
    store.create(make(key="zebra"))
    store.create(make(key="alpha"))
    store.create(make(key="mango"))
    assert [f.key for f in store.list()] == ["alpha", "mango", "zebra"]


def test_create_rejects_duplicate(store: SqliteFlagStore):
    store.create(make(key="dup"))
    with pytest.raises(FlagExistsError):
        store.create(make(key="dup"))


def test_get_missing_raises(store: SqliteFlagStore):
    with pytest.raises(FlagNotFoundError):
        store.get("nope")


def test_replace_updates_fields(store: SqliteFlagStore):
    store.create(make(key="f", rollout_percentage=10, enabled=True))
    store.replace(make(key="f", rollout_percentage=90, enabled=False, description="changed"))
    got = store.get("f")
    assert got.rollout_percentage == 90
    assert got.enabled is False
    assert got.description == "changed"


def test_replace_missing_raises(store: SqliteFlagStore):
    with pytest.raises(FlagNotFoundError):
        store.replace(make(key="ghost"))


def test_delete_removes_flag(store: SqliteFlagStore):
    store.create(make(key="temp"))
    store.delete("temp")
    with pytest.raises(FlagNotFoundError):
        store.get("temp")


def test_delete_missing_raises(store: SqliteFlagStore):
    with pytest.raises(FlagNotFoundError):
        store.delete("ghost")


def test_persists_across_connections(tmp_path):
    path = str(tmp_path / "flags.db")
    first = SqliteFlagStore(path)
    first.create(make(key="persisted", rollout_percentage=55, enabled_for=["x", "y"]))

    reopened = SqliteFlagStore(path)
    got = reopened.get("persisted")
    assert got.rollout_percentage == 55
    assert got.enabled_for == ["x", "y"]


def test_seed_only_inserts_missing(store: SqliteFlagStore):
    store.create(make(key="keep", description="original"))
    store.seed([make(key="keep", description="should not overwrite"), make(key="fresh")])
    assert store.get("keep").description == "original"
    assert store.get("fresh").key == "fresh"


def test_api_works_against_sqlite_store():
    # The JSON API is storage-agnostic: it behaves the same on the SQLite store.
    from fastapi.testclient import TestClient

    from flagpole.app import create_app

    client = TestClient(create_app(SqliteFlagStore(":memory:")))
    created = client.post("/api/flags", json={"key": "sql-flag", "rollout_percentage": 20})
    assert created.status_code == 201
    assert client.get("/api/flags/sql-flag").json()["rollout_percentage"] == 20
    assert client.get("/api/flags").json()[0]["key"] == "sql-flag"
