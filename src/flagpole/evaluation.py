from __future__ import annotations

import hashlib

from flagpole.models import Evaluation, Flag


def _bucket(key: str, user_id: str) -> int:
    """
    Map a (flag, user) pair to a stable bucket in ``0..99``.

    Python's built-in ``hash`` is salted per process, so it cannot be used: the same
    user would land in a different bucket after a restart and flip in and out of the
    rollout. A cryptographic digest is stable across processes and machines, which is
    exactly the property a percentage rollout needs.
    """
    digest = hashlib.sha256(f"{key}:{user_id}".encode()).digest()
    # First four bytes are plenty of entropy for a 0-99 bucket.
    return int.from_bytes(digest[:4], "big") % 100


def evaluate(flag: Flag, user_id: str | None) -> Evaluation:
    """Decide whether ``flag`` is on for ``user_id`` and explain why."""
    enabled, reason = _decide(flag, user_id)
    return Evaluation(key=flag.key, user_id=user_id, enabled=enabled, reason=reason)


def _decide(flag: Flag, user_id: str | None) -> tuple[bool, str]:
    if not flag.enabled:
        return False, "flag is disabled"

    if user_id is not None:
        if user_id in flag.disabled_for:
            return False, "user is in the disabled list"
        if user_id in flag.enabled_for:
            return True, "user is in the enabled list"

    if flag.rollout_percentage >= 100:
        return True, "rolled out to everyone"
    if flag.rollout_percentage <= 0:
        return False, "rollout is zero"

    if user_id is None:
        # Without a user there is nothing to bucket on, so a partial rollout cannot apply.
        return False, "anonymous request, partial rollout not applicable"

    bucket = _bucket(flag.key, user_id)
    if bucket < flag.rollout_percentage:
        return True, f"in rollout (bucket {bucket} < {flag.rollout_percentage})"
    return False, f"not in rollout (bucket {bucket} >= {flag.rollout_percentage})"
