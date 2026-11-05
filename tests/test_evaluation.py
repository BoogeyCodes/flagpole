from __future__ import annotations

from flagpole.evaluation import bucket_for, evaluate, rollout_estimate
from flagpole.models import Flag


def flag(**over) -> Flag:
    base = dict(key="checkout-v2", description="", enabled=True, rollout_percentage=0, enabled_for=[], disabled_for=[])
    base.update(over)
    return Flag(**base)


def test_master_switch_off_beats_everything():
    f = flag(enabled=False, rollout_percentage=100, enabled_for=["ann"])
    result = evaluate(f, "ann")
    assert result.enabled is False
    assert "disabled" in result.reason


def test_disabled_list_beats_enabled_list_and_rollout():
    f = flag(rollout_percentage=100, enabled_for=["ann"], disabled_for=["ann"])
    assert evaluate(f, "ann").enabled is False


def test_enabled_list_overrides_zero_rollout():
    f = flag(rollout_percentage=0, enabled_for=["ann"])
    result = evaluate(f, "ann")
    assert result.enabled is True
    assert "enabled list" in result.reason


def test_full_and_zero_rollout():
    assert evaluate(flag(rollout_percentage=100), "anyone").enabled is True
    assert evaluate(flag(rollout_percentage=0), "anyone").enabled is False


def test_rollout_is_deterministic_per_user():
    f = flag(rollout_percentage=50)
    first = evaluate(f, "user-123").enabled
    again = evaluate(f, "user-123").enabled
    assert first == again  # same answer every time, no process-salted hashing


def test_rollout_is_monotonic_in_percentage():
    # A user enabled at X% must stay enabled at every higher percentage.
    user = "user-123"
    enabled_at = next(p for p in range(0, 101) if evaluate(flag(rollout_percentage=p), user).enabled)
    for p in range(enabled_at, 101):
        assert evaluate(flag(rollout_percentage=p), user).enabled is True


def test_rollout_distribution_is_roughly_the_percentage():
    f = flag(rollout_percentage=30)
    users = [f"user-{i}" for i in range(2000)]
    on = sum(evaluate(f, u).enabled for u in users)
    # 30% of 2000 is 600; allow a generous band for hashing variance.
    assert 500 <= on <= 700


def test_anonymous_gets_partial_rollout_off_but_full_rollout_on():
    assert evaluate(flag(rollout_percentage=50), None).enabled is False
    assert evaluate(flag(rollout_percentage=100), None).enabled is True


def test_bucket_for_is_stable_and_in_range():
    b = bucket_for("checkout-v2", "user-123")
    assert 0 <= b < 100
    assert bucket_for("checkout-v2", "user-123") == b  # deterministic


def test_rollout_estimate_tracks_the_percentage():
    f = flag(rollout_percentage=40)
    users = [f"user-{i}" for i in range(2000)]
    fraction = rollout_estimate(f, users)
    assert 0.33 <= fraction <= 0.47  # ~0.40 with hashing variance
    assert rollout_estimate(f, []) == 0.0
