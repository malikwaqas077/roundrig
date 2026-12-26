"""Many roundabouts at once, many vehicles in each, all acting together in 0.2 s steps.

Every vehicle keeps to its driving line and controls its speed. Two kinds of driver can be mixed:
  human   car following (Intelligent Driver Model) plus gap acceptance, with numbers fitted to real roundabouts
  learnt  a neural network shared by all vehicles, trained by reinforcement learning (see policy.py)
A learnt driver makes one choice each step: go, or give way. Before the line, giving way means stopping at it; on the ring it
means easing off to let someone in. The same calibrated controller works the pedals for both kinds of driver, so learning only
decides the hard part. Bad entries are not prevented; they are counted.
"""

from dataclasses import dataclass

import numpy as np

from .site import APPROACH, BRAKE, DS, A, Site, tables
from .truck import CAR, TRUCK, box

DT = 0.2
LEN = np.array([CAR.length, TRUCK.length])
OBS = 25
GUARD = 1.4                          # seconds. An optional rule, separate from the network, that refuses entries tighter than this


@dataclass(frozen=True)
class Drivers:
    """Index 0 cars, 1 heavy vehicles. Spread, speeds and pulling away come from openDD (research/fit_drivers.py).

    `gap_median` is the gap a driver looks for. The gap they are then measured to accept is longer, because they also
    need time to get in, so this input was set by matching the measured result (4.45 s cars) and not copied from it."""

    gap_median: tuple = (2.9, 3.7)
    gap_sigma: tuple = (0.218, 0.188)
    accel: tuple = (1.6, 1.0)
    headway: tuple = (0.9, 1.3)
    standstill: float = 2.0
    start: float = 1.0
    clear: tuple = (1.45, 1.6)        # seconds between crossing in front of someone and them arriving


