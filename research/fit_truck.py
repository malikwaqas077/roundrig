"""Calibrate and test the tractor and semi-trailer model on the TU Eindhoven low-speed field test.

Usage: python -I fit_truck.py <folder of .mat files> <output json>
Data: Gosar and Besselink (2024), doi 10.4121/4f8a9423-83fc-4263-9bb7-2aa83d73865d, CC BY-ND 4.0.
The recordings are not copied into this repository; only fitted numbers and errors are published.
"""
import glob
import json
import os
import sys

import numpy as np
import scipy.io
from scipy.optimize import least_squares

A1, A2 = 3.825, 10.492          # sensor positions from the drive axle (paper, table 1)
L1, LC, L2 = 3.8, 0.67, 7.5     # wheelbase, fifth wheel ahead of drive axle, kingpin to middle trailer axle
DT = 0.05


def wrap(a):
    return np.angle(np.exp(1j * a))


def load(path):
    m = scipy.io.loadmat(path, squeeze_me=True, struct_as_record=False)["m"]
    t = np.asarray(m.time, float)
    g = np.arange(t[0], t[-1], DT)
    o, q = m.tractor.oxts, m.trailer.oxts

    def at(v):
        return np.interp(g, t, np.asarray(v, float))

    d = dict(t=g, x=at(o.x1), y=at(o.y1), p1=np.interp(g, t, np.unwrap(o.psi1)), p2=np.interp(g, t, np.unwrap(q.psi2)),
             x2=at(q.x2), y2=at(q.y2), v=at(o.vx1_hf), w1=at(o.psi1dot_hf), w2=at(q.psi2dot_hf), sw=at(m.tractor.CANbus.delta),
             vy=at(o.vy1_hf))
    return d


def trailer(d, l2, lc=LC, off=0.0, start=None, stop=None, sub=1):
    """Trailer heading from measured tractor motion: the fifth wheel's sideways speed turns the trailer."""
    n0, n1 = start or 0, stop or len(d["t"])
    p1, v, w1 = d["p1"][n0:n1], d["v"][n0:n1], d["w1"][n0:n1]
    p2 = np.empty(n1 - n0)
    p2[0] = d["p2"][n0] + off
    for k in range(len(p2) - 1):
        def rate(a, j=k):
            g = 0.5 * (p1[j] + p1[j + 1]) - a
            return (0.5 * (v[j] + v[j + 1]) * np.sin(g) + lc * 0.5 * (w1[j] + w1[j + 1]) * np.cos(g)) / l2
        mid = p2[k] + 0.5 * DT * rate(p2[k])
        p2[k + 1] = p2[k] + DT * rate(mid)
    return p2 - off


def tractor(d, ratio, zero, slip, start=0, stop=None):
    """Yaw rate from the steering wheel. `slip` takes away some turning as the trailer axles scrub (articulation)."""
    a = np.tan((d["sw"] - zero) / ratio)
    return d["v"] / L1 * (a - slip * np.sin(d["p1"] - d["p2"]))


def moving(d):
    return np.abs(d["v"]) > 0.3


def deg(a):
    return float(np.degrees(a))


def rms(a):
    return float(np.sqrt(np.mean(np.square(a))))


def group(name):
    if name.startswith("CS_") and "_5v_" in name:
        return "calibration" if "_L_" in name else "held_out"
    if name.startswith("D"):
        return "docking"
    return "held_out"


