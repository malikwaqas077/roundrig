"""Fit gap acceptance, follow-up time and speeds from the extracted openDD events.

Usage: python -I fit_drivers.py <folder written by extract_opendd.py> <output json>
Critical gaps use the maximum likelihood method of Troutbeck (each driver's critical gap lies between
their largest rejected gap and the gap they accepted; critical gaps are lognormal between drivers).
"""
import json
import sys
from math import erf

import numpy as np
from scipy.optimize import minimize

FIT = ["rdb1", "rdb2", "rdb3", "rdb4", "rdb6"]
HELD = ["rdb5", "rdb7"]
G = 9.81
cdf = np.vectorize(lambda z: 0.5 * (1 + erf(z / 2 ** 0.5)))


def critical(rej, acc):
    lr, la = np.log(np.maximum(rej, 0.05)), np.log(acc)

    def nll(p):
        s = np.exp(p[1])
        return -np.log(np.maximum(cdf((la - p[0]) / s) - cdf((lr - p[0]) / s), 1e-9)).sum()

    r = minimize(nll, [np.log(3.5), np.log(0.3)], method="Nelder-Mead")
    m, s = r.x[0], float(np.exp(r.x[1]))
    return float(np.exp(m + s * s / 2)), float(np.exp(m)), s


def pct(a, q=(5, 25, 50, 75, 95)):
    return [round(float(x), 3) for x in np.percentile(a, q)] if len(a) else None


def analyse(rows):
    out = {}
    for g in ("car", "van", "heavy"):
        r = [x for x in rows if x[0] == g and x[5] is not None and x[6] > 0 and x[5] > x[6] and x[5] < 30]
        if len(r) < 30:
            out[g] = dict(n=len(r))
            continue
        rej, acc = np.array([x[6] for x in r]), np.array([x[5] for x in r])
        mean, med, s = critical(rej, acc)
        rng = np.random.default_rng(1)
        b = [critical(rej[i], acc[i])[0] for i in (rng.integers(0, len(r), len(r)) for _ in range(60))]
        out[g] = dict(n=len(r), mean=mean, median=med, sigma=s, lo=float(np.percentile(b, 2.5)), hi=float(np.percentile(b, 97.5)))
    return out


def followup(rows):
    out = {"car": [], "heavy": [], "van": []}
    key = {}
    for x in rows:
        key.setdefault((x[2], x[1]), []).append(x)
    for v in key.values():
        v.sort(key=lambda x: x[3])
        for a, b in zip(v, v[1:], strict=False):
            same_gap = b[13] is None or b[3] - b[13] <= a[3]      # nobody circulated between the two
            if same_gap and b[4] < a[3] - 0.5 and b[10] < 3 and b[3] - a[3] < 10:
                out[b[0]].append(b[3] - a[3])
    return {k: dict(n=len(v), mean=float(np.mean(v)) if v else None, pct=pct(v)) for k, v in out.items()}


def main(folder, out):
    summ = json.load(open(folder + "/summary.json"))
    data = {f"rdb{n}": json.load(open(f"{folder}/rows{n}.json")) for n in range(1, 8)}
    for k, d in data.items():
        d["rows"] = [[*x[:2], k + x[2], *x[3:]] for x in d["rows"]]
    res = dict(sites={}, fit=FIT, held=HELD)
    for k, d in data.items():
        a, f = analyse(d["rows"]), followup(d["rows"])
        sp = {}
        for g in ("car", "heavy"):
            v = np.array([x[1] for x in d["free"] if x[0] == g])
            sp[g] = dict(n=len(v), v=pct(v), lat=pct(v * v / summ[k]["ring_radius"]))
        lag = {g: pct([x[8] for x in d["rows"] if x[0] == g and x[8] is not None and x[8] < 8]) for g in ("car", "heavy")}
        res["sites"][k] = dict(**summ[k], gaps=a, follow=f, speed=sp, next_vehicle_s=lag)
        print(k, "R%.1f" % summ[k]["ring_radius"], {g: "%s n%d" % ("%.2f" % a[g]["mean"] if "mean" in a[g] else "-", a[g]["n"]) for g in a},
              "tf", {g: (round(f[g]["mean"], 2) if f[g]["mean"] else None, f[g]["n"]) for g in f}, "v", sp["car"]["v"][2], sp["heavy"]["v"][2])
    for name, group in (("fit", FIT), ("held", HELD), ("all", FIT + HELD)):
        rows = [x for k in group for x in data[k]["rows"]]
        app = [x for k in group for x in data[k]["app"]]
        res[name + "_pooled"] = dict(gaps=analyse(rows), follow=followup(rows),
                                     brake={g: pct([x[3] for x in app if x[0] == g]) for g in ("car", "heavy")},
                                     accel={g: pct([x[3] for k in group for x in data[k]["free"] if x[0] == g]) for g in ("car", "heavy")},
                                     approach={g: pct([x[1] for x in app if x[0] == g]) for g in ("car", "heavy")},
                                     next_vehicle_s={g: pct([x[8] for x in rows if x[0] == g and x[8] is not None and x[8] < 8]) for g in ("car", "heavy")})
        print(name, json.dumps(res[name + "_pooled"], default=float)[:1500])
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
