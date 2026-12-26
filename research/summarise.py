"""Turn evaluation runs and the training log into the file the app shows. Usage: summarise.py <evaluation json> <training log json> <output json>"""
import json
import sys

import numpy as np

rows, log = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
LABEL = {"nohuman": "Learnt, without the real-gap term", "nosocial": "Learnt, trained only for itself"}


def pool(rs, name):
    w = np.array([r["entries"] for r in rs], float)
    mean = lambda f: float(np.average([f(r) for r in rs], weights=w))                      # noqa: E731
    some = lambda k, f: round(float(np.mean(v)), 2) if (v := [r[k][f] for r in rs if r[k][f]]) else None    # noqa: E731
    return dict(name=name, car_gap=some("car", "critical_gap"), heavy_gap=some("heavy", "critical_gap"), follow=some("car", "follow_up"),
                car_next=np.average([r["car"]["next_vehicle"] for r in rs], axis=0, weights=w).round(2).tolist(),
                crashes=sum(r["collisions"] for r in rs), entries=int(w.sum()), journey_car=round(mean(lambda r: r["car"]["journey"]), 2),
                journey_heavy=round(mean(lambda r: r["heavy"]["journey"]), 2), hard=round(mean(lambda r: r["hard_braking_per_100"]), 1),
                close=round(mean(lambda r: r["close_calls_per_100"]), 2))


pick = lambda n, c=None: [r for r in rows if r["name"] == n and (c is None or r["courtesy"] == c)]        # noqa: E731
curve = []
for i in range(0, len(log), 10):
    z = log[i:i + 10]
    curve.append(dict(minutes=z[-1]["minutes"], crashes=round(1000 * sum(q["crashes"] for q in z) / max(1, sum(q["entries"] for q in z)), 2)))
out = dict(human=pool(pick("human"), "Human model"), learnt=pool(pick("main", 20), "Learnt driver"), guarded=pool(pick("guarded"), "Learnt driver with the safety rule"),
           variants=[pool(pick(n), LABEL[n]) for n in LABEL if pick(n)],
           courtesy=[pool(pick("main", c), "Learnt driver") | dict(degrees=int(c)) for c in sorted({r["courtesy"] for r in rows if r["name"] == "main"})], curve=curve)
json.dump(out, open(sys.argv[3], "w"), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "curve"}, indent=0)[:3000])
