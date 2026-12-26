# Assurance notes

These notes show where RoundRig's evidence could feed a safety case for an automated truck. They are not a safety case. I have not worked on an approved automated vehicle.

## Where the rules stand
- The **Automated Vehicles Act 2024** requires a statement of safety principles (section 2). A [public consultation on a draft](https://www.gov.uk/government/consultations/automated-vehicles-statement-of-safety-principles) closed on 9 September 2026. On 26 December 2026 the government page still said the feedback was being analysed, so the table below uses the **draft** wording.
- The draft sets the standard at "careful and competent human drivers" and describes it through behaviour. It does not give a number.
- [ISO 34503:2023](https://www.iso.org/standard/78952.html) sets out how to describe an operational design domain (ODD), the conditions a system is built for.

## The draft principles and what RoundRig offers

| Draft principle | Evidence here | Gap |
|---|---|---|
| 1. Follow traffic law and the Highway Code | Vehicles give way to traffic already on the roundabout and circulate clockwise | No signs, signals, lane rules or speed limits beyond a cruising speed |
| 2. Keep control at all times | Trailer swept path, tested against a real truck up to 14 km/h | No tyre slip, load, gradient or roll-over |
| 3. Predict, detect and respond to hazards | Time to collision, hard braking, crash counts | Perfect sight is assumed. No sensors |
| 4. Adapt to road and weather | Speed follows the curve | Dry road and daylight only |
| 5. Behave predictably | Gaps are compared with those real drivers took | German drivers, not UK ones |
| 6. Improve road safety for all | Effect of each driver type on the others | Simulation only |
| 7. Interact safely, above all with those most at risk | Not covered | No pedestrians or cyclists |
| 8. Emergency services | Not covered | |
| 9. Stay within design limits | The ODD below, and the Credibility page | The app does not watch the limits while running |
| 10. Suit the territory | UK layouts from CD 116, a real Felixstowe junction, UK traffic counts | Local driving behaviour not measured |

## The simulator's own limits

| Attribute | Inside | Outside |
|---|---|---|
| Road | Single-lane roundabouts, 34.5 to 46 m across, 3 or 4 arms | Two-lane rings, signals, mini roundabouts |
| Vehicles | Cars, one 16.5 m articulated truck | Vans, buses, drawbar trailers, abnormal loads |
| Road users | Drivers | Pedestrians, cyclists, motorcyclists, emergency vehicles |
| Traffic | 180 to 560 vehicles an hour on each arm, 5 to 40% trucks | Blocked exits, incidents |
| Weather and light | Dry, clear | Everything else |
| Speed | Up to about 34 km/h | Faster approaches |

Dock Gate 1 is a two-lane roundabout. It runs in SUMO with SUMO's drivers. The learnt driver is **not** used there because the junction is outside its limits.

## How I would build the argument

1. **Claim:** the simulator predicts what matters for a named decision, inside a named ODD.
2. **Evidence:** measured error on data not used for fitting, against a limit agreed beforehand. `credibility.py` works this way.
3. **Counter-evidence:** results that fail stay visible. The learnt driver without the safety rule, delays at Dock Gate 1, and long reversing predictions are examples.
4. **Independent rule:** the learnt network can only ask to go. `World.pedals` holds a separate fixed rule that can refuse. It can be reviewed on its own without understanding the network.
5. **Traceability:** each result carries fingerprints of the scenario, model and output.

## Hazards found while building

| Found | Effect | What I did |
|---|---|---|
| Trailer tracks in openDD are mirrored copies of the towing vehicle | A trailer model "validated" on them would prove nothing | `audit_opendd.py` tests every pair. Used a field test with real trailer sensors instead |
| A learnt driver kept "go" until too late to stop, then entered about a second ahead of a car | Most of its crashes | Added the safety rule and measured both |
| SUMO changes lane in one step | A trailer following it swung across the road | Spread the move over three seconds for the trailer and the drawing. Gap measurements are untouched |
| Time to collision along a single line always reached zero where paths merge | A safety measure that said nothing | Replaced with a check that moves both bodies along their own paths |
