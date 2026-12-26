# Operations manual

## Start and stop
```bash
docker compose up --build -d     # http://localhost:8518/roundrig/
docker compose logs -f
docker compose down
```
`GET /roundrig/api/health` answers `{"ok": true, "version": ..., "model": ...}`.

| Setting | Meaning | Default |
|---|---|---|
| `ROUNDRIG_BASE_PATH` | Address path | `/roundrig` |
| `ROUNDRIG_VAR_DIR` | Folder for the scenario database | `backend/var` |
| `ROUNDRIG_RESULTS_DIR` | Validation results | `backend/results` |
| `ROUNDRIG_SECURE_COOKIES` | `true` behind HTTPS | off |

## Run a scenario from a script
```bash
curl -s -X POST localhost:8518/roundrig/api/runs -H 'content-type: application/json' \
  -d '{"kind":"junction","site":"uk36","driver":"learnt","guard":true,"flow":400,"trucks":30,"seed":7,"seconds":120}'
```
The answer holds `metrics`, `play` (every position, every 0.4 s), and three fingerprints: `digest` for the scenario, `model` for the network, map and counts, `result` for the output. All fields and limits are in `/roundrig/api/docs`.

## Make a new release of the model
1. Get the source recordings (see [methods](methods.md)) and run `extract_opendd.py`, `fit_drivers.py`, `fit_truck.py`.
2. `python research/train.py 40 main.npz main.json` (about 40 minutes on four cores).
3. `python research/evaluate.py eval.json human= main=main.npz:0 main=main.npz:20 main=main.npz:45 guarded=main.npz:20:guard`
4. `python research/summarise.py eval.json main.json backend/results/learning.json`
5. Read the Credibility page. **If a verdict got worse, do not release.**
6. Copy the weights to `backend/roundrig/data/policy.npz`, run `uv run pytest`, then tag.

Saved scenarios made with an older model are marked in the app. Open and run them again to compare.

## Use another roundabout
Add a line to `SITES` in `site.py`: outer diameter, island diameter, arm angles. For a real junction, save an OpenStreetMap extract, adapt `research/build_twin.sh`, and fill in `ARMS` and the hourly counts in `twin.py`.

## When something is wrong

| You see | Likely cause | Do |
|---|---|---|
| "The simulator is busy" | Two runs at a time is the limit | Wait, or raise `SLOTS` in `api.py` |
| "That is a lot of runs" | 30 runs in five minutes from one browser | Wait five minutes |
| The two runs of *Check it repeats* differ | A NumPy or SUMO version changed between them | Restore `uv.lock`, then report it |
| Felixstowe fails, Roundabout works | SUMO did not start | `python -c "import sumo; print(sumo.SUMO_HOME)"`, reinstall `eclipse-sumo` |

## Hand-over in half a day
1. Run one scenario in the app and the same one with `curl`. Compare fingerprints.
2. Change `GUARD` in `world.py` to 0, run the tests, and see which one fails.
3. Read `truck.py` (100 lines) with the Truck page open.
4. Add a roundabout and run it.
