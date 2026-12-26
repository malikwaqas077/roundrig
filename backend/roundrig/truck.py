"""Tractor and semi-trailer geometry.

The front bumper centre follows the driving line. Everything behind it is pulled along: the drive axle follows the
steered axle, the fifth wheel sits just ahead of the drive axle, and the trailer axles follow the fifth wheel.
Dimensions are those of the truck in the TU Eindhoven field test (Gosar and Besselink, 2024), so the numbers in the
credibility report were measured on the same vehicle that drives in the simulator.
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Truck:
    wheelbase: float = 3.8          # steered axle to drive axle
    fifth_wheel: float = 0.67       # ahead of the drive axle
    trailer_base: float = 7.5       # fifth wheel to the middle trailer axle
    front_overhang: float = 1.4
    trailer_front: float = 1.6      # trailer body ahead of the fifth wheel
    trailer_length: float = 13.6
    width: float = 2.55
    tractor_length: float = 6.0

    @property
    def length(self) -> float:
        """Front bumper to the back of the trailer when straight."""
        return self.front_overhang + self.wheelbase - self.fifth_wheel - self.trailer_front + self.trailer_length


@dataclass(frozen=True)
class Car:
    length: float = 4.5
    width: float = 1.85
    front_overhang: float = 0.9
    wheelbase: float = 2.7


TRUCK, CAR = Truck(), Car()


def trailer_rate(speed, yaw_rate, articulation, truck: Truck = TRUCK):
    """How fast the trailer turns. The sideways speed of the fifth wheel, seen from the trailer, over its length."""
    return (speed * np.sin(articulation) + truck.fifth_wheel * yaw_rate * np.cos(articulation)) / truck.trailer_base


def pull(xy: np.ndarray, truck: Truck = TRUCK) -> dict:
    """Pull the truck along an evenly spaced line of front-axle points. Returns heading of both units at each point."""
    step = np.diff(xy, axis=0)
    ds = np.hypot(*step.T)
    course = np.unwrap(np.arctan2(step[:, 1], step[:, 0]))
    n = len(xy)
    h1, h2 = np.empty(n), np.empty(n)
    h1[0] = h2[0] = course[0]
    for k in range(n - 1):
        steer = course[k] - h1[k]
        turn = np.sin(steer) / truck.wheelbase                       # radians per metre moved by the steered axle
        along = np.cos(steer)                                        # drive axle metres per steered axle metre
        h1[k + 1] = h1[k] + ds[k] * turn
        h2[k + 1] = h2[k] + ds[k] * trailer_rate(along, turn, h1[k] - h2[k], truck)
    steer = np.r_[course - h1[:-1], 0.0]
    drive = xy - truck.wheelbase * np.c_[np.cos(h1), np.sin(h1)]
    hitch = drive + truck.fifth_wheel * np.c_[np.cos(h1), np.sin(h1)]
    axles = hitch - truck.trailer_base * np.c_[np.cos(h2), np.sin(h2)]
    return dict(tractor=h1, trailer=h2, steer=steer, drive=drive, hitch=hitch, axles=axles)


def box(centre, heading, length, width):
    """Corners of a rectangle, shape (..., 4, 2)."""
    c, s = np.cos(heading)[..., None], np.sin(heading)[..., None]
    u = np.array([1, 1, -1, -1]) * np.asarray(length)[..., None] / 2
    v = np.array([1, -1, -1, 1]) * np.asarray(width)[..., None] / 2
    return np.stack([centre[..., 0:1] + u * c - v * s, centre[..., 1:2] + u * s + v * c], -1)


def steady_inner_radius(outer: float, trailer_base: float, front: float = 5.2, truck: Truck = TRUCK) -> float:
    """Innermost radius the vehicle covers when circling with its outer front corner at `outer`."""
    half = truck.width / 2
    drive = np.sqrt(outer ** 2 - front ** 2) - half
    return float(np.sqrt(drive ** 2 + truck.fifth_wheel ** 2 - trailer_base ** 2) - half)


# DMRB CD 116 revision 2, table 3.8: central island diameter, R1, R2, smallest inscribed circle (all metres).
CD116 = [(4, 3.0, 13.0, 28.0), (6, 4.0, 13.4, 28.8), (8, 5.0, 13.9, 29.8), (10, 6.0, 14.4, 30.8), (12, 7.0, 15.0, 32.0),
         (14, 8.0, 15.6, 33.2), (16, 9.0, 16.3, 34.6), (18, 10.0, 17.0, 36.0)]


def cd116_check(front: float = 5.2) -> dict:
    """CD 116 does not print the design vehicle's trailer length. If our geometry is right, a single length must explain
    every row of its table, so solve each row for that length and see how much the answers differ."""
    half = TRUCK.width / 2
    rows = []
    for island, r1, r2, icd in CD116:
        drive = np.sqrt(r2 ** 2 - front ** 2) - half
        rows.append(dict(island=island, r1=r1, r2=r2, icd=icd,
                         implied=float(np.sqrt(drive ** 2 + TRUCK.fifth_wheel ** 2 - (r1 + half) ** 2))))
    base = float(np.mean([r["implied"] for r in rows]))
    for r in rows:
        r["model_r1"] = steady_inner_radius(r["r2"], base, front)
    return dict(trailer_base=base, spread=float(np.ptp([r["implied"] for r in rows])), rows=rows,
                worst=max(abs(r["model_r1"] - r["r1"]) for r in rows),
                our_truck=[dict(island=i, r1=r1, r2=r2, ours=steady_inner_radius(r2, TRUCK.trailer_base)) for i, r1, r2, _ in CD116])
