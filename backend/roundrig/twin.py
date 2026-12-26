"""Digital twin of Dock Gate 1 Roundabout, where the A14 meets the Port of Felixstowe.

Layout   OpenStreetMap, converted with SUMO's netconvert (research/build_twin.sh)
Traffic  Department for Transport manual counts for three of the four main arms, by hour and direction
Driving  SUMO, with yielding set so that drivers accept the gaps real drivers accepted in openDD
Trailers our field-tested trailer model, pulled along SUMO's truck positions
Not from data: the split of flows between arms (balanced from the arm totals) and Dock Road itself, which nobody counted.
"""

import gzip
import json
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import numpy as np

from .metrics import critical_gap
from .truck import CAR, TRUCK, pull

DATA = Path(__file__).parent / "data"
STEP = 0.2
CENTRE = (743.0, 624.0)
RING = ["4272619#0", "4272619#1", "4272619#2", "4272619#3", "4272619#4", "4272619#5", "4272619#6", "4272619#7", "4272619#8", "4272619#9"]
ARMS = {
    "a14": dict(name="A14", at=330, enter="5938629", leave="5938634", merge="4272619#0", before="4272619#9"),
    "beach": dict(name="Beach Station Road", enter="242337611#0", leave="143272252#0", merge="4272619#4", before="4272619#3"),
    "dock": dict(name="Dock Road (port)", start="4742456#1", enter="155051450#0", leave="4742457#0", merge="4272619#6", before="4272619#5"),
    "walton": dict(name="Walton Avenue", start="-4761447#7", enter="144714182#0", leave="143272256", merge="4272619#8", before="4272619#7"),
}
# Yielding settings for SUMO, chosen by research/calibrate_twin.py
YIELD = dict(car=dict(minor=0.3, tau=1.0, impatience=0.4), heavy=dict(minor=0.7, tau=1.4, impatience=0.4))


@lru_cache(maxsize=1)
def counts() -> dict:
    return json.loads((DATA / "dft_counts.json").read_text())


@lru_cache(maxsize=1)
def network() -> str:
    """Unpack the network once. Walton Avenue has no speed tag on its slip road in the map, so it gets the 30 mph next to it."""
    root = ET.fromstring(gzip.decompress((DATA / "dock_gate_1.net.xml.gz").read_bytes()))
    for e in root.iter("edge"):
        if e.get("id") in ("144714182#0", "143272256"):
            for lane in e.iter("lane"):
                lane.set("speed", "13.41")
    path = Path(tempfile.mkdtemp(prefix="roundrig-")) / "dg1.net.xml"
    ET.ElementTree(root).write(path)
    return str(path)


@lru_cache(maxsize=1)
def shapes() -> dict:
    root = ET.parse(network()).getroot()
    lanes = []
    for e in root.iter("edge"):
        for ln in e.iter("lane"):
            xy = [tuple(float(v) for v in p.split(",")[:2]) for p in ln.get("shape").split()]
            if min(np.hypot(x - CENTRE[0], y - CENTRE[1]) for x, y in xy) < 130:
                lanes.append(dict(id=ln.get("id"), width=float(ln.get("width", 3.2)), xy=[(round(x, 1), round(y, 1)) for x, y in xy]))
    junctions = [[tuple(round(float(v), 1) for v in p.split(",")[:2]) for p in j.get("shape", "").split()] for j in root.iter("junction") if j.get("shape")]
    junctions = [j for j in junctions if len(j) > 2 and np.hypot(j[0][0] - CENTRE[0], j[0][1] - CENTRE[1]) < 130]
    return dict(lanes=lanes, junctions=junctions, centre=CENTRE)


def balance(into: dict, out: dict, rounds: int = 60) -> dict:
    """Turn arm totals into arm-to-arm flows (iterative proportional fitting). Nobody turns back the way they came."""
    k = list(into)
    M = np.ones((len(k), len(k))) - np.eye(len(k))
    a, b = np.array([into[x] for x in k], float), np.array([out[x] for x in k], float)
    b *= a.sum() / max(b.sum(), 1e-9)
    for _ in range(rounds):
        M *= (a / np.maximum(M.sum(1), 1e-9))[:, None]
        M *= b / np.maximum(M.sum(0), 1e-9)
    return {(k[i], k[j]): float(M[i, j]) for i in range(len(k)) for j in range(len(k)) if i != j}


