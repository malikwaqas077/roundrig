"""Do openDD's trailer tracks say anything the towing vehicle's track does not? (They do not.)

Usage: python -I audit_opendd.py <folder with rdb1..rdb7 databases> <output json>
"""
import glob
import json
import sqlite3
import sys

import numpy as np

pairs = independent = 0
sites = {}
for n in range(1, 8):
    db = sqlite3.connect(glob.glob(f"{sys.argv[1]}/r{n}/**/trajectories*.sqlite", recursive=True)[0])
    here = 0
    for (t,) in db.execute("select name from sqlite_master where type='table'").fetchall():
        rows = {}
        for o, ts, x, y, a in db.execute(f'select OBJID,TIMESTAMP,UTM_X,UTM_Y,UTM_ANGLE from "{t}" where TRAILER_ID is not null or CLASS=\'Trailer\''):
            rows.setdefault(o, {})[ts] = (x, y, a)
        for o, tr in db.execute(f'select OBJID,TRAILER_ID from "{t}" where TRAILER_ID is not null group by OBJID').fetchall():
            u = rows.get(int(str(tr).split(",")[0]), {})
            both = [(p, u[k]) for k, p in rows[o].items() if k in u]
            if not both:
                continue
            v, w = np.array([b[0] for b in both]), np.array([b[1] for b in both])
            mirrored = np.abs(np.angle(np.exp(1j * (v[:, 2] + w[:, 2])))).max() < 0.01 and np.abs(v[:, :2] - w[:, :2]).max() < 0.01
            pairs, here, independent = pairs + 1, here + 1, independent + (not mirrored)
    sites[f"rdb{n}"] = here
    print(n, here, independent, flush=True)
json.dump(dict(pairs=pairs, independent=independent, sites=sites), open(sys.argv[2], "w"), indent=1)
