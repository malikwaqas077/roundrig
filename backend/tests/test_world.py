import numpy as np
import pytest

from roundrig.metrics import critical_gap, gaps, run
from roundrig.policy import load
from roundrig.site import SITES, line, tables
from roundrig.world import World, overlap


def rect(x, y, h=0.0, ln=4.0, w=2.0):
    from roundrig.truck import box
    return box(np.array([[x, y]]), np.array([h]), ln, w)


def test_overlap():
    a = rect(0, 0)
    assert overlap(a, rect(3.9, 0))[0] and not overlap(a, rect(4.1, 0))[0]
    assert not overlap(a, rect(2.6, 2.6, -np.pi / 4))[0]      # corners near, bodies apart


@pytest.mark.parametrize("site", list(SITES))
def test_traffic_goes_clockwise_and_trucks_clear_the_island(site):
    s = SITES[site]
    t = tables(s)
    for p in np.flatnonzero(t["valid"][:16]):
        assert np.all(np.diff(t["theta"][p]) > -1e-6)        # theta grows in the direction of travel
    xy = line(s, 0, 1, 0)
    a = np.unwrap(np.arctan2(xy[:, 1], xy[:, 0]))
    ring = np.hypot(*xy.T) < s.icd / 2 - 1
    assert a[ring][-1] < a[ring][0]                          # clockwise on the map: keep left


def test_critical_gap_recovers_a_known_answer():
    r = np.random.default_rng(3)
    need = np.exp(r.normal(np.log(4.4), 0.2, 4000))
    offers = r.exponential(4.0, (4000, 40)) + 1
    refused, taken = [], []
    for n, o in zip(need, offers, strict=True):
        k = int(np.argmax(o >= n))
        refused.append(o[:k].max() if k else 0.05)
        taken.append(o[k])
    refused, taken = np.array(refused), np.array(taken)
    assert critical_gap(refused, taken)[0] == pytest.approx(need.mean(), rel=0.02)
    # Only drivers seen refusing a gap can be used in practice. They are choosier, so the answer reads high.
    some = refused > 0.1
    assert 1.03 < critical_gap(refused[some], taken[some])[0] / need.mean() < 1.12


def test_gaps_reads_the_next_vehicle():
    #        batch arm time own uid kind entered
    p = [(0, 0, 1.0, False, 1, 0, 0), (0, 0, 5.0, True, 2, 0, 0), (0, 0, 8.5, False, 3, 0, 0)]
    g = gaps(p)[0]
    assert g["next"] == 3.5 and g["accepted"] == 7.5


def world(**k):
    return World(list(SITES.values()), 6, seed=5, flow=350, trucks=0.25, **k)


def test_same_seed_same_run():
    a, b = run(world(), 60), run(world(), 60)
    assert a == b and a["entries"] > 50


def test_human_model_is_safe_and_close_to_real_drivers():
    m = run(world(), 400)
    assert m["collisions"] <= 1
    assert abs(m["car"]["next_vehicle"][2] - 4.3) < 0.6      # median of the seven recorded roundabouts


def test_vehicles_do_not_vanish():
    w = world()
    for _ in range(600):
        w.spawn()
        w.look_around()
        w.step()
    assert w.count.sum() == w.on.sum() + len(w.log["done"]) + 2 * w.log["hits"]


def test_always_go_crashes_and_the_counter_sees_it():
    m = run(world(learnt=1.0), 120, lambda o: np.ones(o.shape[:2], bool))
    assert m["collisions"] > 5 and m["close_calls_per_100"] > 5


def test_never_go_stops_everyone_at_the_line():
    w = world(learnt=1.0)
    run(w, 120, lambda o: np.zeros(o.shape[:2], bool))
    assert not w.log["hits"] and not w.log["done"]


def test_time_to_collision_shrinks_with_distance():
    w = World([SITES["uk40"]], 1, slots=4, seed=1, flow=100, trucks=0)
    w.on[0, :2], w.path[0, :2] = True, 2                     # arm 0 to arm 2
    line_ = w.per("line")[0, 0]
    w.s[0, :2], w.v[0, :2] = (line_ + 1, line_ + 13), (8.0, 2.0)
    far = w.time_to_collision()
    w.s[0, 0] += 3
    near = w.time_to_collision()
    assert list(near) == [(0, 0, 1)] and near[(0, 0, 1)] < far[(0, 0, 1)]


def test_the_safety_rule_blocks_a_reckless_driver():
    go = lambda o: np.ones(o.shape[:2], bool)                                             # noqa: E731
    free, guarded = (run(world(learnt=1.0, guard=g), 120, go) for g in (False, True))
    assert guarded["collisions"] <= 1 < free["collisions"] and guarded["entries"] > 0.7 * free["entries"]


def test_the_learnt_network_gives_way_to_someone_close():
    w = world(learnt=1.0, courtesy=20.0)
    m = run(w, 200, load())
    assert m["entries"] > 100 and 1000 * m["collisions"] / m["entries"] < 15
