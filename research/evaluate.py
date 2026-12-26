"""Score the learnt driver on roundabouts it never saw, beside the human model and the real recordings.

Usage: python research/evaluate.py <output json> name=weights.npz:courtesy[:guard] ... ; name `human` needs no weights.
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from roundrig.metrics import run
from roundrig.policy import Policy
from roundrig.site import SITES, Site
from roundrig.world import World

SECONDS, BATCH = 900, 24


def layouts():
    """The app's three layouts, plus nine random ones that no choice was ever based on (the safety rule's limit was chosen on the first three)."""
    r = np.random.default_rng(2027)
    out = list(SITES.values())
    for k in range(9):
        n, icd = (4 if k % 3 else 3), round(float(r.uniform(35, 46)), 1)
        out.append(Site(f"new{k}", icd, round(icd - 18, 1), tuple(float((i * 360 / n + r.uniform(-9, 9)) % 360) for i in range(n))))
    return out


def score(job):
    name, path, courtesy, guard, flow, share, seed = job
    policy = None
    if path:
        with np.load(path) as z:
            policy = Policy({k: z[k] for k in z.files})
    w = World(layouts(), BATCH, seed=seed, flow=flow, trucks=0.2, learnt=share if path else 0.0, courtesy=courtesy, guard=guard)
    r = run(w, SECONDS, policy)
    r["crash_layouts"] = w.where.tolist()
    return dict(name=name, guard=guard, flow=flow, courtesy=courtesy, share=share, seed=seed) | r


def main():
    jobs = []
    for a in sys.argv[2:]:
        name, _, rest = a.partition("=")
        path, c, g = (rest.split(":") + ["", ""])[:3]
        for flow in (300, 420):
            for seed in (101, 102):
                jobs.append((name, path or None, float(c or 0), g == "guard", flow, 1.0, seed))
    out = []
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(score, jobs):
            out.append(r)
            print(r["name"], r["flow"],
                  "hits", r["collisions"], "of", r["entries"], "cg", r["car"]["critical_gap"], r["heavy"]["critical_gap"], "tf", r["car"]["follow_up"],
                  "next", r["car"]["next_vehicle"], "jr", r["car"]["journey"], r["heavy"]["journey"], "hard", r["hard_braking_per_100"], "close", r["close_calls_per_100"], flush=True)
    json.dump(out, open(sys.argv[1], "w"), indent=1)


if __name__ == "__main__":
    main()