def main(folder, out):
    runs = {os.path.basename(f)[:-4]: load(f) for f in sorted(glob.glob(folder + "/*.mat"))}
    runs = {k: d for k, d in runs.items() if not k.startswith("SSR")}
    for d in runs.values():
        kx, ky = d["x"] - (A1 - LC) * np.cos(d["p1"]), d["y"] - (A1 - LC) * np.sin(d["p1"])
        ex, ey = d["x2"] - kx, d["y2"] - ky
        lon = ex * np.cos(d["p2"]) + ey * np.sin(d["p2"])
        d["drift"] = float(lon[moving(d)].std())
    cal = [k for k in runs if group(k) == "calibration"]
    print("calibration", cal)

    def resid(p):
        return np.concatenate([(trailer(runs[k], p[0], p[1], p[2]) - runs[k]["p2"])[moving(runs[k])][::4] for k in cal])

    f = least_squares(resid, [L2, LC, 0.0], loss="soft_l1", f_scale=0.02)
    l2, lc, off = map(float, f.x)
    se = np.sqrt(np.diag(np.linalg.inv(f.jac.T @ f.jac)) * np.mean(resid(f.x) ** 2))
    print("L2 %.3f Lc %.3f offset %.2f deg" % (l2, lc, deg(off)), se)

    def resid_s(p):
        return np.concatenate([(tractor(runs[k], *p) - runs[k]["w1"])[moving(runs[k])][::4] for k in cal])

    s = least_squares(resid_s, [20.5, 0.0, 0.0], loss="soft_l1", f_scale=0.01)
    s0 = least_squares(lambda p: resid_s([p[0], p[1], 0.0]), [20.5, 0.0], loss="soft_l1", f_scale=0.01)
    print("steering", s.x, "no slip", s0.x)
    table = []
    for k, d in runs.items():
        m = moving(d)
        g = group(k)
        row = dict(run=k, group=g, seconds=float(d["t"][-1]), drift=d["drift"], max_art=deg(np.abs(d["p1"] - d["p2"]).max()))
        if g != "docking":
            for name, p2 in (("rigid", d["p1"]), ("textbook", trailer(d, L2, LC)), ("fitted", trailer(d, l2, lc, off))):
                e = p2 - d["p2"]
                row[name] = dict(rms=deg(rms(e[m])), worst=deg(np.abs(e[m]).max()), rear_m=float(rms(2 * L2 * np.sin(e[m] / 2))))
            for name, q in (("paper", (20.5, 0, 0)), ("ratio", (*s0.x, 0)), ("slip", s.x)):
                row["yaw_" + name] = rms((tractor(d, *q) - d["w1"])[m]) / rms(d["w1"][m])
        table.append(row)
        if g != "docking":
            print(k, g, "drift %.2f art %.0f" % (d["drift"], row["max_art"]), *("%s %.2f/%.1f" % (n, row[n]["rms"], row[n]["worst"]) for n in ("rigid", "textbook", "fitted")),
                  "yaw", *("%.3f" % row["yaw_" + n] for n in ("paper", "ratio", "slip")))
    # Reversing: how far ahead can the model be trusted?
    horizon = []
    for metres in (2, 5, 10, 15, 20):
        for way in (1, -1):
            errs = []
            for k, d in runs.items():
                if group(k) == "calibration":
                    continue
                s_ = np.r_[0, np.cumsum(np.abs(d["v"][:-1]) * DT)]
                for a in range(0, len(s_), 40):
                    b = int(np.searchsorted(s_, s_[a] + metres))
                    if b >= len(s_) or np.any(np.sign(d["v"][a:b]) * way < 0) or np.mean(np.abs(d["v"][a:b]) > 0.1) < 0.8:
                        continue
                    errs.append(trailer(d, l2, lc, off, a, b)[-1] - d["p2"][b - 1])
            if len(errs) > 15:
                horizon.append(dict(metres=metres, way="forward" if way > 0 else "reverse", n=len(errs),
                                    p50=deg(np.percentile(np.abs(errs), 50)), p95=deg(np.percentile(np.abs(errs), 95))))
                print(horizon[-1])
    json.dump(dict(L2=l2, Lc=lc, offset_deg=deg(off), se=[float(x) for x in se], steering=dict(ratio=float(s.x[0]), zero=float(s.x[1]), slip=float(s.x[2])),
                   steering_noslip=[float(x) for x in s0.x], runs=table, horizon=horizon), open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
