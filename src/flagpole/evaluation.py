from __future__ import annotations

import hashlib

from flagpole.models import Evaluation, Flag


def bucket_for(key: str, user_id: str) -> int:
    """
    Map a (flag, user) pair to a stable bucket in ``0..99``.

    Python's built-in ``hash`` is salted per process, so it cannot be used: the same
    user would land in a different bucket after a restart and flip in and out of the
    rollout. A cryptographic digest is stable across processes and machines, which is
    exactly the property a percentage rollout needs.

    Exposed so operators can see exactly which bucket a user falls in when debugging
    why they are (or are not) in a partial rollout.
    """
    digest = hashlib.sha256(f"{key}:{user_id}".encode()).digest()
    # First four bytes are plenty of entropy for a 0-99 bucket.
    return int.from_bytes(digest[:4], "big") % 100


# Backwards-compatible private alias.
_bucket = bucket_for


def rollout_estimate(flag: Flag, user_ids: list[str]) -> float:
    """
    Fraction of ``user_ids`` (0.0-1.0) for whom ``flag`` evaluates on.

    Handy for sanity-checking a rollout against a sample of real user ids before
    bumping the percentage: the result should track ``rollout_percentage`` closely
    for a large, well-distributed sample.
    """
    if not user_ids:
        return 0.0
    enabled = sum(1 for uid in user_ids if evaluate(flag, uid).enabled)
    return enabled / len(user_ids)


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

    bucket = bucket_for(flag.key, user_id)
    if bucket < flag.rollout_percentage:
        return True, f"in rollout (bucket {bucket} < {flag.rollout_percentage})"
    return False, f"not in rollout (bucket {bucket} >= {flag.rollout_percentage})"
