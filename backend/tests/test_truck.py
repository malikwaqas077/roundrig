import numpy as np
import pytest

from roundrig.truck import CD116, TRUCK, box, cd116_check, pull, steady_inner_radius, trailer_rate


def circle(radius, turns=3.0, step=0.1):
    a = np.arange(0, turns * 2 * np.pi, step / radius)
    return radius * np.c_[np.cos(a), np.sin(a)]


def test_straight_line_stays_straight():
    q = pull(np.c_[np.arange(0, 50, 0.25), np.zeros(200)])
    assert np.allclose(q["tractor"], 0) and np.allclose(q["trailer"], 0)
    assert q["axles"][-1][0] == pytest.approx(49.75 - 3.8 + 0.67 - 7.5)


@pytest.mark.parametrize("radius", [12.0, 16.0, 25.0])
def test_long_circle_reaches_the_textbook_radius(radius):
    """After several turns, plain geometry gives where each axle must be."""
    q = pull(circle(radius))
    drive = np.sqrt(radius ** 2 - TRUCK.wheelbase ** 2)
    axles = np.sqrt(drive ** 2 + TRUCK.fifth_wheel ** 2 - TRUCK.trailer_base ** 2)
    assert np.hypot(*q["drive"][-1]) == pytest.approx(drive, abs=0.05)
    assert np.hypot(*q["axles"][-1]) == pytest.approx(axles, abs=0.05)


def test_folded_trailer_straightens_forwards_and_folds_more_in_reverse():
    assert trailer_rate(1.0, 0.0, 0.2) > 0      # the trailer turns towards the tractor
    assert trailer_rate(-1.0, 0.0, 0.2) < 0     # and away from it when reversing


def test_step_length_hardly_matters():
    a, b = (pull(circle(15, 0.5, s))["trailer"][-1] for s in (0.25, 0.05))
    assert abs(a - b) < np.radians(1.5)


def test_cd116_table_is_explained_by_one_trailer():
    r = cd116_check()
    assert len(r["rows"]) == len(CD116) and r["spread"] < 0.1 and r["worst"] < 0.1


def test_longer_trailers_cut_in_more():
    assert steady_inner_radius(17, 9) < steady_inner_radius(17, 7.5) < 17


def test_box_corners():
    c = box(np.array([[1.0, 2.0]]), np.array([np.pi / 2]), 4.0, 2.0)[0]
    assert c[:, 0].min() == pytest.approx(0) and c[:, 1].max() == pytest.approx(4)
