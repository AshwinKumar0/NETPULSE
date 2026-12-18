import asyncio
import secrets
import sqlite3
import threading
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .atlas import update_if_due
from .database import MODES, open_database
from .probes import context, host_name, measure
from .routing import verify
from .watch import Watch


class Appearance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scheme: Literal["Light", "Dark", "System"] = "System"
    restore: bool = False
    remember: bool = True
    compact: bool = False
    motion: bool = False
    lastView: int = Field(default=1, ge=1, le=50)
    split: tuple[float, float, float] | None = None


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hostname: str
    mode: Literal["quick", "standard", "deep"] = "quick"
    interface: Literal["automatic"] = "automatic"
    profile_revision_id: str | None = None
    reference: str | None = None
    verify_online: bool = False
    speed_test: bool = True
    keep_targets: bool = False


def error(status, code, message):
    return JSONResponse({"code": code, "message": message}, status_code=status)


def application(path, origin, token, probe=measure, *, monitoring=False, notify=None):
    task = None
    shutting_down = False

    @asynccontextmanager
    async def lifespan(app):
        nonlocal shutting_down
        with open_database(path) as store:
            app.state.store = store
            watch = Watch(path.with_name("monitoring.sqlite"), monitoring, notify)
            app.state.watch = watch
            runner = asyncio.create_task(watch.run())
            try:
                yield
            finally:
                shutting_down = True
                runner.cancel()
                await asyncio.gather(runner, return_exceptions=True)
                watch.db.close()
                if task and not task.done():
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def local(request: Request, call_next):
        headers = request.headers
        if (
            "http://" + headers.get("host", "") != origin
            or headers.get("origin", origin) != origin
            or (
                request.url.path != "/"
                and not secrets.compare_digest(
                    headers.get("x-netpulse", "").encode(), token.encode()
                )
            )
        ):
            return error(403, "session", "Local desktop session required.")
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:; img-src data:; frame-ancestors 'none'",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return error(
            422,
            "invalid_plan",
            "Choose Quick, Standard or Deep and one hostname with automatic interface.",
        )

    @app.exception_handler(sqlite3.Error)
    async def db_error(request, exc):
        return error(
            500, "database", "Storage failed. Check free space and restart NetPulse."
        )

    @app.get("/")
    async def home():
        return HTMLResponse(
            Path(__file__).with_name("ui.html").read_text(encoding="utf8")
        )

    appearance = path.with_name("appearance.json")

    @app.get("/api/v1/appearance")
    async def read_appearance():
        try:
            return Appearance.model_validate_json(appearance.read_bytes())
        except (OSError, ValueError):
            return Appearance()

    @app.post("/api/v1/appearance")
    async def write_appearance(settings: Appearance):
        tmp = appearance.with_suffix(".tmp")
        try:
            tmp.write_text(settings.model_dump_json(), encoding="utf8")
            tmp.replace(appearance)
        except OSError:
            return error(500, "preferences", "Unable to save display preferences.")
        return {"ok": True}

    @app.get("/api/v1/monitor")
    async def monitor(hours: int = 1, target: str | None = None):
        if hours not in (1, 24, 168):
            return error(422, "range", "Choose one hour, one day or one week.")
        return app.state.watch.view(hours, target)

    @app.post("/api/v1/targets")
    async def targets(
        action: Literal["add", "remove", "notify", "limit", "promote"], value: str
    ):
        try:
            app.state.watch.configure(action, value)
        except ValueError as exc:
            return error(422, "target", str(exc))
        return {"ok": True}

    @app.get("/api/v1/management")
    async def management():
        return app.state.watch.overview()

    @app.post("/api/v1/monitor")
    async def pause(paused: bool):
        app.state.watch.change(paused=paused)
        return {"paused": paused}

    @app.get("/api/v1/capabilities")
    async def caps():
        return context()

    async def collect(key, name, ctx):
        state, reason = "complete", None
        verification = None
        store = app.state.store
        try:
            async with asyncio.timeout(MODES[ctx["mode"]]["total_timeout_s"]):
                await probe(name, ctx, partial(store.append, key))
            if ctx.get("verify_online"):
                app.state.verifying = key
                verification = await verify(store.get(key))
        except TimeoutError:
            state, reason = "partial", "Time budget exhausted"
        except asyncio.CancelledError:
            state, reason = "cancelled", "Collection stopped"
        except Exception as exc:  # noqa: BLE001 - finalize failed adapter runs without leaking details
            state, reason = "failed", type(exc).__name__
        app.state.verifying = None
        store.finish(key, state, reason, verification)
        if probe is measure and state == "complete":
            threading.Thread(
                target=update_if_due, args=(store.folder,), daemon=True
            ).start()

    @app.post("/api/v1/runs", status_code=202)
    async def start(plan: Plan):
        nonlocal task
        if shutting_down or (task and not task.done()):
            return error(409, "busy", "A check is already running.")
        try:
            name = host_name(plan.hostname)
            reference = host_name(plan.reference) if plan.reference else None
            if reference == name:
                raise ValueError("Choose a different hostname for the reference.")
            if reference and plan.mode == "quick":
                raise ValueError("Reference checks require Standard or Deep mode.")
        except ValueError as exc:
            return error(422, "hostname", str(exc))
        if plan.profile_revision_id and plan.profile_revision_id != plan.mode + "-v1":
            return error(422, "profile", "The profile does not match this mode.")
        ctx = dict(
            context(),
            mode=plan.mode,
            reference=reference,
            verify_online=plan.verify_online,
            speed_test=plan.mode == "deep" and plan.speed_test,
            check_local=probe is measure,
        )
        watch = app.state.watch
        if not plan.keep_targets:
            try:
                watch.change(host=name, reference=reference)
            except ValueError as exc:
                return error(422, "target", str(exc))
        key = app.state.store.create(name, ctx)
        watch.change(busy=True)
        task = asyncio.create_task(collect(key, name, ctx))
        task.add_done_callback(
            lambda done: (
                watch.change(busy=False) if not shutting_down and task is done else None
            )
        )
        await asyncio.sleep(0)
        return {"id": key}

    @app.get("/api/v1/runs")
    async def history(before: str | None = None):
        try:
            return app.state.store.recent(before)
        except KeyError:
            return error(404, "cursor", "Unknown history cursor.")

    def lookup(key, report=False):
        data = app.state.store.get(key)
        if not data:
            return error(404, "missing", "Unknown run.")
        if data["state"] == "running":
            data["verifying"] = getattr(app.state, "verifying", None) == key
            if task and task.done() and not task.cancelled() and task.exception():
                return error(
                    500,
                    "storage",
                    "Could not finalize the run. Check storage and restart.",
                )
            if report:
                return error(409, "active", "Wait for completion or stop the check.")
        return data

    @app.get("/api/v1/runs/{key}")
    async def current(key: str):
        return lookup(key)

    @app.get("/api/v1/runs/{key}/report")
    async def report(key: str):
        return lookup(key, True)

    @app.post("/api/v1/runs/{key}/cancel")
    async def stop(key: str):
        data = lookup(key)
        if isinstance(data, dict) and data["state"] == "running" and task:
            if not task.cancelling():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        return lookup(key)

    return app
