"""A scenario is everything needed to repeat a run. The same scenario always gives the same result, bit for bit."""

import hashlib
import json
from functools import lru_cache
from typing import Annotated, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from . import __version__, twin
from .metrics import run
from .policy import DATA, load
from .site import DS, SITES
from .world import DT, World


class Junction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["junction"] = "junction"
    site: Literal["uk40", "uk36", "three"] = "uk40"
    driver: Literal["human", "learnt", "mixed"] = "learnt"
    courtesy: int = Field(20, ge=0, le=60, description="Degrees. 0 cares only about itself, 45 weighs others equally")
    guard: bool = Field(True, description="A fixed rule may refuse an entry that the learnt driver wants to make")
    flow: int = Field(350, ge=100, le=600, description="Vehicles an hour on each arm")
    trucks: int = Field(25, ge=0, le=60, description="Per cent articulated trucks")
    seed: int = Field(1, ge=0, le=9999)
    seconds: int = Field(120, ge=60, le=180)


class Port(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["twin"] = "twin"
    hour: int = Field(8, ge=7, le=18)
    growth: int = Field(100, ge=50, le=180, description="Per cent of counted traffic")
    port: int = Field(100, ge=50, le=300, description="Per cent of counted articulated trucks")
    dock: int = Field(100, ge=30, le=300, description="Assumed cars an hour in the quieter direction on Dock Road")
    seed: int = Field(1, ge=0, le=9999)
    seconds: int = Field(180, ge=120, le=300)


Spec = Annotated[Junction | Port, Field(discriminator="kind")]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@lru_cache(maxsize=1)
def model_version() -> str:
    """Changes whenever the learnt policy, the network, the counts or the package version change."""
    parts = [(DATA / f).read_bytes() for f in ("policy.npz", "dock_gate_1.net.xml.gz", "dft_counts.json") if (DATA / f).exists()]
    return _sha(__version__.encode() + b"".join(hashlib.sha256(p).digest() for p in parts))[:12]


def digest(spec) -> str:
    extra = SITES[spec.site].digest if spec.kind == "junction" else "dg1"
    return _sha(json.dumps([spec.model_dump(), extra, model_version()], sort_keys=True).encode())[:16]


def execute(spec) -> dict:
    out = _junction(spec) if spec.kind == "junction" else _twin(spec)
    out["result"] = _sha(json.dumps([out["metrics"], out["play"]], sort_keys=True).encode())[:16]
    return out


WARM = 40


def _junction(s: Junction) -> dict:
    site = SITES[s.site]
    share = {"human": 0.0, "learnt": 1.0, "mixed": 0.5}[s.driver]
    w = World([site], 1, slots=30, seed=s.seed, flow=s.flow, trucks=s.trucks / 100, learnt=share, courtesy=s.courtesy, guard=s.guard)
    tracks, k = {}, [0]

    def record(w):
        k[0] += 1
        if k[0] % 2 or w.t < WARM:
            return
        f = k[0] // 2 - int(WARM / (2 * DT))
        pose, held = w.look("pose")[0], w.near["to_line"][0]
        for i in np.flatnonzero(w.on[0]):
            big = w.kind[0, i] == 1
            u = int(w.uid[0, i])
            tr = tracks.setdefault(u, dict(kind=int(big), start=f, learnt=bool(w.learnt[0, i]), poses=[]))
            p = pose[i] if big else pose[i, :3]
            tr["poses"].append([round(float(v), 2) for v in p] + [round(float(w.v[0, i]), 2)] + ([1] if held[i] > 0 and w.v[0, i] < 0.5 else []))

    m = run(w, WARM + s.seconds, load() if share else None, record)
    return dict(metrics=m, play=dict(dt=2 * DT, seconds=s.seconds, vehicles=list(tracks.values())))


def _twin(s: Port) -> dict:
    flows = twin.demand(s.hour, s.growth / 100, s.port / 100, float(s.dock))
    total = 60 + s.seconds
    m = twin.simulate(flows, total, s.seed, keep=(60, total))
    play = m.pop("frames")
    f = lambda t: {f"{a}>{b}": round(v) for (a, b), v in t.items()}                       # noqa: E731
    m["flows"] = dict(cars=f(flows["cars"]), trucks=f(flows["trucks"]))
    return dict(metrics=m, play=play)


def outline(site_id: str) -> dict:
    """Road edges for drawing: the ring, the island and both edges of each approach."""
    s = SITES[site_id]
    from .site import tables
    t = tables(s)
    lines = []
    for p in np.flatnonzero(t["valid"][:16]):
        n = int((t["out"][p] + 45) / DS)
        lines.append(np.round(t["pose"][p, :n:6, :2], 1).tolist())
    return dict(id=site_id, name=s.name, icd=s.icd, island=s.island, arms=s.arms, lane=s.lane, source=s.source, digest=s.digest, lines=lines)
