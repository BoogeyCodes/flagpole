# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- `bucket_for(key, user_id)` is now public — operators can see exactly which
  0-99 bucket a user falls in when debugging a partial rollout.
- `rollout_estimate(flag, user_ids)` — the fraction of a sample of users for whom
  a flag evaluates on, to sanity-check a rollout before raising the percentage.

## [0.1.0]

### Added
- Feature-flag model and in-memory store with create/read/update/delete.
- Deterministic percentage rollouts hashed per (flag, user), stable across
  processes.
- Enabled/disabled allow- and deny-lists and a master switch.
- FastAPI service with an `/evaluate` endpoint that explains each decision.
