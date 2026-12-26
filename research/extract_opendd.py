"""Extract driver behaviour from the openDD roundabout recordings.

Usage: python -I extract_opendd.py <folder with rdb1..rdb7 databases> <output folder>

openDD is CC BY-ND 4.0, so neither the recordings nor converted tracks are kept in this repository.
Only fitted numbers and summary counts are published. Breuer et al., ITSC 2020.
"""
import glob
import json
import sqlite3
import sys
from pathlib import Path

import numpy as np

GROUP = {"Car": "car", "Medium Vehicle": "van", "Heavy Vehicle": "heavy", "Bus": "heavy"}


def tracks(db, table):
    rows = db.execute(
        f'select OBJID,TIMESTAMP,UTM_X,UTM_Y,V,ACC_TAN,LENGTH,CLASS from "{table}" '
        "where CLASS in ('Car','Medium Vehicle','Heavy Vehicle','Bus') order by OBJID,TIMESTAMP").fetchall()
    if not rows:
        return
    ids = np.array([r[0] for r in rows])
    num = np.array([r[1:7] for r in rows], float)
    cut = np.flatnonzero(np.diff(ids)) + 1
    for lo, hi in zip(np.r_[0, cut], np.r_[cut, len(ids)], strict=True):
        if hi - lo >= 45:
            yield int(ids[lo]), rows[lo][7], num[lo:hi:3]


def find_circle(all_tracks):
    """Vehicles circulate at right angles to the radius, so their normals meet at the centre."""
    P, H = [], []
    for _, _, a in all_tracks:
        d = np.gradient(a[:, 1:3], axis=0)
        s = np.hypot(*d.T)
        h = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
        k = np.gradient(h) / np.maximum(s, 1e-3)
        ok = (s > 0.2) & (k > 1 / 25) & (k < 1 / 10)       # steady left turn
        P.append(a[ok, 1:3])
        H.append(np.c_[np.cos(h[ok]), np.sin(h[ok])])
    P, H = np.concatenate(P), np.concatenate(H)
    o = P.mean(0)
    w = np.ones(len(P))
    for _ in range(40):
        A = H * w[:, None]
        c = np.linalg.lstsq(A, ((P - o) * H).sum(1) * w, rcond=None)[0]
        res = ((P - o - c) * H).sum(1)
        w = 1 / (1 + (res / 0.7) ** 2)
    r = np.hypot(*(P - o - c).T)[np.abs(res) < 0.7]
    return o + c, float(np.median(r)), float(r.std())


def crossing(r, level):
    i = np.flatnonzero((r[:-1] > level) & (r[1:] <= level))
    return int(i[0]) if len(i) else None


def arms_of(angles):
    """Group entry angles into arms by finding the empty stretches between them."""
    a = np.sort(np.mod(angles, 2 * np.pi))
    hist, edges = np.histogram(a, bins=72, range=(0, 2 * np.pi))
    hist = np.convolve(np.r_[hist[-1], hist, hist[0]], np.ones(3) / 3, "same")[1:-1]
    busy = hist > max(3, 0.004 * len(a))
    groups, cur = [], []
    start = int(np.flatnonzero(~busy)[0])
    for k in range(72):
        j = (start + k) % 72
        if busy[j]:
            cur.append(j)
        elif cur:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        lo, hi = edges[g[0]], edges[g[-1]] + edges[1]
        inside = np.mod(angles - lo, 2 * np.pi) < np.mod(hi - lo, 2 * np.pi)
        if inside.sum() > 0.02 * len(angles):
            out.append(float(np.angle(np.exp(1j * np.asarray(angles)[inside]).mean())))
    return out