class World:
    def __init__(self, sites: list[Site], batch: int, slots: int = 26, seed: int = 0, flow: float = 450.0, trucks: float = 0.15,
                 learnt: float | np.ndarray = 0.0, courtesy: float | None = 20.0, drivers: Drivers = Drivers(), gap_scale: float = 1.0, guard: bool = False):
        self.guard = guard
        self.rng = np.random.default_rng(seed)
        self.sites, self.B, self.N, self.d, self.gap_scale = sites, batch, slots, drivers, gap_scale
        T = [tables(s) for s in sites]
        size = max(t["theta"].shape[1] for t in T)

        def stack(key):
            out = [t[key] if t[key].ndim < 2 else np.pad(t[key], [(0, 0), (0, size - t[key].shape[1])] + [(0, 0)] * (t[key].ndim - 2), "edge") for t in T]
            return np.stack(out)

        self.T = {k: stack(k) for k in ("theta", "vmax", "line", "out", "end", "pose", "merge", "exit_theta")}
        self.ring = np.array([t["ring"] for t in T])
        self.arms = np.array([len(s.arms) for s in sites])
        self.size = size
        self.site = np.arange(batch) % len(sites)
        self.flow = np.broadcast_to(np.asarray(flow, float), (batch,)).copy()       # vehicles an hour on each arm
        self.trucks = np.broadcast_to(np.asarray(trucks, float), (batch,)).copy()
        self.learnt_share, self.courtesy_set = learnt, courtesy
        z = lambda dtype=float: np.zeros((batch, slots), dtype)                    # noqa: E731
        self.on, self.kind, self.path, self.arm = z(bool), z(int), z(int), z(int)
        self.s, self.v, self.a, self.gap, self.born, self.wait = z(), z(), z(), z(), z(), z()
        self.learnt, self.court, self.uid, self.entered, self.held = z(bool), z(), z(int), z(), z()
        self.queue = np.zeros((batch, A))
        self.first = np.full((batch, A), np.nan)
        self.last_pass = np.full((batch, A), -1e9)
        self.t, self.count = 0.0, np.zeros(batch, int)
        self.log = dict(done=[], entry=[], hits=0, hard=0, steps=0, passes=[])
        self.hit, self.where = z(bool), np.zeros(len(sites), int)          # crashes on each layout

    # ---- look-ups
    def look(self, key, s=None):
        s = self.s if s is None else s
        i = np.clip((s / DS).astype(int), 0, self.size - 1)
        return self.T[key][self.site[:, None], self.path, i]

    def per(self, key):
        return self.T[key][self.site[:, None], self.path]

    # ---- arrivals
    def spawn(self):
        lam = self.flow[:, None] / 3600 * DT * (np.arange(A)[None] < self.arms[self.site][:, None])
        new = self.rng.random((self.B, A)) < lam
        self.first = np.where(new & (self.queue == 0), self.t, self.first)
        self.queue += new
        for b, arm in zip(*np.nonzero(self.queue), strict=True):
            same = self.on[b] & (self.arm[b] == arm)
            rear = (self.s[b] - LEN[self.kind[b]])[same]
            free = np.flatnonzero(~self.on[b])
            if not len(free) or (len(rear) and rear.min() < 12):
                continue
            i, r = free[0], self.rng
            k = int(r.random() < self.trucks[b])
            n = self.arms[self.site[b]]
            e = (arm + r.integers(1, n)) % n
            self.queue[b, arm] -= 1
            self.on[b, i], self.kind[b, i], self.arm[b, i], self.path[b, i] = True, k, arm, k * A * A + arm * A + e
            v0 = 8.5
            if len(rear):
                lead = np.flatnonzero(same)[rear.argmin()]
                v0 = min(v0, np.sqrt(self.v[b, lead] ** 2 + 2 * 1.5 * max(rear.min() - 3, 0)))
            self.s[b, i], self.v[b, i], self.a[b, i], self.wait[b, i] = 0.0, v0, 0.0, 0.0
            self.gap[b, i] = self.gap_scale * self.d.gap_median[k] * np.exp(self.d.gap_sigma[k] * r.standard_normal())
            self.born[b, i] = self.first[b, arm] if np.isfinite(self.first[b, arm]) else self.t
            self.first[b, arm] = self.t if self.queue[b, arm] > 0 else np.nan
            self.learnt[b, i] = r.random() < self.learnt_share
            self.court[b, i] = np.radians(self.courtesy_set if self.courtesy_set is not None else r.uniform(0, 60))
            self.uid[b, i], self.entered[b, i], self.held[b, i], self.hit[b, i] = self.count[b], -1.0, 0.0, False
            self.count[b] += 1

    # ---- who matters to whom
    def look_around(self):
        L = LEN[self.kind]
        R = self.ring[self.site][:, None]
        line, out = self.per("line"), self.per("out")
        th_f = self.look("theta")
        th_r = self.look("theta", self.s - L)
        inring = self.on & (self.s >= line) & (self.s - L < out)
        # vehicle ahead: same approach, on the ring, or leaving by the same arm
        si, sj = self.s[:, :, None], self.s[:, None, :]
        eye = np.eye(self.N, dtype=bool)[None]
        other = self.on[:, None, :] & self.on[:, :, None] & ~eye
        big = 1e3
        rear_j = (self.s - L)[:, None, :]
        same_arm = self.arm[:, :, None] == self.arm[:, None, :]
        g_app = np.where(other & same_arm & (sj > si) & (rear_j < line[:, None, :]), rear_j - si, big)
        nose = np.mod(th_f[:, None, :] - th_f[:, :, None], 2 * np.pi)      # how far ahead its front is, then take off its length
        ahead = nose - (th_f - th_r)[:, None, :]
        room = (self.per("exit_theta") - th_f)[:, :, None]
        before = np.maximum(line - self.s, 0)[:, :, None]
        reach = (ahead < room - 0.05) & (si < out[:, :, None])
        ring_j = inring[:, None, :]
        g_ring = np.where(other & ring_j & reach & ~(same_arm & (sj < si)), ahead * R[:, :, None] + before, big)
        ex = np.mod(self.path, A)
        left_i, left_j = (out - self.s)[:, :, None], (out - self.s)[:, None, :]
        same_exit = ex[:, :, None] == ex[:, None, :]
        g_out = np.where(other & same_exit & (left_j < left_i) & (sj > out[:, None, :]) & (si > line[:, :, None]), left_i - left_j - L[:, None, :], big)
        g_all = np.minimum(np.minimum(g_app, g_ring), g_out)
        lead = g_all.argmin(2)
        gap = np.take_along_axis(g_all, lead[:, :, None], 2)[:, :, 0]
        vl = np.take_along_axis(self.v, lead, 1)
        lead_app = g_app.argmin(2)
        gap_app = np.take_along_axis(g_app, lead_app[:, :, None], 2)[:, :, 0]
        # vehicles going round that will reach my conflict point: metres to go and seconds to go
        m = self.per("merge")
        togo = np.mod(m[:, :, None] - th_f[:, None, :], 2 * np.pi)
        stays = (self.per("exit_theta") - th_f)[:, None, :] > togo
        front_in = self.on & (self.s >= line - 0.5) & (self.s < out)
        blocked = other & ring_j & (np.mod(th_f[:, None, :] - m[:, :, None], 2 * np.pi) < np.mod(th_f - th_r, 2 * np.pi)[:, None, :] + 0.02)
        clears = (np.mod(m[:, :, None] - th_r[:, None, :], 2 * np.pi) * R[:, :, None]) / np.maximum(self.v, 1.0)[:, None, :]
        near = other & front_in[:, None, :] & (togo < 4.7)
        dist = np.where(near & stays, togo * R[:, :, None], big)
        secs = dist / np.maximum(self.v, 4.0)[:, None, :]
        self.near = dict(gap=gap, vl=vl, lead=lead, gap_app=gap_app, vl_app=np.take_along_axis(self.v, lead_app, 1),
                         al=np.take_along_axis(self.a, lead, 1), al_app=np.take_along_axis(self.a, lead_app, 1), dist=dist, secs=secs,
                         blocked=blocked.any(2), clears=np.where(blocked, clears, 0).max(2), leaving=np.where(near & ~stays, togo * R[:, :, None], big).min(2),
                         to_line=line - self.s, to_merge=line - self.s + 0.28 * R)
        return self.near

    # ---- drivers
    def follow(self, gap, vl, vdes, amax, brake, al=0.0):
        """IDM with the constant-acceleration correction of Kesting, Treiber and Helbing (2010), so that a vehicle merging
        in close ahead at a similar speed causes a gentle response instead of an emergency stop."""
        T = np.take(self.d.headway, self.kind)
        s, v = np.maximum(gap, 0.3), self.v
        dv = v - vl
        want = self.d.standstill + np.maximum(0, v * T + v * dv / (2 * np.sqrt(amax * brake)))
        idm = amax * (1 - (v / np.maximum(vdes, 0.5)) ** 4 - (want / s) ** 2)
        al = np.minimum(al, amax)
        cah = np.where(vl * dv <= -2 * s * al, v ** 2 * al / np.maximum(vl ** 2 - 2 * s * al, 1e-3), al - np.maximum(dv, 0) ** 2 / (2 * s))
        c = 0.98
        soft = (1 - c) * idm + c * (cah + brake * np.tanh((idm - cah) / brake))
        return np.where(idm >= cah, idm, soft)

    def pedals(self):
        """Acceleration if the driver goes, acceleration if they give way, and whether the human model would go."""
        n = self.near
        amax, brake = np.take(self.d.accel, self.kind), np.take(BRAKE, self.kind)
        amax = amax * (1 + self.d.start * np.clip(1 - self.v / 6, 0, 1))                 # pulling away is brisker than cruising
        vdes = self.look("vmax", self.s + self.v * 0.4)
        go = self.follow(n["gap"], n["vl"], vdes, amax, brake, n["al"])
        d = np.maximum(n["to_line"] - 0.5, 0)
        need = self.v ** 2 / (2 * np.maximum(d, 0.05))
        stop = np.where(need > 0.8 * brake, -need * 1.05, np.minimum(1.0, (np.sqrt(2 * 0.7 * brake * d) - self.v) / 0.6 - 0.4 * (d < 0.2)))
        stop = np.minimum(stop, self.follow(n["gap_app"], n["vl_app"], vdes, amax, brake, n["al_app"]))
        before = n["to_line"] > 0
        can_stop = self.v ** 2 / (2 * np.maximum(n["to_line"], 0.05)) < 4.5
        ease = np.minimum(go, np.clip((0.55 * vdes - self.v) / 1.5, -1.5, 1.0))
        way = np.where(before, np.where(can_stop, np.where(n["to_line"] < 45, stop, go), go), ease)
        nxt = n["secs"].min(2)
        reach = np.maximum(n["to_merge"], 0)
        t_me = (-self.v + np.sqrt(self.v ** 2 + 2 * amax * reach)) / amax
        since = np.clip(self.t - np.take_along_axis(self.last_pass, self.arm, 1), 0, 20)
        ok = (since + nxt >= self.gap) & (nxt >= t_me + np.take(self.d.clear, self.kind)) & (n["clears"] < t_me - 0.3)
        ok &= (n["gap"] > n["to_line"] + 6) | ((n["vl"] > 2.5) & (n["gap"] > -2.5))     # never stop half way in
        self.room = ((nxt >= t_me + GUARD) & (n["clears"] < t_me) & (n["gap"] > n["to_line"] - 1)) | ~before
        return go, way, ok | ~before

    def observe(self):
        n = self.near
        k = np.sort(n["secs"], 2)[:, :, :3]
        order = np.argsort(n["secs"], 2)[:, :, :3]
        d3 = np.take_along_axis(n["dist"], order, 2)
        v3 = np.take_along_axis(np.broadcast_to(self.v[:, None], n["dist"].shape), order, 2)
        far = d3 > 500
        big3 = np.take_along_axis(np.broadcast_to(self.kind[:, None], n["dist"].shape), order, 2) * ~far
        tl = n["to_line"]
        since = np.clip(self.t - np.take_along_axis(self.last_pass, self.arm, 1), 0, 10)
        amax = np.take(self.d.accel, self.kind) * (1 + self.d.start * np.clip(1 - self.v / 6, 0, 1))
        mine = (-self.v + np.sqrt(self.v ** 2 + 2 * amax * np.maximum(n["to_merge"], 0))) / amax
        o = np.concatenate([np.stack([
            self.v / 10, np.clip(tl, -20, 60) / 30, (tl > 0) * 1.0, self.kind * 1.0, np.clip(n["gap"], 0, 50) / 25, (np.minimum(n["vl"], 12) - self.v) / 10,
            self.look("vmax", self.s + self.v * 0.4) / 10, n["blocked"] * 1.0, np.clip(n["leaving"], 0, 40) / 20, since / 5, np.minimum(self.held, 30) / 15,
            np.minimum(mine, 8) / 4, np.clip(n["secs"].min(2) - mine, -4, 8) / 4, np.clip(n["clears"] - mine, -4, 4) / 4,
            self.court, self.ring[self.site][:, None] / 15 * np.ones_like(self.v)], 2),
            np.where(far, 2.0, np.minimum(k, 10) / 5), np.where(far, 1.0, v3 / 10), big3 * 1.0], 2)
        return o.astype(np.float32)

    # ---- one step
    def step(self, choice=None):
        """`choice` is True where a learnt driver decides to go."""
        go, way, ok = self.pedals()
        if choice is not None:
            allowed = choice & self.room if self.guard else choice
            ok = np.where(self.learnt, allowed, ok)
        acc = np.where(ok, go, way)
        acc = np.where(self.on, np.clip(acc, -6.0, 2.5), 0)
        v = np.clip(self.v + acc * DT, 0, 14)
        self.a = (v - self.v) / DT
        s_old = self.s
        self.s = np.where(self.on, self.s + 0.5 * (v + self.v) * DT, self.s)
        self.v = np.where(self.on, v, 0)
        self.t += DT
        line = self.per("line")
        self.crossed = self.on & (s_old < line) & (self.s >= line)
        self.held += DT * (self.on & (self.s < line) & (self.v < 1.0) & (self.s > line - 15))
        n = self.near
        for b, i in zip(*np.nonzero(self.crossed), strict=True):
            self.entered[b, i] = self.t
        # passes of each conflict point by vehicles going round
        th = self.look("theta")
        th0 = self.look("theta", s_old)
        for a in range(A):
            m = self.T["merge"][self.site, a * A + (a + 1) % A][:, None]
            own = self.arm == a
            passed = self.on & (np.floor((th - m) / (2 * np.pi)) > np.floor((th0 - m) / (2 * np.pi))) & (self.s < self.per("out"))
            going = passed & ~own
            self.last_pass[:, a] = np.where(going.any(1), self.t, self.last_pass[:, a])
            for b, i in zip(*np.nonzero(passed), strict=True):
                self.log["passes"].append((b, a, self.t, bool(own[b, i]), int(self.uid[b, i]), int(self.kind[b, i]), float(self.entered[b, i])))
        self.crossed_next = np.where(self.crossed, n["secs"].min(2), 0)
        self.crash()
        self.log["hard"] += int((self.on & (self.a < -3.5) & (self.v > 2)).sum())
        self.log["steps"] += int(self.on.sum())
        end = self.on & (self.s > self.per("end"))
        for b, i in zip(*np.nonzero(end), strict=True):
            free = self.per("end")[b, i]
            self.log["done"].append((int(b), int(self.kind[b, i]), float(self.t - self.born[b, i]), float(free), bool(self.learnt[b, i]), int(self.path[b, i])))
        self.done = end
        self.on = self.on & ~end & ~self.new_hit                                       # a crash ends both journeys

    def crash(self):
        """A crash is any contact between two vehicles. It is counted once and ends both journeys."""
        self.new_hit = np.zeros((self.B, self.N), bool)
        for b, i, j in zip(*self.touching(self.look("pose"), self.on, self.kind), strict=True):
            if not (self.hit[b, i] and self.hit[b, j]):
                self.log["hits"] += 1
                self.where[self.site[b]] += 1
                self.new_hit[b, i] = self.new_hit[b, j] = True
            self.hit[b, i] = self.hit[b, j] = True

    def time_to_collision(self, horizon=3.0, every=0.25):
        """Pairs that would touch within `horizon` seconds if both kept their speed along their own paths: {(batch, i, j): seconds}.
        Only vehicles past the give-way line count, because one still approaching it may yet stop."""
        on = self.on & (self.s >= self.per("line"))
        cols = np.flatnonzero(on.any(0))                                              # only the slots in play, which is far quicker
        first = {}
        if len(cols) < 2:
            return first
        path, site = self.path[:, cols], self.site[:, None]
        for t in np.arange(every, horizon + 1e-6, every):
            at = np.clip(((self.s + self.v * t)[:, cols] / DS).astype(int), 0, self.size - 1)
            b, i, j = self.touching(self.T["pose"][site, path, at], on[:, cols], self.kind[:, cols])
            for pair in zip(b.tolist(), cols[i].tolist(), cols[j].tolist(), strict=True):
                first.setdefault(pair, float(t))
        return first

    def touching(self, p, on, k):
        """Which vehicles overlap at poses `p`, testing tractor and trailer boxes separately. Returns batch, i, j."""
        c = np.stack([p[..., :2], p[..., 3:5]], 2)                                    # B N 2 xy
        h = np.stack([p[..., 2], p[..., 5]], 2)
        ln = np.stack([np.where(k == 1, TRUCK.tractor_length, CAR.length), np.where(k == 1, TRUCK.trailer_length, CAR.length)], 2)
        w = np.where(k == 1, TRUCK.width, CAR.width)[:, :, None].repeat(2, 2)
        B, N = on.shape
        c, h, ln, w = c.reshape(B, 2 * N, 2), h.reshape(B, -1), ln.reshape(B, -1), w.reshape(B, -1)
        on = np.repeat(on, 2, 1)
        d = c[:, :, None] - c[:, None]
        close = (np.hypot(d[..., 0], d[..., 1]) < (ln[:, :, None] + ln[:, None]) / 2 + 1) & on[:, :, None] & on[:, None]
        owner = np.repeat(np.arange(N), 2)
        close &= (owner[:, None] < owner[None])[None]
        b, i, j = np.nonzero(close)
        if not len(b):
            return b, i, j
        q1, q2 = box(c[b, i], h[b, i], ln[b, i], w[b, i]), box(c[b, j], h[b, j], ln[b, j], w[b, j])
        hit = overlap(q1, q2)
        return b[hit], owner[i[hit]], owner[j[hit]]


def overlap(p, q):
    """Separating axis test for pairs of rectangles, (n, 4, 2) each."""
    out = np.ones(len(p), bool)
    for a in (p, q):
        for e in (0, 1):
            ax = a[:, e + 1] - a[:, e]
            pp, qq = (p * ax[:, None]).sum(2), (q * ax[:, None]).sum(2)
            out &= (pp.max(1) > qq.min(1)) & (qq.max(1) > pp.min(1))
    return out


__all__ = ["World", "Drivers", "DT", "OBS", "APPROACH", "overlap"]
