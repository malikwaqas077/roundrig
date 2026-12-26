"""HTTP layer. No accounts: a random cookie keeps each visitor's scenarios apart. Runs are limited in length and number."""

import json
import re
import secrets
import threading
import time
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Body, Cookie, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import __version__, config, scenario, store, twin
from .credibility import claims
from .site import DS, SITES, Site, line
from .truck import CD116, TRUCK, box, pull

api = APIRouter(prefix="/api")
SLOTS = threading.BoundedSemaphore(2)
RECENT: OrderedDict[str, dict] = OrderedDict()
LOCK = threading.Lock()
HISTORY: dict[str, deque] = {}


def owner(response: Response, rr_owner: Annotated[str | None, Cookie()] = None) -> str:
    if rr_owner and re.fullmatch(r"[0-9a-f]{32}", rr_owner):
        return rr_owner
    new = secrets.token_hex(16)
    response.set_cookie("rr_owner", new, max_age=30 * 86400, path=config.BASE, httponly=True, secure=config.SECURE, samesite="strict")
    return new


Owner = Annotated[str, Depends(owner)]
Spec = Annotated[scenario.Spec, Body()]


def allow(who: str, most: int = 30, window: float = 300) -> None:
    now = time.time()
    with LOCK:
        if len(HISTORY) > 2000:
            HISTORY.clear()
        q = HISTORY.setdefault(who, deque())
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= most:
            raise HTTPException(429, "That is a lot of runs. Please wait a few minutes.")
        q.append(now)


def compute(spec, fresh: bool = False) -> dict:
    d = scenario.digest(spec)
    with LOCK:
        if not fresh and d in RECENT:
            RECENT.move_to_end(d)
            return RECENT[d]
    if not SLOTS.acquire(timeout=75):
        raise HTTPException(503, "The simulator is busy. Please try again in a minute.")
    try:
        t = time.time()
        out = scenario.execute(spec) | {"digest": d, "model": scenario.model_version()}
        out["took"] = round(time.time() - t, 2)
    finally:
        SLOTS.release()
    with LOCK:
        RECENT[d] = out
        while len(RECENT) > 24:
            RECENT.popitem(last=False)
    return out


@api.get("/health")
def health() -> dict:
    return {"ok": True, "version": __version__, "model": scenario.model_version()}


@api.get("/meta")
def meta(who: Owner) -> dict:
    hours = {h: sum(d["hours"][str(h)][w]["artic"] for d in twin.counts()["arms"].values() for w in ("in",)) for h in range(7, 19)}
    return dict(version=__version__, model=scenario.model_version(), sites=[scenario.outline(k) for k in SITES],
                truck=dict(length=TRUCK.length, tractor=TRUCK.tractor_length, trailer=TRUCK.trailer_length, width=TRUCK.width),
                twin=twin.shapes() | dict(arms={k: v["name"] for k, v in twin.ARMS.items()}, trucks_by_hour=hours))


@api.post("/runs")
def run(spec: Spec, who: Owner) -> dict:
    allow(who)
    out = compute(spec)
    rid = store.add_run(who, spec.model_dump(), out["digest"], out["model"], out["result"], out["metrics"])
    return out | {"id": rid, "spec": spec.model_dump()}


@api.post("/repeat")
def repeat(spec: Spec, who: Owner) -> dict:
    """Run it again from scratch and compare fingerprints of the full output."""
    allow(who)
    a = compute(spec)
    b = compute(spec, fresh=True)
    return dict(same=a["result"] == b["result"], first=a["result"], second=b["result"])


@api.get("/runs")
def runs(who: Owner) -> list[dict]:
    return store.runs(who)


class Save(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=60)
    note: str = Field("", max_length=300)
    spec: scenario.Spec


@api.post("/scenarios")
def save(body: Save, who: Owner) -> dict:
    return store.save(who, body.name, body.spec.model_dump(), scenario.digest(body.spec), scenario.model_version(), body.note)


@api.get("/scenarios")
def scenarios(who: Owner) -> list[dict]:
    return store.scenarios(who)