def main(folder, out):
    out = Path(out)
    summary = {}
    for n in range(1, 8):
        path = glob.glob(f"{folder}/r{n}/**/trajectories*.sqlite", recursive=True)[0]
        db = sqlite3.connect(path)
        tables = [r[0] for r in db.execute("select name from sqlite_master where type='table'")]
        c, ring, spread = find_circle([t for x in tables[:12] for t in tracks(db, x)])
        # Entry line: where drivers who stop on the approach come to rest (their centre, plus half a length)
        rest, entry_ang, merge_ang, data = [], [], [], []
        for x in tables:
            for oid, cls, a in tracks(db, x):
                r = np.hypot(a[:, 1] - c[0], a[:, 2] - c[1])
                th = np.unwrap(np.arctan2(a[:, 2] - c[1], a[:, 1] - c[0]))
                data.append((x, oid, GROUP[cls], a[:, 0], r, th, a[:, 3], a[:, 4], a[0, 5]))
                if cls == "Car":
                    m = (a[:, 3] < 0.3) & (r > ring + 3) & (r < ring + 16)
                    if m.any():
                        rest.append(r[m].min() - a[0, 5] / 2)
        line = float(np.percentile(rest, 15)) if len(rest) > 50 else ring + 5.5
        for _, _, _, _, r, th, *_ in data:
            i = crossing(r, line)
            j = crossing(r, ring + 1.5)
            if i is not None and j is not None and j >= i:
                entry_ang.append(th[i])
                merge_ang.append(th[j])
        arms = arms_of(np.array(entry_ang))
        ea, ma = np.mod(entry_ang, 2 * np.pi), np.mod(merge_ang, 2 * np.pi)
        which = np.argmin(np.abs(np.angle(np.exp(1j * (ea[:, None] - np.array(arms)[None])))), 1)
        # 0.3 rad past the point where centres join, so that front bumpers are on the ring when they pass it
        merge = [float(np.angle(np.exp(1j * ma[which == k]).mean())) + 0.3 for k in range(len(arms))]
        entries, passes, free, app = [], {}, [], []
        for x, oid, grp, t, r, th, v, acc, length in data:
            on = r < ring + 2.5
            if not on.any():
                continue
            i = crossing(r - length / 2, line)
            arm = None
            if i is not None:
                d = np.abs(np.angle(np.exp(1j * (th[i] - np.array(arms)))))
                arm = int(d.argmin()) if d.min() < 0.5 else None
            for k, m in enumerate(merge):              # front bumper passes each merge angle
                ph = th + (length / 2) / ring - m
                for q in np.flatnonzero((np.floor(ph[:-1] / (2 * np.pi)) < np.floor(ph[1:] / (2 * np.pi)))
                                        & on[:-1] & on[1:]):
                    f = np.mod(ph[q], 2 * np.pi)
                    if f < 5.5:
                        continue
                    rear = th - (length / 2) / ring - m
                    z = np.flatnonzero(np.floor(rear[q:-1] / (2 * np.pi)) < np.floor(rear[q + 1:] / (2 * np.pi)))
                    clear = t[q + z[0]] if len(z) and on[q + z[0]] else np.nan
                    # did this vehicle itself come in from arm k just now?
                    own = arm == k and i is not None and 0 <= t[q] - t[i] < 8 and th[q] - th[i] < 1.4
                    passes.setdefault((x, k), []).append((t[q], clear, own, oid, v[q], grp))
            if arm is not None:
                near = np.flatnonzero(r[: i + 1] - length / 2 < line + 5)
                ta = t[near[0]] if len(near) else t[i]
                back = crossing(r - length / 2, line + 25)
                entries.append(dict(x=x, id=oid, g=grp, arm=arm, ta=float(ta), te=float(t[i]), v=float(v[i]),
                                    vmin=float(v[near].min()) if len(near) else float(v[i]), L=float(length),
                                    far=back is not None))
                if back is not None and back < i:
                    seg = slice(back, i + 1)
                    app.append((grp, float(v[back]), float(v[seg].min()), float(-acc[seg].min())))
            s = (r < ring + 1.5) & (r > ring - 3)
            if s.sum() > 8:
                free.append((grp, float(np.median(v[s])), float(np.median(r[s])), float(np.percentile(acc[s], 95))))
        rows = []
        for e in entries:
            ps = sorted(passes.get((e["x"], e["arm"]), []))
            circ = np.array([p[0] for p in ps if not p[2] and p[3] != e["id"]])
            mine = [p[0] for p in ps if p[3] == e["id"] and p[2]]
            if not mine:
                continue
            tm = mine[0]
            nxt = circ[circ > tm]
            prv = circ[circ <= tm]
            accepted = float(nxt[0] - prv[-1]) if len(nxt) and len(prv) else None
            lag_in = float(nxt[0] - tm) if len(nxt) else None
            seen = circ[(circ > e["ta"]) & (circ <= tm)]
            rejected = float(np.diff(seen).max()) if len(seen) > 1 else 0.0
            firstlag = float(seen[0] - e["ta"]) if len(seen) else None
            rows.append((e["g"], e["arm"], e["x"], tm, e["ta"], accepted, rejected, len(seen), lag_in, e["v"],
                         e["vmin"], e["L"], firstlag, float(tm - prv[-1]) if len(prv) else None))
        summary[f"rdb{n}"] = dict(ring_radius=ring, ring_spread=spread, entry_line=line, arms=len(arms),
                                  entries=len(rows), recordings=len(tables))
        print(n, summary[f"rdb{n}"], flush=True)
        (out / f"rows{n}.json").write_text(json.dumps(dict(rows=rows, free=free, app=app)))
    (out / "summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
