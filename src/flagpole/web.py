from __future__ import annotations

import contextlib
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from flagpole.app import create_app
from flagpole.evaluation import bucket_for, evaluate, rollout_estimate
from flagpole.models import Flag
from flagpole.store import FlagExistsError, FlagNotFoundError, FlagStore

_TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def _parse_user_list(raw: str) -> list[str]:
    """Split a textarea of user ids (newline- or comma-separated) into a clean list."""
    parts: list[str] = []
    for line in raw.replace(",", "\n").splitlines():
        user = line.strip()
        if user and user not in parts:
            parts.append(user)
    return parts


def _summary(flags: list[Flag]) -> dict[str, int]:
    return {
        "total": len(flags),
        "enabled": sum(1 for f in flags if f.enabled),
        "full": sum(1 for f in flags if f.enabled and f.rollout_percentage >= 100),
        "partial": sum(1 for f in flags if f.enabled and 0 < f.rollout_percentage < 100),
    }


def sample_flags() -> list[Flag]:
    """A handful of realistic flags so a fresh dashboard is not empty."""
    return [
        Flag(
            key="new-dashboard",
            description="The redesigned analytics dashboard.",
            enabled=True,
            rollout_percentage=35,
            enabled_for=["alice", "qa-team"],
            disabled_for=["legacy-bot"],
        ),
        Flag(
            key="beta-banner",
            description="A banner inviting users into the beta programme.",
            enabled=True,
            rollout_percentage=100,
        ),
        Flag(
            key="dark-mode",
            description="Opt-in dark theme, still being polished.",
            enabled=True,
            rollout_percentage=10,
        ),
        Flag(
            key="checkout-v2",
            description="The rebuilt checkout flow — off until load testing is done.",
            enabled=False,
            rollout_percentage=50,
        ),
    ]


def create_web_app(store: FlagStore | None = None, *, seed: bool = False) -> FastAPI:
    """
    Build the full flagpole app: the JSON API (from :func:`flagpole.app.create_app`) plus the
    management dashboard rendered with Jinja. Both share the one injected ``store``.
    """
    the_store = store or FlagStore()
    if seed and not the_store.list():
        for flag in sample_flags():
            with contextlib.suppress(FlagExistsError):
                the_store.create(flag)

    app = create_app(the_store)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    async def index(request: Request):
        flags = the_store.list()
        return _TEMPLATES.TemplateResponse(
            request=request,
            name="index.html",
            context={"flags": flags, "summary": _summary(flags)},
        )

    @app.post("/flags", include_in_schema=False)
    async def create_flag_form(
        key: str = Form(...),
        description: str = Form(""),
        enabled: str | None = Form(None),
        rollout_percentage: int = Form(0),
        enabled_for: str = Form(""),
        disabled_for: str = Form(""),
    ):
        flag = Flag(
            key=key.strip(),
            description=description,
            enabled=enabled is not None,
            rollout_percentage=max(0, min(100, rollout_percentage)),
            enabled_for=_parse_user_list(enabled_for),
            disabled_for=_parse_user_list(disabled_for),
        )
        try:
            the_store.create(flag)
        except FlagExistsError:
            return RedirectResponse(url="/?error=exists", status_code=303)
        return RedirectResponse(url=f"/flags/{flag.key}", status_code=303)

    @app.get("/flags/{key}", response_class=HTMLResponse, include_in_schema=False)
    async def flag_detail(request: Request, key: str, test_user: str | None = None, sim_n: int = 1000):
        try:
            flag = the_store.get(key)
        except FlagNotFoundError:
            return RedirectResponse(url="/?error=missing", status_code=303)

        evaluation = None
        bucket = None
        if test_user:
            evaluation = evaluate(flag, test_user)
            bucket = bucket_for(flag.key, test_user)

        sim_n = max(1, min(sim_n, 100_000))
        sim_users = [f"user-{i}" for i in range(sim_n)]
        estimate = rollout_estimate(flag, sim_users)

        return _TEMPLATES.TemplateResponse(
            request=request,
            name="flag.html",
            context={
                "flag": flag,
                "test_user": test_user or "",
                "evaluation": evaluation,
                "bucket": bucket,
                "sim_n": sim_n,
                "estimate": estimate,
                "estimate_pct": round(estimate * 100, 1),
            },
        )

    @app.post("/flags/{key}", include_in_schema=False)
    async def update_flag_form(
        key: str,
        description: str = Form(""),
        enabled: str | None = Form(None),
        rollout_percentage: int = Form(0),
        enabled_for: str = Form(""),
        disabled_for: str = Form(""),
    ):
        flag = Flag(
            key=key,
            description=description,
            enabled=enabled is not None,
            rollout_percentage=max(0, min(100, rollout_percentage)),
            enabled_for=_parse_user_list(enabled_for),
            disabled_for=_parse_user_list(disabled_for),
        )
        try:
            the_store.replace(flag)
        except FlagNotFoundError:
            return RedirectResponse(url="/?error=missing", status_code=303)
        return RedirectResponse(url=f"/flags/{key}?saved=1", status_code=303)

    @app.post("/flags/{key}/delete", include_in_schema=False)
    async def delete_flag_form(key: str):
        with contextlib.suppress(FlagNotFoundError):
            the_store.delete(key)
        return RedirectResponse(url="/", status_code=303)

    return app
