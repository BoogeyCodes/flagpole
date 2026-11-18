from __future__ import annotations

import argparse
import sys


def run(argv: list[str] | None = None) -> None:
    """
    Entry point for the ``flagpole`` command. Serves the management dashboard (and the JSON API it
    includes) backed by a SQLite database, seeding a few example flags into an empty database.
    """
    parser = argparse.ArgumentParser(
        prog="flagpole",
        description="Serve the flagpole dashboard and API.",
    )
    parser.add_argument("command", nargs="?", default="serve", choices=["serve"], help="what to run")
    parser.add_argument("--db", default="flagpole.db", help="SQLite database file (default: flagpole.db)")
    parser.add_argument("--host", default="127.0.0.1", help="host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="port to bind (default: 8000)")
    parser.add_argument("--no-seed", action="store_true", help="do not seed example flags into an empty database")
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    import uvicorn

    from flagpole.sqlite_store import SqliteFlagStore
    from flagpole.web import create_web_app

    store = SqliteFlagStore(args.db)
    app = create_web_app(store, seed=not args.no_seed)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    run()