def demand(hour: int, growth: float = 1.0, port: float = 1.0, dock_small: float = 100.0) -> dict:
    """Hourly flows. `port` scales articulated trucks only. Dock Road was not counted: the other arms fix the difference between
    its two directions, and `dock_small` is our assumption for the quieter one."""
    into, out, a_in, a_out = {}, {}, {}, {}
    for arm, d in counts()["arms"].items():
        h = d["hours"][str(hour)]
        into[arm], a_in[arm] = h["in"]["all"] - h["in"]["artic"], h["in"]["artic"]
        out[arm], a_out[arm] = h["out"]["all"] - h["out"]["artic"], h["out"]["artic"]
    for i, o, base in ((into, out, dock_small), (a_in, a_out, dock_small * 0.3)):
        diff = sum(o.values()) - sum(i.values())
        i["dock"], o["dock"] = base + max(diff, 0), base + max(-diff, 0)
    cars = {k: v * growth for k, v in balance(into, out).items()}
    trucks = {k: v * growth * port for k, v in balance(a_in, a_out).items()}
    return dict(cars=cars, trucks=trucks, into=into, out=out, trucks_in=a_in, trucks_out=a_out)


def write_routes(path, flows, seconds, seed, yields):
    rng = np.random.default_rng(seed)
    veh = []
    for kind, table in (("car", flows["cars"]), ("heavy", flows["trucks"])):
        for (a, b), q in table.items():
            for t in np.sort(rng.uniform(0, seconds, rng.poisson(q * seconds / 3600))):
                veh.append((t, kind, a, b))
    veh.sort()
    y = yields
    with open(path, "w") as f:
        f.write("<routes>\n")
        f.write(f'<vType id="car" length="{CAR.length}" width="{CAR.width}" accel="1.9" decel="4.0" tau="{y["car"]["tau"]}" sigma="0.3" '
                f'jmTimegapMinor="{y["car"]["minor"]}" impatience="{y["car"].get("impatience", 0)}" speedDev="0.1"/>\n')
        f.write(f'<vType id="heavy" vClass="trailer" length="{TRUCK.length:.1f}" width="{TRUCK.width}" accel="1.0" decel="3.5" tau="{y["heavy"]["tau"]}" '
                f'sigma="0.3" jmTimegapMinor="{y["heavy"]["minor"]}" impatience="{y["heavy"].get("impatience", 0)}" speedDev="0.05" maxSpeed="25"/>\n')
        for i, (t, kind, a, b) in enumerate(veh):
            f.write(f'<trip id="{kind}{i}" type="{kind}" depart="{t:.1f}" from="{ARMS[a].get("start", ARMS[a]["enter"])}" to="{ARMS[b]["leave"]}" departLane="best" '
                    f'departSpeed="max" departPos="{ARMS[a].get("at", "base")}"/>\n')
        f.write("</routes>\n")
    return len(veh)


def simulate(flows, seconds=600, seed=1, yields=None, keep=(0, 0), raw=False):
    """Run SUMO and return metrics, plus poses between `keep` seconds for drawing."""
    with tempfile.TemporaryDirectory(prefix="roundrig-run-") as tmp:
        tmp = Path(tmp)
        n = write_routes(tmp / "r.xml", flows, seconds, seed, yields or YIELD)
        cmd = [_sumo(), "-n", network(), "-r", str(tmp / "r.xml"), "--step-length", str(STEP), "--end", str(seconds), "--seed", str(seed),
               "--fcd-output", str(tmp / "fcd.xml"), "--fcd-output.attributes", "x,y,speed,type,lane,pos", "--precision", "2",
               "--collision.action", "warn", "--collision.check-junctions", "true", "--collision-output", str(tmp / "col.xml"), "--time-to-teleport", "-1",
               "--tripinfo-output", str(tmp / "trip.xml"), "--no-step-log", "--no-warnings", "--duration-log.disable"]
        subprocess.run(cmd, check=True, timeout=180, capture_output=True)
        tracks = read_fcd(tmp / "fcd.xml")
        loss = {"car": [], "heavy": []}
        for t in ET.parse(tmp / "trip.xml").getroot():
            loss[t.get("vType")].append(float(t.get("timeLoss")) + float(t.get("departDelay")))
        col = len({(c.get("collider"), c.get("victim")) for c in ET.parse(tmp / "col.xml").getroot()})
    out = measure(tracks, raw)
    out.update(vehicles=n, finished=sum(len(v) for v in loss.values()), collisions=col,
               delay={k: dict(mean=round(float(np.mean(v)), 1), p95=round(float(np.percentile(v, 95)), 1)) if v else None for k, v in loss.items()})
    out["swept"] = swept(tracks)
    if keep[1] > keep[0]:
        out["frames"] = frames(tracks, *keep)
    return out


