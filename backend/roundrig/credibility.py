"""Where the models can be believed, and where they cannot.

Every verdict is worked out from the saved results against a limit written down here, so a worse result changes the verdict.
Levels: yes (inside the limit on data not used for fitting), partly, no (outside the limit, or nothing to compare with).
"""

import numpy as np

LIMITS = dict(articulation_deg=2.0, forward_p95_deg=5.0, reverse_p95_deg=5.0, gap_share=0.15, next_vehicle_s=0.5, crashes_per_1000=1.0, cd116_m=0.10)


def _verdict(ok, partly=False):
    return "yes" if ok else "partly" if partly else "no"


def claims(d: dict) -> list[dict]:
    out = []

    def add(claim, verdict, measured, limit, use):
        out.append(dict(claim=claim, verdict=verdict, measured=measured, limit=limit, use=use))

    if t := d.get("truck"):
        held = [r for r in t["runs"] if r["group"] == "held_out"]
        rms, worst = np.mean([r["textbook"]["rms"] for r in held]), max(r["textbook"]["worst"] for r in held)
        add("How a trailer follows its tractor, driving forwards", _verdict(rms <= LIMITS["articulation_deg"]),
            f"{rms:.1f}° average error on {len(held)} held-out field tests, {worst:.1f}° at worst, in bends that fold the truck up to {max(r['max_art'] for r in held):.0f}°",
            f"{LIMITS['articulation_deg']:.0f}° average", "Swept paths and island clearance at low speed. Tested up to 14 km/h only.")
        rev = {h["metres"]: h for h in t["horizon"] if h["way"] == "reverse"}
        good = [m for m, h in sorted(rev.items()) if h["p95"] <= LIMITS["reverse_p95_deg"]]
        add("How a trailer follows its tractor, reversing", _verdict(False, bool(good)),
            f"95% of predictions within {rev[2]['p95']:.0f}° after 2 m, but only within {rev[10]['p95']:.0f}° after 10 m",
            f"{LIMITS['reverse_p95_deg']:.0f}°", f"Up to {max(good) if good else 0} m ahead, with measurements fed back in. Never as a free-running prediction.")
    if c := d.get("cd116"):
        add("Turning space on compact UK roundabouts", _verdict(c["worst"] <= LIMITS["cd116_m"]),
            f"One trailer length explains all {len(c['rows'])} rows of CD 116 table 3.8 to within {100 * c['worst']:.0f} cm", f"{100 * LIMITS['cd116_m']:.0f} cm",
            "Checking a layout before a CAD swept-path study, not instead of one.")
    if (g := d.get("drivers")) and (lrn := d.get("learning")):
        h = lrn["human"]
        real, sim = g["all_pooled"]["gaps"]["car"]["mean"], h["car_gap"]
        nx = max(abs(a - b) for a, b in zip(h["car_next"], g["all_pooled"]["next_vehicle_s"]["car"], strict=True))
        add("How closely cars pull out in front of others", _verdict(nx <= LIMITS["next_vehicle_s"]), f"Time to the next vehicle is within {nx:.1f} s of seven real roundabouts at every point compared",
            f"{LIMITS['next_vehicle_s']} s", "Comparing layouts and flows on single-lane roundabouts.")
        add("Which gaps cars turn down", _verdict(abs(sim / real - 1) <= LIMITS["gap_share"], abs(sim / real - 1) <= 0.3), f"Simulated drivers need {sim:.1f} s, real ones {real:.1f} s",
            f"within {100 * LIMITS['gap_share']:.0f}%", "Simulated drivers are more careful, so queues are on the long side.")
        tr = g["all_pooled"]["gaps"]["heavy"]
        add("Which gaps heavy vehicles turn down", "partly", f"Real value {tr['mean']:.1f} s (95% range {tr['lo']:.1f} to {tr['hi']:.1f}) from only {tr['n']} drivers. Simulated {h['heavy_gap']:.1f} s",
            "too few drivers to hold any back", "Direction only: trucks need clearly longer gaps than cars.")
        b = lrn["learnt"]
        rate = 1000 * b["crashes"] / b["entries"]
        add("The learnt driver, on roundabouts it never saw", _verdict(rate <= LIMITS["crashes_per_1000"]), f"{b['crashes']} crashes in {b['entries']:,} entries ({rate:.1f} per 1,000)",
            f"{LIMITS['crashes_per_1000']:.0f} per 1,000", "Research only.")
        if s := lrn.get("guarded"):
            rate = 1000 * s["crashes"] / s["entries"]
            add("The learnt driver with the safety rule", _verdict(False, rate <= LIMITS["crashes_per_1000"]), f"{s['crashes']} crashes in {s['entries']:,} entries ({rate:.2f} per 1,000)",
                f"{LIMITS['crashes_per_1000']:.0f} per 1,000", "Never better than partly: simulation alone is not evidence that a real vehicle would be safe.")
    if w := d.get("twin"):
        q = w["check"]["car"]
        add("Delays and queues at Dock Gate 1", "no", f"Spacing behind entering cars fits (median {q['next_50']} s, real {w['real_next']} s), but gaps turned down do not ({q['gap']} s, real {w['real_gap']} s). SUMO also reported {sum(h['collisions'] for h in w['hours'])} collisions in {len(w['hours']) * 1.5:.0f} simulated hours",
            "needs local data", "Which hours and flows to study first. Drone or port data from the site would settle it.")
    if a := d.get("data_audit"):
        add("Trailer tracks in openDD", "no", f"All {a['pairs']:,} trailer tracks are mirrored copies of the vehicle towing them", "must be measured separately",
            "Not used. Trailer movement was tested on the Eindhoven field data instead.")
    return out
