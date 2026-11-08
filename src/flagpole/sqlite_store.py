from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterable

from flagpole.models import Flag
from flagpole.store import FlagExistsError, FlagNotFoundError

_SCHEMA = """
CREATE TABLE IF NOT EXISTS flags (
    key                TEXT PRIMARY KEY,
    description        TEXT    NOT NULL DEFAULT '',
    enabled            INTEGER NOT NULL DEFAULT 1,
    rollout_percentage INTEGER NOT NULL DEFAULT 0,
    enabled_for        TEXT    NOT NULL DEFAULT '[]',
    disabled_for       TEXT    NOT NULL DEFAULT '[]'
);
"""


class SqliteFlagStore:
    """
    A persistent :class:`~flagpole.store.FlagStore` drop-in backed by SQLite.

    It exposes the same ``list``/``get``/``create``/``replace``/``delete`` surface as the in-memory
    store, so the API and the dashboard work against either. The list fields (``enabled_for`` and
    ``disabled_for``) are stored as JSON text. A single connection is shared across threads
    (``check_same_thread=False``) and guarded by a re-entrant lock, which is what a threaded ASGI
    server needs.
    """

    def __init__(self, path: str = ":memory:") -> None:
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(_SCHEMA)
            self._conn.commit()

    @staticmethod
    def _to_flag(row: sqlite3.Row) -> Flag:
        return Flag(
            key=row["key"],
            description=row["description"],
            enabled=bool(row["enabled"]),
            rollout_percentage=row["rollout_percentage"],
            enabled_for=json.loads(row["enabled_for"]),
            disabled_for=json.loads(row["disabled_for"]),
        )

    @staticmethod
    def _params(flag: Flag) -> tuple:
        return (
            flag.key,
            flag.description,
            1 if flag.enabled else 0,
            flag.rollout_percentage,
            json.dumps(flag.enabled_for),
            json.dumps(flag.disabled_for),
        )

    def list(self) -> list[Flag]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM flags ORDER BY key").fetchall()
        return [self._to_flag(row) for row in rows]

    def get(self, key: str) -> Flag:
        with self._lock:
            row = self._conn.execute("SELECT * FROM flags WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise FlagNotFoundError(key)
        return self._to_flag(row)

    def create(self, flag: Flag) -> Flag:
        with self._lock:
            exists = self._conn.execute("SELECT 1 FROM flags WHERE key = ?", (flag.key,)).fetchone()
            if exists is not None:
                raise FlagExistsError(flag.key)
            self._conn.execute(
                "INSERT INTO flags (key, description, enabled, rollout_percentage, enabled_for, disabled_for)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                self._params(flag),
            )
            self._conn.commit()
        return flag

    def replace(self, flag: Flag) -> Flag:
        with self._lock:
            cursor = self._conn.execute(
                "UPDATE flags SET description = ?, enabled = ?, rollout_percentage = ?,"
                " enabled_for = ?, disabled_for = ? WHERE key = ?",
                (
                    flag.description,
                    1 if flag.enabled else 0,
                    flag.rollout_percentage,
                    json.dumps(flag.enabled_for),
                    json.dumps(flag.disabled_for),
                    flag.key,
                ),
            )
            if cursor.rowcount == 0:
                raise FlagNotFoundError(flag.key)
            self._conn.commit()
        return flag

    def delete(self, key: str) -> None:
        with self._lock:
            cursor = self._conn.execute("DELETE FROM flags WHERE key = ?", (key,))
            if cursor.rowcount == 0:
                raise FlagNotFoundError(key)
            self._conn.commit()

    def seed(self, flags: Iterable[Flag]) -> None:
        """Insert any of ``flags`` whose key is not already present. Used to populate a fresh store."""
        for flag in flags:
            try:
                self.create(flag)
            except FlagExistsError:
                continue