def _sumo() -> str:
    import sumo
    return str(Path(sumo.SUMO_HOME) / "bin" / "sumo")


def read_fcd(path) -> dict:
    tr, t = {}, 0.0
    for ev, el in ET.iterparse(path, events=("start", "end")):
        if ev == "start" and el.tag == "timestep":
            t = float(el.get("time"))
        elif ev == "end" and el.tag == "vehicle":
            x, y = float(el.get("x")), float(el.get("y"))
            tr.setdefault(el.get("id"), []).append((t, x, y, float(el.get("speed")), el.get("lane"), float(el.get("pos"))))
        elif ev == "end" and el.tag == "timestep":
            el.clear()
    return {k: glide(rows) for k, rows in tr.items()}


def glide(rows, over=15):
    """SUMO changes lane in a single step, a sideways jump of a lane's width. Spread it over three seconds so that a trailer
    has a line it could really follow. Only positions change, not times, speeds or lanes, so gap measurements are untouched."""
    p = np.array([(r[1], r[2]) for r in rows])
    d = np.diff(p, axis=0)
    fix = np.zeros_like(p)
    for k in range(1, len(d)):
        n = np.hypot(*d[k - 1])
        if n < 0.05:
            u = d[k] / max(np.hypot(*d[k]), 1e-9) if k + 1 >= len(d) else d[k + 1] / max(np.hypot(*d[k + 1]), 1e-9)
        else:
            u = d[k - 1] / n
        side = d[k] - u * (d[k] @ u)
        if 1.0 < np.hypot(*side) < 5:
            m = min(over, len(p) - k - 1)
            q = np.arange(m) / over
            fix[k + 1:k + 1 + m] -= side * (1 - q * q * (3 - 2 * q))[:, None]
            d[k] -= side
    return [(r[0], float(x), float(y), *r[3:]) for r, (x, y) in zip(rows, p + fix, strict=True)]


@lru_cache(maxsize=1)
def _lengths():
    return {ln.get("id"): float(ln.get("length")) for e in ET.parse(network()).getroot().iter("edge") for ln in e.iter("lane")}


def measure(tracks, raw=False) -> dict:
    """The same gap measurement as on the real recordings: who passed each merge, and what the entering driver turned down."""
    by_merge = {v["merge"]: (k, v["enter"]) for k, v in ARMS.items()}
    passes = {k: [] for k in ARMS}
    arrive = {}
    length = _lengths()
    for vid, rows in tracks.items():
        prev = None
        for t, _x, _y, _v, lane, pos in rows:
            edge = lane.rsplit("_", 1)[0]
            if edge.startswith(":"):
                continue
            for arm, a in ARMS.items():
                if edge == a["enter"] and pos > length[lane] - 5:
                    arrive.setdefault((vid, arm), t)
            if edge != prev:
                if edge in by_merge and prev is not None:
                    arm, enter = by_merge[edge]
                    passes[arm].append((t, prev == enter, vid, int(lane.rsplit("_", 1)[1])))
                prev = edge
    res = {}
    kept = {}
    for kind in ("car", "heavy"):
        rej, acc, nxt = [], [], []
        for arm, ps in passes.items():
            ps.sort()
            for t, own, vid, ln in ps:
                if not own or not vid.startswith(kind):
                    continue
                circ = np.array([p[0] for p in ps if not p[1] and p[3] <= ln])        # lane 0 is outermost: only lanes it crosses or joins
                i = np.searchsorted(circ, t, "right")
                if i < len(circ) and circ[i] - t < 8:
                    nxt.append(circ[i] - t)
                ta = arrive.get((vid, arm))
                if ta is None or i == 0 or i >= len(circ):
                    continue
                seen = circ[(circ > ta) & (circ <= t)]
                a = circ[i] - circ[i - 1]
                if len(seen) > 1 and a < 30 and np.diff(seen).max() < a:
                    rej.append(np.diff(seen).max())
                    acc.append(a)
        res[kind] = dict(refused=len(rej), critical_gap=round(critical_gap(rej, acc)[0], 2) if len(rej) >= 25 else None,
                         next_vehicle=[round(float(q), 2) for q in np.percentile(nxt, (5, 25, 50, 75, 95))] if len(nxt) >= 10 else None)
        kept[kind] = (rej, acc, nxt)
    if raw:
        res["raw"] = kept
    return res


