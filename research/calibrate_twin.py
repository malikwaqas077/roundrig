"""Choose SUMO's yielding settings so that simulated drivers accept the gaps measured on real roundabouts.

Calibration uses the 17:00 flows raised by 60 % (more refusals to measure). The check uses other hours and other random seeds.
Usage: python research/calibrate_twin.py <output json>
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from roundrig import twin
from roundrig.metrics import critical_gap

TARGET = dict(car=4.45, heavy=5.67)


def pooled(minor, impatience, hours, growth, seeds):
    y = dict(car=dict(minor=minor, tau=1.0, impatience=impatience), heavy=dict(minor=minor + 0.4, tau=1.4, impatience=impatience))
    jobs = [(h, s) for h in hours for s in seeds]
    with ThreadPoolExecutor(2) as ex:
        rs = list(ex.map(lambda j: twin.simulate(twin.demand(j[0], growth, port=1.5), 1800, j[1], y, raw=True), jobs))
    out = {}
    for k in ("car", "heavy"):
        rej, acc = (np.concatenate([r["raw"][k][i] for r in rs]) for i in (0, 1))
        nxt = np.concatenate([r["raw"][k][2] for r in rs])
        out[k] = dict(n=len(rej), gap=round(critical_gap(rej, acc)[0], 2) if len(rej) > 24 else None, next_5=round(float(np.percentile(nxt, 5)), 2),
                      next_50=round(float(np.median(nxt)), 2))
    out["collisions"] = sum(r["collisions"] for r in rs)
    out["delay"] = round(float(np.mean([r["delay"]["car"]["mean"] for r in rs])), 1)
    return out


if __name__ == "__main__":
    grid = []
    for c in (0.3, 1.0):
        for i in (0.0, 0.4, 0.8):
            r = pooled(c, i, (17,), 1.6, (1, 2, 3))
            grid.append(dict(minor=c, impatience=i, result=r))
            print(c, i, r, flush=True)
    json.dump(grid, open(sys.argv[1], "w"), indent=1)