@api.get("/swept")
def swept(icd: Annotated[float, Query(ge=28, le=60)] = 36, island: Annotated[float, Query(ge=4, le=40)] = 18,
          turn: Annotated[int, Query(ge=60, le=300)] = 180, trailer: Annotated[float, Query(ge=5, le=10)] = 7.5) -> dict:
    """Drive one truck through a roundabout of any size and see what its trailer covers."""
    if island > icd - 10:
        raise HTTPException(422, "The island must leave at least 5 m of road around it.")
    from dataclasses import replace
    truck = replace(TRUCK, trailer_base=trailer)
    site = Site("try", icd, island, (90.0, float((90 - turn) % 360)))
    xy = line(site, 0, 1, 1)
    q = pull(xy, truck)
    h1, h2 = q["tractor"], q["trailer"]
    u = lambda h: np.c_[np.cos(h), np.sin(h)]                                             # noqa: E731
    c1 = q["drive"] + (truck.wheelbase + truck.front_overhang - truck.tractor_length / 2) * u(h1)
    c2 = q["hitch"] + (truck.trailer_front - truck.trailer_length / 2) * u(h2)
    a, b = box(c1, h1, truck.tractor_length, truck.width), box(c2, h2, truck.trailer_length, truck.width)
    ro = icd / 2
    edge = lambda p, q_: (p[:, None] * (1 - np.linspace(0, 1, 25))[None, :, None] + q_[:, None] * np.linspace(0, 1, 25)[None, :, None]).reshape(-1, 2)  # noqa: E731
    inner = float(min(np.hypot(*edge(b[:, 1], b[:, 2]).T).min(), np.hypot(*edge(b[:, 0], b[:, 3]).T).min()))
    round_ = np.hypot(*xy.T)
    near = round_ < round_.min() + 0.3                                                    # circulating, not crossing the edge to get in or out
    outer = float(np.hypot(*np.concatenate([a[near, 0], a[near, 1]]).T).max()) if near.any() else None
    on = np.flatnonzero(np.hypot(*xy.T) < ro + 25)
    keep = on[:: max(1, int(2.0 / DS))]
    r = lambda m: np.round(m, 2).tolist()                                                 # noqa: E731
    return dict(boxes=[dict(tractor=r(a[i]), trailer=r(b[i])) for i in keep], articulation=round(float(np.degrees(np.abs(h1 - h2)).max()), 1),
                steer=round(float(np.degrees(np.abs(q["steer"])).max()), 1), island_clearance=round(inner - island / 2, 2),
                kerb_clearance=None if outer is None else round(ro - outer, 2), icd=icd, island=island, arms=site.arms,
                standard=next((dict(island=i, icd=c) for i, _, _, c in CD116 if i >= island), None))


def saved(name: str):
    f = config.RESULTS / f"{name}.json"
    return json.loads(f.read_text()) if f.exists() else None


@api.get("/evidence")
def evidence() -> dict:
    d = {n: saved(n) for n in ("truck", "drivers", "cd116", "learning", "twin", "data_audit")}
    return d | {"claims": claims(d)}


@asynccontextmanager
async def ready(_: FastAPI):
    scenario.model_version()
    for k in SITES:
        scenario.outline(k)
    twin.shapes()
    yield


def create_app() -> FastAPI:
    base = config.BASE
    app = FastAPI(title="RoundRig", version=__version__, lifespan=ready, docs_url=f"{base}/api/docs", openapi_url=f"{base}/api/openapi.json")

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if not request.url.path.endswith("/api/docs"):
            response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; frame-ancestors 'none'"
        if "/api/" in request.url.path:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid(_, exc):
        return JSONResponse({"detail": str(exc)}, 422)

    app.include_router(api, prefix=base)

    @app.api_route(base + "/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
    def unknown(path: str) -> None:
        raise HTTPException(404, "Not found.")

    @app.get(base, include_in_schema=False)
    @app.get("/", include_in_schema=False)
    def home() -> RedirectResponse:
        return RedirectResponse(base + "/")

    if config.DIST.exists():
        app.mount(base + "/assets", StaticFiles(directory=config.DIST / "assets"), name="assets")

        @app.get(base + "/{path:path}", include_in_schema=False)
        def page(path: str) -> FileResponse:
            f = (config.DIST / path).resolve()
            return FileResponse(f if path and f.is_file() and f.is_relative_to(config.DIST.resolve()) else config.DIST / "index.html")
    return app


app = create_app()
