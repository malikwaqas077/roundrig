import json

import pytest

from roundrig import config, scenario
from roundrig.credibility import claims

B = "/roundrig/api"
SPEC = dict(kind="junction", site="uk36", driver="human", flow=300, trucks=20, seed=7, seconds=60)


def test_health_and_page_headers(client):
    r = client.get(f"{B}/health")
    assert r.json()["ok"] and r.headers["x-frame-options"] == "DENY" and "default-src 'self'" in r.headers["content-security-policy"]
    assert client.get(f"{B}/nothing").status_code == 404


def test_run_then_repeat_gives_the_same_fingerprint(client):
    a = client.post(f"{B}/runs", json=SPEC).json()
    r = client.post(f"{B}/repeat", json=SPEC).json()
    assert r["same"] and r["first"] == a["result"]
    assert client.get(f"{B}/runs").json()[0]["result"] == a["result"]


@pytest.mark.parametrize("bad", [dict(flow=5000), dict(site="../etc"), dict(extra=1), dict(seconds=9999), dict(kind="other"), dict(seed=-1)])
def test_bad_scenarios_are_refused(client, bad):
    assert client.post(f"{B}/runs", json=SPEC | bad).status_code == 422


def test_versions(client):
    save = lambda **k: client.post(f"{B}/scenarios", json=dict(name="Morning", spec=SPEC | k)).json()          # noqa: E731
    assert save()["version"] == 1
    again = save()
    assert again["version"] == 1 and not again["new"]
    assert save(flow=400)["version"] == 2
    assert [s["spec"]["flow"] for s in client.get(f"{B}/scenarios").json()] == [400, 300]


def test_visitors_do_not_see_each_other(client):
    client.post(f"{B}/scenarios", json=dict(name="Mine", spec=SPEC))
    client.cookies.clear()
    assert client.get(f"{B}/scenarios").json() == []


def test_too_many_runs(client, monkeypatch):
    monkeypatch.setattr(scenario, "execute", lambda s: dict(metrics={}, play={}, result="x"))
    codes = [client.post(f"{B}/runs", json=SPEC).status_code for _ in range(31)]
    assert codes[:30] == [200] * 30 and codes[30] == 429


def test_swept_path(client):
    r = client.get(f"{B}/swept", params=dict(icd=36, island=18, turn=270)).json()
    longer = client.get(f"{B}/swept", params=dict(icd=36, island=18, turn=270, trailer=9.8)).json()
    assert r["kerb_clearance"] > 0 and longer["island_clearance"] < r["island_clearance"]
    assert client.get(f"{B}/swept", params=dict(icd=30, island=28)).status_code == 422


def test_digest_changes_with_the_scenario_and_only_then():
    a, b = scenario.Junction(**SPEC), scenario.Junction(**SPEC | dict(seed=8))
    assert scenario.digest(a) == scenario.digest(scenario.Junction(**SPEC)) != scenario.digest(b)


def results():
    return {n: json.loads((config.RESULTS / f"{n}.json").read_text()) for n in ("truck", "drivers", "cd116", "learning", "twin", "data_audit")}


def test_a_worse_result_changes_the_verdict():
    d = results()
    of = lambda text: next(c for c in claims(d) if text in c["claim"])                    # noqa: E731
    assert of("driving forwards")["verdict"] == "yes"
    for r in d["truck"]["runs"]:
        if "textbook" in r:
            r["textbook"]["rms"] = 9.0
    d["learning"]["learnt"]["crashes"] = d["learning"]["learnt"]["entries"] // 10
    assert of("driving forwards")["verdict"] == "no" and of("learnt driver")["verdict"] == "no"


def test_claims_survive_missing_files():
    assert claims({}) == [] and len(claims(results())) == 10
