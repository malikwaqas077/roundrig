"""Check the calibrated twin on hours and seeds not used for calibration, and score every counted hour.
Usage: python research/evaluate_twin.py <calibration json> <output json>"""
import json
import sys

import numpy as np
from calibrate_twin import pooled

from roundrig import config, twin

if __name__ == "__main__":
    y = twin.YIELD["car"]
    check = pooled(y["minor"], y["impatience"], (8, 13), 1.6, (11, 12))
    print("check", check, flush=True)
    real = json.loads((config.RESULTS / "drivers.json").read_text())["all_pooled"]
    hours = []
    for h in range(7, 19):
        rs = [twin.simulate(twin.demand(h), 1800, s) for s in (21, 22, 23)]
        hours.append(dict(hour=h, car=round(float(np.mean([r["delay"]["car"]["mean"] for r in rs])), 1), heavy=round(float(np.mean([r["delay"]["heavy"]["mean"] for r in rs])), 1),
                          trucks=sum(r["swept"]["trucks"] for r in rs), collisions=sum(r["collisions"] for r in rs)))
        print(hours[-1], flush=True)
    json.dump(dict(check=check, hours=hours, yielding=twin.YIELD, real_gap=round(real["gaps"]["car"]["mean"], 2), real_next=round(real["next_vehicle_s"]["car"][2], 1),
                   real_next_5=round(real["next_vehicle_s"]["car"][0], 1), calibration=json.load(open(sys.argv[1]))), open(sys.argv[2], "w"), indent=1)
