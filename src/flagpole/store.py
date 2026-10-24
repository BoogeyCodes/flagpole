from __future__ import annotations

from flagpole.models import Flag


class FlagExistsError(Exception):
    pass


class FlagNotFoundError(Exception):
    pass


class FlagStore:
    """In-memory flag storage keyed by flag key. Swap for a database-backed store later."""

    def __init__(self) -> None:
        self._flags: dict[str, Flag] = {}

    def list(self) -> list[Flag]:
        return sorted(self._flags.values(), key=lambda f: f.key)

    def get(self, key: str) -> Flag:
        try:
            return self._flags[key]
        except KeyError:
            raise FlagNotFoundError(key) from None

    def create(self, flag: Flag) -> Flag:
        if flag.key in self._flags:
            raise FlagExistsError(flag.key)
        self._flags[flag.key] = flag
        return flag

    def replace(self, flag: Flag) -> Flag:
        if flag.key not in self._flags:
            raise FlagNotFoundError(flag.key)
        self._flags[flag.key] = flag
        return flag

    def delete(self, key: str) -> None:
        if key not in self._flags:
            raise FlagNotFoundError(key)
        del self._flags[key]
