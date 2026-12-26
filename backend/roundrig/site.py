"""Roundabout sites: geometry, driving lines and look-up tables.

Left-hand traffic, so vehicles circulate clockwise. Positions along a driving line are the front bumper's distance `s`.
Because how a truck folds depends on where it is and not on how fast it got there, every pose can be worked out once.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from functools import lru_cache

import numpy as np

from .truck import CAR, TRUCK, pull

DS = 0.25
APPROACH = 75.0
EXIT = 45.0
A = 4                                # most arms a site can have
LAT = (3.2, 1.85)                    # sideways acceleration drivers accept, car and heavy (openDD medians)
CRUISE = (9.5, 8.6)
BRAKE = (1.8, 1.5)


@dataclass(frozen=True)
class Site:
    name: str
    icd: float                       # inscribed circle diameter
    island: float                    # central island diameter
    arms: tuple                      # compass-style angles in degrees, anticlockwise from east
    lane: float = 2.6                # lane centre to arm centreline
    source: str = "made up"

    @property
    def digest(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:12]


def bezier(p0, t0, p3, t3, k=0.42):
    d = np.hypot(*(p3 - p0))
    p1, p2 = p0 + t0 * d * k, p3 - t3 * d * k
    u = np.linspace(0, 1, 200)[:, None]
    return (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * p1 + 3 * (1 - u) * u ** 2 * p2 + u ** 3 * p3


def even(xy, ds=DS):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    keep = np.r_[True, np.diff(s) > 1e-9]
    g = np.arange(0, s[-1], ds)
    return np.c_[np.interp(g, s[keep], xy[keep, 0]), np.interp(g, s[keep], xy[keep, 1])]


def line(site: Site, a: int, e: int, kind: int):
    """Driving line from arm a to arm e. Trucks swing wide so that the trailer clears the island."""
    ro = site.icd / 2
    ring = ro - 5.0 if kind == 0 else ro - 2.7
    ring = max(ring, site.island / 2 + 1.6)
    al, be = np.radians(site.arms[a]), np.radians(site.arms[e])
    inward, outward = -np.array([np.cos(al), np.sin(al)]), np.array([np.cos(be), np.sin(be)])
    left_in, left_out = np.array([np.sin(al), -np.cos(al)]), np.array([-np.sin(be), np.cos(be)])
    turn_in = 21.0 / (ring + 8)
    th0, th1 = al - turn_in, be + turn_in
    sweep = np.mod(th0 - th1, 2 * np.pi)
    between = np.mod(al - be, 2 * np.pi)
    if sweep > between:                                              # neighbouring arms: barely touch the ring
        mid = al - between / 2
        th0, sweep = mid, 0.0
    th = th0 - np.linspace(0, sweep, max(2, int(sweep * ring / DS)))
    arc = ring * np.c_[np.cos(th), np.sin(th)]
    tan = lambda t: np.array([np.sin(t), -np.cos(t)])                # noqa: E731
    start, end = ro + 9.0, ro + 9.0
    p0, p3 = -inward * start + left_in * site.lane, outward * end + left_out * site.lane
    far, out = p0 - inward * APPROACH, p3 + outward * (EXIT + 25)
    xy = np.concatenate([[far], bezier(p0, inward, arc[0], tan(th[0])), arc[1:-1], bezier(arc[-1], tan(th[-1]), p3, outward), [out]])
    return even(xy)


@lru_cache(maxsize=64)
def tables(site: Site) -> dict:
    n = len(site.arms)
    ro = site.icd / 2
    size = int((APPROACH + EXIT + 45 + 2 * np.pi * ro + 40) / DS)
    P = 2 * A * A
    T = dict(theta=np.zeros((P, size)), vmax=np.zeros((P, size)), line=np.full(P, 1e9), out=np.zeros(P), end=np.zeros(P),
             pose=np.zeros((P, size, 6)), merge=np.zeros(P), valid=np.zeros(P, bool), steer=np.zeros(P), inner=np.zeros(P),
             exit_theta=np.zeros(P))
    for kind in (0, 1):
        for a in range(n):
            for e in range(n):
                if a == e:
                    continue
                p = kind * A * A + a * A + e
                xy = line(site, a, e, kind)
                m = min(len(xy), size)
                xy = xy[:m]
                r = np.hypot(*xy.T)
                th = np.unwrap(np.arctan2(xy[:, 1], xy[:, 0]))
                inside = np.flatnonzero(r <= ro)
                i0, i1 = inside[0], inside[-1]
                travel = -(th - th[i0])                              # grows as the vehicle goes round
                T["theta"][p, :m] = np.mod(-th[i0], 2 * np.pi) + np.clip(travel, 0, travel[i1])
                T["theta"][p, m:] = T["theta"][p, m - 1]
                T["line"][p], T["out"][p], T["end"][p] = i0 * DS, i1 * DS, (i1 * DS + EXIT - 5)
                T["exit_theta"][p] = T["theta"][p, i1]
                veh = CAR if kind == 0 else TRUCK
                lag = int(veh.front_overhang / DS)
                front = np.concatenate([xy[:1] - (xy[1] - xy[0]) * np.arange(lag, 0, -1)[:, None], xy])[:m]
                if kind == 0:
                    q = pull(front, _CAR_AS_TRUCK)
                    c = q["drive"] + (CAR.wheelbase + CAR.front_overhang - CAR.length / 2) * np.c_[np.cos(q["tractor"]), np.sin(q["tractor"])]
                    T["pose"][p, :m] = np.c_[c, q["tractor"], c, q["tractor"]]
                else:
                    q = pull(front)
                    h1, h2 = q["tractor"], q["trailer"]
                    c1 = q["drive"] + (TRUCK.wheelbase + TRUCK.front_overhang - TRUCK.tractor_length / 2) * np.c_[np.cos(h1), np.sin(h1)]
                    c2 = q["hitch"] + (TRUCK.trailer_front - TRUCK.trailer_length / 2) * np.c_[np.cos(h2), np.sin(h2)]
                    T["pose"][p, :m] = np.c_[c1, h1, c2, h2]
                    T["inner"][p] = np.hypot(*q["axles"][i0:i1].T).min() - TRUCK.width / 2
                T["steer"][p] = np.degrees(np.abs(q["steer"]).max())
                T["pose"][p, m:] = T["pose"][p, m - 1]
                # comfortable speed: slow for the bend, and slow down for it in time
                d = np.gradient(xy, DS, axis=0)
                hd = np.unwrap(np.arctan2(d[:, 1], d[:, 0]))
                k = np.abs(np.convolve(np.pad(np.gradient(hd, DS), 8, "edge"), np.ones(17) / 17, "valid"))
                v = np.minimum(CRUISE[kind], np.sqrt(LAT[kind] / np.maximum(k, 1e-3)))
                for j in range(m - 2, -1, -1):
                    v[j] = min(v[j], np.sqrt(v[j + 1] ** 2 + 2 * BRAKE[kind] * 0.7 * DS))
                T["vmax"][p, :m] = v
                T["vmax"][p, m:] = v[-1]
                T["valid"][p] = True
        for a in range(n):                                           # conflict point: just inside the line of arm a
            ps = [kind * A * A + a * A + e for e in range(n) if e != a]
            for p in ps:
                T["merge"][p] = T["theta"][p, int(T["line"][p] / DS)] + 0.28
    T["ring"] = ro - 5.0
    return T


class _CAR_AS_TRUCK:                                                  # noqa: N801
    wheelbase, fifth_wheel, trailer_base = CAR.wheelbase, 0.0, 1.0


SITES = {
    "uk40": Site("UK compact, 40 m", 40.0, 22.0, (0, 90, 180, 270), source="made up to CD 116 sizes"),
    "uk36": Site("UK compact, 36 m", 36.0, 18.0, (0, 90, 180, 270), source="made up; the last row of CD 116 table 3.8"),
    "three": Site("Three arms, 38 m", 38.0, 20.0, (10, 130, 250), source="made up"),
}
