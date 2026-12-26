import numpy as np
import pytest

from roundrig import twin


def test_balance_keeps_the_counted_totals():
    into, out = dict(a=300, b=200, c=100), dict(a=250, b=150, c=200)
    m = twin.balance(into, out)
    for k in into:
        assert sum(v for (a, _), v in m.items() if a == k) == pytest.approx(into[k], rel=0.01)
        assert sum(v for (_, b), v in m.items() if b == k) == pytest.approx(out[k], rel=0.01)
    assert ("a", "a") not in m


@pytest.mark.parametrize("hour", range(7, 19))
def test_every_counted_hour_balances(hour):
    d = twin.demand(hour)
    assert sum(d["cars"].values()) == pytest.approx(sum(d["into"].values()), rel=0.02)
    assert min(d["cars"].values()) >= 0 and min(d["trucks"].values()) >= 0


def test_port_scales_trucks_only():
    a, b = twin.demand(8), twin.demand(8, port=2.0)
    assert sum(b["trucks"].values()) == pytest.approx(2 * sum(a["trucks"].values()))
    assert a["cars"] == b["cars"]


def test_simulation_repeats_and_trailers_never_jump():
    f = twin.demand(15)
    a, b = (twin.simulate(f, 200, 4, keep=(60, 200)) for _ in range(2))
    assert a == b and a["finished"] > 20 and a["swept"]["trucks"] > 0
    for v in a["frames"]["vehicles"]:
        if v["kind"]:
            p = np.array(v["poses"])
            assert np.hypot(*np.diff(p[:, :2], axis=0).T).max() < 11            # 27 m/s, 0.4 s apart
            turn = np.abs((p[:, 2] - p[:, 5] + np.pi) % (2 * np.pi) - np.pi)
            assert turn.max() < np.radians(75)


def test_a_lane_change_is_spread_out():
    rows = [(k * 0.2, 2.0 * k, 0.0 if k < 10 else 3.2, 10.0, "a_0", 2.0 * k) for k in range(40)]
    g = np.array([r[:3] for r in twin.glide(rows)])
    assert np.abs(np.diff(g[:, 2])).max() < 0.5 and g[-1, 2] == pytest.approx(3.2) and np.allclose(g[:, 1], 2.0 * np.arange(40))
