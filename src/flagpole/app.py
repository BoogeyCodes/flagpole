from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse

from flagpole import __version__
from flagpole.evaluation import evaluate
from flagpole.models import Evaluation, Flag, FlagCreate, FlagUpdate
from flagpole.store import FlagExistsError, FlagNotFoundError, FlagStore


def get_store() -> FlagStore:  # overridden in tests and at startup
    raise NotImplementedError


def create_app(store: FlagStore | None = None) -> FastAPI:
    """Build the app with an injected store, so tests get a fresh one per case."""
    app = FastAPI(
        title="flagpole",
        version=__version__,
        description="A small feature-flag service with deterministic percentage rollouts.",
    )
    the_store = store or FlagStore()
    app.dependency_overrides[get_store] = lambda: the_store

    @app.exception_handler(FlagNotFoundError)
    async def _not_found(_, exc: FlagNotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": f"No flag with key '{exc.args[0]}'."})

    @app.get("/health", include_in_schema=False)
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/flags", response_model=list[Flag], tags=["flags"])
    async def list_flags(s: FlagStore = Depends(get_store)) -> list[Flag]:
        return s.list()

    @app.post("/api/flags", response_model=Flag, status_code=201, tags=["flags"])
    async def create_flag(body: FlagCreate, s: FlagStore = Depends(get_store)) -> Flag:
        flag = Flag(**body.model_dump())
        try:
            return s.create(flag)
        except FlagExistsError:
            raise HTTPException(status_code=409, detail=f"Flag '{flag.key}' already exists.") from None

    @app.get("/api/flags/{key}", response_model=Flag, tags=["flags"])
    async def get_flag(key: str, s: FlagStore = Depends(get_store)) -> Flag:
        return s.get(key)

    @app.put("/api/flags/{key}", response_model=Flag, tags=["flags"])
    async def update_flag(key: str, body: FlagUpdate, s: FlagStore = Depends(get_store)) -> Flag:
        return s.replace(Flag(key=key, **body.model_dump()))

    @app.delete("/api/flags/{key}", status_code=204, tags=["flags"])
    async def delete_flag(key: str, s: FlagStore = Depends(get_store)) -> None:
        s.delete(key)

    @app.get("/api/flags/{key}/evaluate", response_model=Evaluation, tags=["evaluate"])
    async def evaluate_flag(key: str, user_id: str | None = None, s: FlagStore = Depends(get_store)) -> Evaluation:
        return evaluate(s.get(key), user_id)

    return app


app = create_app()
