# flagpole

[![CI](https://github.com/BoogeyCodes/flagpole/actions/workflows/ci.yml/badge.svg)](https://github.com/BoogeyCodes/flagpole/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A feature-flag service built with FastAPI. Define flags, control who they're on for, and roll
them out to a **deterministic** percentage of users — the same user always gets the same answer, so a
gradual rollout never flickers. It ships a **management dashboard** on top of the JSON API, with a
SQLite-backed store so flags persist.

```bash
# turn a feature on for 40% of users
curl -X POST localhost:8000/api/flags \
  -H 'Content-Type: application/json' \
  -d '{"key":"new-checkout","rollout_percentage":40}'

curl 'localhost:8000/api/flags/new-checkout/evaluate?user_id=ann'
# {"key":"new-checkout","user_id":"ann","enabled":true,"reason":"in rollout (bucket 37 < 40)"}
```

## Why

Feature flags let you ship code dark and turn it on gradually. The part teams get wrong is the
**percentage rollout**: if "is this user in the 40%?" is answered with a random number or a
process-salted hash, a user flips in and out of the feature on every request or after every restart.
flagpole answers it with a stable hash of the flag key and user id, so a user's membership in a
rollout is fixed, and raising the percentage only ever adds users, never removes them. That
monotonicity is a property the test suite checks directly.

The evaluation logic is the visible part: a clean REST API with the stable bucketing at its core,
now wrapped in a dashboard for the people who actually flip the flags.

## Dashboard

`flagpole serve` starts the management console (and the API it includes) on a SQLite database:

![flagpole dashboard](docs/dashboard.png)

- A **flags overview** — status, a rollout bar and override counts per flag, with summary tiles.
- **Create and edit** flags from a form: description, the master switch, the rollout percentage, and
  the always-on / always-off user lists.
- An **evaluate tester** — type a user id and see ON/OFF, the reason, and *which 0–99 bucket* they
  fall in relative to the rollout threshold, so a partial rollout is no longer a black box.
- A **rollout simulator** — evaluate a cohort of synthetic users and watch the measured percentage
  track the configured target, the quickest way to sanity-check a rollout before raising it.

```bash
pip install -e ".[web]"
flagpole serve --db flagpole.db     # dashboard + API on http://127.0.0.1:8000
```

The store is a `FlagStore` interface, so the dashboard and API run unchanged on the in-memory store
(used in tests) or the persistent `SqliteFlagStore`.

## How a flag is evaluated

Rules are applied in this order; the first that matches wins:

1. **Master switch** — if the flag is `enabled: false`, it is off for everyone.
2. **Disabled list** — users in `disabled_for` are always off.
3. **Enabled list** — users in `enabled_for` are always on.
4. **Rollout** — otherwise the user's stable bucket (`0–99`) is compared to `rollout_percentage`.
   `100` is everyone, `0` is no one, and an anonymous request (no `user_id`) is on only at `100`.

The bucket is `sha256(key + ":" + user_id) mod 100`. A cryptographic digest is used precisely because
Python's built-in `hash()` is salted per process and would not be stable across restarts.

## API

```
GET    /health                              liveness
GET    /api/flags                           list all flags
POST   /api/flags                           create a flag
GET    /api/flags/{key}                     fetch one
PUT    /api/flags/{key}                     replace one
DELETE /api/flags/{key}                     delete one
GET    /api/flags/{key}/evaluate?user_id=   evaluate for a user (user_id optional)
GET    /docs                                interactive Swagger UI
```

A flag:

```json
{
  "key": "new-checkout",
  "description": "gradual rollout of the redesigned checkout",
  "enabled": true,
  "rollout_percentage": 40,
  "enabled_for": ["qa-team-lead"],
  "disabled_for": ["customer-who-opted-out"]
}
```

Keys are lowercase slugs (`^[a-z0-9][a-z0-9_-]{1,63}$`); `rollout_percentage` is validated to `0–100`
by Pydantic, so bad input returns `422` automatically.

## Running

```bash
pip install -e ".[web]"
flagpole serve --db flagpole.db   # dashboard + API on http://127.0.0.1:8000, docs at /docs
# API only, in-memory: uvicorn flagpole.app:app --reload
```

A `Dockerfile` is included; it serves the dashboard and keeps the SQLite database on a `/data` volume.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

Forty-five tests. The evaluation logic is unit-tested in isolation — rule precedence, determinism,
monotonicity in the percentage, and that a 30% rollout lands roughly 30% of 2,000 users on. The API
is tested end to end with FastAPI's `TestClient`: CRUD, duplicate and not-found handling, key and
percentage validation, and the evaluate endpoint reflecting lists and rollout. The `SqliteFlagStore`
is tested for round-trips, duplicate/not-found handling and persistence across connections, and the
dashboard through the `TestClient`: listing, create/edit/delete via forms, seeding, the evaluate
tester and the rollout simulator.

## Project layout

```
src/flagpole
├── app.py            FastAPI JSON API and routes; store injected for testability
├── web.py            the management dashboard (Jinja) over the same store
├── templates/        dashboard HTML (base, index, flag detail)
├── evaluation.py     the pure decision logic and the stable bucketing hash
├── models.py         Pydantic models with validation
├── store.py          in-memory flag store and the FlagStore interface
├── sqlite_store.py   persistent SQLite-backed store (same interface)
└── main.py           CLI entry point: `flagpole serve`
tests/                pytest: evaluation, API, SQLite store and dashboard tests
```

## Design notes

- **The store is injected.** `create_app(store)` takes a store, and routes depend on it through
  FastAPI's dependency system, so each test runs against a fresh store with no shared state.
- **Evaluation is pure.** `evaluate(flag, user_id)` has no I/O, which is why its properties can be
  tested exhaustively and cheaply.
- **The store is an interface.** `SqliteFlagStore` and the in-memory `FlagStore` implement the same
  small surface, so the API and dashboard don't change when persistence does — and a PostgreSQL or
  Redis store would drop in the same way.
- **The dashboard reuses the engine.** It renders HTML over the exact same `evaluate`, `bucket_for`
  and `rollout_estimate` functions the API uses, so the tester and simulator show real decisions,
  not a re-implementation.

## Where it would go next

- A PostgreSQL or Redis store behind the same `FlagStore` interface for multi-instance deployments.
- Audit history: who changed a flag and when.
- Multiple environments (dev / staging / prod) per flag.
- Bulk evaluation for a user across all flags in one request.

## License

MIT