def truck_pose(rows):
    """Tractor and trailer headings along one truck's recorded path. Positions are the front bumper's."""
    a = np.array([(r[1], r[2]) for r in rows])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]
    keep = np.r_[True, np.diff(s) > 1e-6]
    if s[-1] < 5:
        return None
    g = np.arange(0, s[-1], 0.5)
    xy = np.c_[np.interp(g, s[keep], a[keep, 0]), np.interp(g, s[keep], a[keep, 1])]
    k = np.ones(13) / 13                                             # SUMO lanes are straight pieces: round them off
    xy = np.c_[[np.convolve(np.pad(c, 6, "edge"), k, "valid") for c in xy.T]].T
    q = pull(xy)
    i = np.clip((s / 0.5).astype(int), 0, len(g) - 1)
    return q, i


def swept(tracks) -> dict:
    """Extra road width a truck needs on the ring because its trailer cuts in."""
    out = []
    for vid, rows in tracks.items():
        if not vid.startswith("heavy"):
            continue
        p = truck_pose(rows)
        if p is None:
            continue
        q, _ = p
        r_front = np.hypot(*(q["hitch"] - CENTRE).T)
        r_rear = np.hypot(*(q["axles"] - CENTRE).T)
        art = np.degrees(np.abs(q["tractor"] - q["trailer"]))
        on = (r_front < 38) & (r_rear < 38)
        if on.sum() > 5:
            out.append((float((r_front - r_rear)[on].max()), float(art[on].max())))
    if not out:
        return dict(trucks=0)
    a = np.array(out)
    return dict(trucks=len(a), cut_in=round(float(np.median(a[:, 0])), 2), cut_in_worst=round(float(a[:, 0].max()), 2),
                articulation=round(float(np.median(a[:, 1])), 1), articulation_worst=round(float(a[:, 1].max()), 1))


def frames(tracks, t0, t1, every=2):
    """Poses for the viewer: per vehicle, start frame and [x, y, heading, trailer x, y, heading] rows relative to the centre."""
    out = []
    for vid, rows in tracks.items():
        kind = 1 if vid.startswith("heavy") else 0
        a = np.array([(r[0], r[1], r[2], r[3]) for r in rows])
        if len(a) < 10 or a[-1, 0] < t0 or a[0, 0] > t1:
            continue
        if kind:
            p = truck_pose(rows)
            if p is None:
                continue
            q, i = p
            h1, h2 = q["tractor"][i], q["trailer"][i]
            c1 = q["drive"][i] + (TRUCK.wheelbase + TRUCK.front_overhang - TRUCK.tractor_length / 2) * np.c_[np.cos(h1), np.sin(h1)]
            c2 = q["hitch"][i] + (TRUCK.trailer_front - TRUCK.trailer_length / 2) * np.c_[np.cos(h2), np.sin(h2)]
        else:
            d = np.array([a[min(j + 5, len(a) - 1), 1:3] - a[max(j - 5, 0), 1:3] for j in range(len(a))])
            h1 = np.arctan2(d[:, 1], d[:, 0])
            still = np.hypot(*d.T) < 0.3
            idx = np.where(~still, np.arange(len(a)), 0)
            h1 = h1[np.maximum.accumulate(idx)]
            c1 = a[:, 1:3] - CAR.length / 2 * np.c_[np.cos(h1), np.sin(h1)]
            c2, h2 = c1, h1
        sel = (a[:, 0] >= t0) & (a[:, 0] <= t1) & (np.hypot(a[:, 1] - CENTRE[0], a[:, 2] - CENTRE[1]) < 130)
        sel &= np.round(a[:, 0] / STEP).astype(int) % every == 0
        if sel.sum() < 2:
            continue
        rows_ = np.c_[c1 - CENTRE, h1] if not kind else np.c_[c1 - CENTRE, h1, c2 - CENTRE, h2]
        out.append(dict(kind=kind, start=int(round((a[sel][0, 0] - t0) / (STEP * every))), learnt=False,
                        poses=np.round(np.c_[rows_, a[:, 3]][sel], 2).tolist()))
    return dict(dt=STEP * every, seconds=t1 - t0, vehicles=out)
