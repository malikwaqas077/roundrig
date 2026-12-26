"""Measure a simulation the same way the real recordings were measured."""

from math import erf

import numpy as np

_Z = np.linspace(-6, 6, 4001)
_C = np.array([0.5 * (1 + erf(z / 2 ** 0.5)) for z in _Z])


def critical_gap(rejected, accepted):
    """Maximum likelihood critical gap (Troutbeck): lognormal, between the largest gap refused and the one taken.
    Grid search with one refinement, so the server needs no optimiser."""
    r, a = np.log(np.maximum(rejected, 0.05)), np.log(np.asarray(accepted, float))
    mu, sg = np.linspace(0.6, 2.3, 60), np.linspace(0.04, 0.7, 40)
    for _ in range(2):
        M, S = np.meshgrid(mu, sg, indexing="ij")
        f = lambda x, M=M, S=S: np.interp((x[None, None] - M[..., None]) / S[..., None], _Z, _C)          # noqa: E731
        ll = np.log(np.maximum(f(a) - f(r), 1e-9)).sum(2)
        i, j = np.unravel_index(ll.argmax(), ll.shape)
        m, s = float(M[i, j]), float(S[i, j])
        dm, ds = mu[1] - mu[0], sg[1] - sg[0]
        mu, sg = np.linspace(m - dm, m + dm, 21), np.linspace(max(0.02, s - ds), s + ds, 21)
    return float(np.exp(m + s * s / 2)), s


def gaps(passes, learnt=None):
    """For every vehicle that entered: the largest gap it refused, the one it took, and who came next."""
    by = {}
    for p in passes:
        by.setdefault(p[:2], []).append(p)
    out = []
    for rows in by.values():
        rows.sort(key=lambda p: p[2])
        circ = np.array([p[2] for p in rows if not p[3]])
        own = [p for p in rows if p[3]]
        for q, p in enumerate(own):
            tm = p[2]
            i = np.searchsorted(circ, tm, "right")
            nxt = circ[i] if i < len(circ) else None
            prv = circ[i - 1] if i else None
            before = own[q - 1][2] if q else -1e9
            out.append(dict(kind=p[5], t=tm, next=None if nxt is None else float(nxt - tm), accepted=None if nxt is None or prv is None else float(nxt - prv),
                            prev=prv, after=tm - before, uid=p[4], batch=p[0], arm=p[1]))
    return out


def summary(world, arrive=None) -> dict:
    """`arrive` maps (batch, uid) to the time a vehicle came within five metres of the line, for refused gaps."""
    g = gaps(world.log["passes"])
    circ = {}
    for p in world.log["passes"]:
        if not p[3]:
            circ.setdefault(p[:2], []).append(p[2])
    for c in circ.values():
        c.sort()
    out = {}
    for k, name in ((0, "car"), (1, "heavy")):
        rej, acc, follow, nxt = [], [], [], []
        for x in g:
            if x["kind"] != k:
                continue
            if x["next"] is not None and x["next"] < 8:
                nxt.append(x["next"])
            ta = (arrive or {}).get((x["batch"], x["uid"]))
            if ta is None:
                continue
            c = np.array(circ.get((x["batch"], x["arm"]), []))
            seen = c[(c > ta) & (c <= x["t"])]
            if x["accepted"] and len(seen) > 1 and x["accepted"] < 30:
                r = np.diff(seen).max()
                if r < x["accepted"]:
                    rej.append(r)
                    acc.append(x["accepted"])
            if (x["prev"] is None or x["t"] - x["prev"] > x["after"]) and x["after"] < 10 and ta < x["t"] - x["after"] - 0.5:
                follow.append(x["after"])
        done = [d for d in world.log["done"] if d[1] == k]
        out[name] = dict(n=len(done), refused=len(rej), critical_gap=round(critical_gap(rej, acc)[0], 2) if len(rej) >= 25 else None,
                         follow_up=round(float(np.mean(follow)), 2) if len(follow) >= 10 else None,
                         next_vehicle=[round(float(q), 2) for q in np.percentile(nxt, (5, 25, 50, 75, 95))] if len(nxt) >= 10 else None,
                         journey=round(float(np.mean([d[2] for d in done])), 2) if done else None)
    hours = world.log["steps"] * 0.2 / 3600
    out["collisions"] = world.log["hits"]
    out["vehicle_hours"] = round(hours, 3)
    out["entries"] = len(g)
    out["hard_braking_per_100"] = round(100 * world.log["hard"] / max(1, len(g)), 2)
    return out


def run(world, seconds, policy=None, record=None):
    """Run a world, noting when each vehicle reaches the line. `record(world)` is called after every step."""
    arrive, close, shortest = {}, set(), None
    for n in range(int(seconds / 0.2)):
        world.spawn()
        world.look_around()
        acc = policy(world.observe()) if policy is not None and world.learnt.any() else None
        near = world.on & (world.near["to_line"] < 5) & (world.near["to_line"] > -1)
        for b, i in zip(*np.nonzero(near), strict=True):
            arrive.setdefault((int(b), int(world.uid[b, i])), world.t)
        world.step(acc)
        if n % 2:
            for (b, i, j), s in world.time_to_collision().items():
                shortest = s if shortest is None else min(shortest, s)
                if s <= 1.5:
                    close.add((b, int(world.uid[b, i]), int(world.uid[b, j])))
        if record:
            record(world)
    out = summary(world, arrive)
    return out | dict(close_calls_per_100=round(100 * len(close) / max(1, out["entries"]), 2), shortest_ttc=shortest)
