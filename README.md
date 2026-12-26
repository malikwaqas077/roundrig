# RoundRig

**Articulated trucks among human drivers at roundabouts, and a plain account of where the simulation can be believed.**

[Live demo](https://waqas-thinkcentre-m91p.tail92ae0.ts.net/roundrig/) · [Two-minute video](https://github.com/malikwaqas077/roundrig/releases/tag/v0.1.0) · [Methods](docs/methods.md) · [Assurance notes](docs/assurance.md) · [Operations manual](docs/manual.md)

![Roundabout](docs/junction.png)

I built this for the University of Glasgow and ORI.AI KTP (ref 215115). It is my own work and is not affiliated with either, or with the Port of Felixstowe. It is research software and must not control a real vehicle.

## What it does

| Need in the advert | In RoundRig |
|---|---|
| Predictive models of tractor and semi-trailer behaviour | Trailer model tested on real field recordings, with its limits when reversing |
| Socially aware multi-agent reinforcement learning | One PPO policy shared by every vehicle, trained by self-play, with a courtesy setting |
| Digital twin, reproducible and scalable | Dock Gate 1 Roundabout, Felixstowe, in SUMO. Versioned scenarios, and runs that repeat exactly |
| Safety and efficiency metrics for mixed traffic | Crashes, time to collision, hard braking, critical gap, journey times, trailer cut-in |
| Say where the models are and are not credible | A page of ten claims. Limits are in the code, so a worse result changes the verdict |

## Results

Learnt drivers were scored on twelve roundabouts not used in training, about 28,000 entries for each row.

| Drivers | Crashes per 1,000 entries | Close calls per 100 | Car journey |
|---|---|---|---|
| Human model, fitted to openDD | 0.07 | 0.8 | 25.2 s |
| Learnt, courtesy 0° | 5.4 | 6.3 | 24.8 s |
| Learnt, courtesy 20° | 3.4 | 5.2 | 24.9 s |
| Learnt, courtesy 45° | 1.6 | 4.0 | 24.9 s |
| Learnt, courtesy 20°, with the safety rule | 0.14 | 1.1 | 25.3 s |

- **Courtesy helps.** The same network, told to weigh others more, crashed less and took no longer.
- **It is not safe by itself.** A small fixed rule, separate from the network, removed 96% of its crashes. The human model is still at least as good.
- **Two of my ideas did not pay off as I expected.** A network trained only for itself crashed less (1.8) than the main one at 20°. Rewarding gaps that real drivers would take made braking gentler, but did not cut crashes. Each was trained once, so small differences may be chance.
- **Trailer:** 1.3° average heading error on 15 field tests that were held back, up to 14 km/h. In reverse, predictions are only good for about 2 m.
- **Real drivers:** critical gap 4.45 s on five recorded roundabouts and 4.43 s on two held back.
- **Felixstowe:** spacing behind entering cars fits (median 4.4 s, real 4.3 s). The gaps drivers turn down do not (8.1 s, real 4.45 s), so its delays should only be compared with each other.

While checking the data I found that all 1,985 trailer tracks in openDD are mirrored copies of the towing vehicle. They cannot validate a trailer model, so I used a different recording. `research/audit_opendd.py` shows the test.

![Dock Gate 1](docs/port.png)

## Try this
1. **Roundabout:** switch the safety rule off, set 500 vehicles an hour and run a few seeds.
2. **Truck:** set a 270° turn and a 10 m trailer.
3. **Felixstowe:** run 15:00 with 200% articulated trucks.
4. **Scenarios:** save, change one setting, save again, and open the old version.

## How it fits together

```
backend/roundrig/
  truck.py        tractor and trailer geometry, CD 116 check
  site.py         roundabout layouts and driving lines
  world.py        many roundabouts at once: car following, gap acceptance, safety rule, crashes
  policy.py       the learnt network, NumPy only
  twin.py         Dock Gate 1 in SUMO
  metrics.py      simulation measured the same way as the recordings
  credibility.py  claims, limits, verdicts
  scenario.py     versioned scenarios and fingerprints
research/         extraction, fitting, training, evaluation
```

## Run it

```bash
docker compose up --build        # http://localhost:8518/roundrig/
```
or
```bash
cd frontend && npm ci && npm run build
cd ../backend && uv sync && uv run uvicorn roundrig.api:app --port 8518
uv run pytest                    # 54 tests, about a minute
```

## Limits
- German drivers stand in for British ones, and only 132 heavy vehicles were seen turning a gap down.
- One lane, dry road, perfect sight. No pedestrians, cyclists or sensors.
- The learnt driver is not used at Dock Gate 1, which has two lanes and lies outside its training.
- Dock Road was never counted, so one flow there is an assumption with a slider.

Data: openDD (Breuer et al., 2020, CC BY-ND 4.0) and the Eindhoven field test (Gosar and Besselink, 2024, CC BY-ND 4.0), summary figures only. Map © OpenStreetMap contributors, ODbL. Traffic counts: Department for Transport, OGL v3.0. Design standard: DMRB CD 116, OGL v3.0. Code: MIT licence.
