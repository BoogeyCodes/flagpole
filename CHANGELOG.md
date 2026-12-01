# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.2.0]

### Added
- **Management dashboard** (`flagpole serve`) rendered with Jinja over the same store and engine:
  a flags overview with summary tiles and rollout bars; create / edit / delete via forms; an
  **evaluate tester** that shows ON/OFF, the reason and the user's 0–99 bucket against the rollout
  threshold; and a **rollout simulator** that measures a synthetic cohort against the target.
- **`SqliteFlagStore`** — a persistent, thread-safe SQLite store implementing the `FlagStore`
  interface, so flags survive restarts; the API and dashboard are unchanged by it.
- `flagpole serve [--db PATH] [--host] [--port] [--no-seed]` CLI; a fresh database is seeded with a
  few example flags.
- A `web` optional-dependency extra (Jinja2, python-multipart) and a `Dockerfile` that serves the
  dashboard with the database on a `/data` volume.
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
