"""Train the shared driving policy with PPO. Every vehicle in every roundabout is a learner (self-play).

Usage: OMP_NUM_THREADS=3 python research/train.py <minutes> <output .npz> <log json> [--no-human] [--no-social]

Reward for each vehicle, each 0.2 s step:
  own     progress against the comfortable speed, less discomfort (acceleration squared), less 15 for a crash
  others  the same quantity, averaged over the vehicles it is holding up
  total   cos(courtesy) * own + sin(courtesy) * others          (social value orientation, Schwarting et al. 2019)
  human   on entering, log-probability that a real driver of that class would have taken the same gap (openDD)
The three named sites used for testing are never trained on.
"""

import json
import sys
import time
from math import erf

import numpy as np
import torch
from torch import nn

from roundrig.site import Site
from roundrig.world import OBS, World

MINUTES, OUT, LOG = float(sys.argv[1]), sys.argv[2], sys.argv[3]
HUMAN, SOCIAL = "--no-human" not in sys.argv, "--no-social" not in sys.argv
B, T, GAMMA, LAM = 48, 96, 0.985, 0.95
MU, SD = np.log(np.array([4.34, 5.57])), np.array([0.218, 0.188])
torch.manual_seed(0)
rng = np.random.default_rng(0)
cdf = np.vectorize(lambda z: 0.5 * (1 + erf(z / 2 ** 0.5)))


def random_site(k):
    n = 4 if rng.random() < 0.7 else 3
    icd = float(rng.uniform(34.5, 46))
    arms = tuple(float((i * 360 / n + rng.uniform(-9, 9)) % 360) for i in range(n))
    return Site(f"train{k}", round(icd, 1), round(icd - 18, 1), arms)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.body = nn.Sequential(nn.Linear(OBS, 64), nn.Tanh(), nn.Linear(64, 64), nn.Tanh())
        self.mean = nn.Linear(64, 1)
        self.value = nn.Sequential(nn.Linear(OBS, 96), nn.Tanh(), nn.Linear(96, 96), nn.Tanh(), nn.Linear(96, 1))
        nn.init.zeros_(self.mean.weight)
        nn.init.constant_(self.mean.bias, 0.5)

    def dist(self, x):
        return torch.distributions.Bernoulli(logits=self.mean(self.body(x))[..., 0])


def fresh(seed):
    w = World([random_site(k) for k in range(12)], B, seed=seed, flow=rng.uniform(180, 560, B), trucks=rng.uniform(0.05, 0.4, B),
              learnt=1.0 if seed % 3 else 0.5, courtesy=None if SOCIAL else 0.0)
    return w


def rewards(w, before):
    """Own and shared reward. `before` holds who followed whom when the decision was made."""
    v0 = np.maximum(w.look("vmax"), 1.0)
    comfort = np.minimum(w.a ** 2, 25)
    own = 0.03 * (np.minimum(w.v / v0, 1.05) - 1) - 0.003 * comfort - 0.05 * (w.a < -3.5)
    own = np.where(w.on | w.done | w.new_hit, own, 0)
    follows = before["on"] & (before["gap"] < 25)
    share, many = np.zeros_like(own), np.zeros_like(own)
    b, i = np.nonzero(follows)
    np.add.at(share, (b, before["lead"][b, i]), own[b, i])
    np.add.at(many, (b, before["lead"][b, i]), 1)
    # vehicles going round that must react to me while I enter
    others = share / np.maximum(many, 1)
    r = np.cos(w.court) * own + np.sin(w.court) * others
    if HUMAN:
        gap = before["since"] + before["next"]
        p = cdf((np.log(np.maximum(gap, 0.2)) - np.take(MU, w.kind)) / (2 * np.take(SD, w.kind)))
        r += np.where(w.crossed, 0.25 * np.maximum(np.log(np.maximum(p, 1e-4)), -4), 0)
    return r - 15.0 * w.new_hit


def main():
    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=4e-4)
    t0, it, seed, log = time.time(), 0, 1, []
    w = fresh(seed)
    for _ in range(100):
        w.spawn()
        w.look_around()
        w.step()
    while time.time() - t0 < MINUTES * 60:
        buf = {k: [] for k in ("o", "a", "lp", "v", "r", "d", "m")}
        h0, e0 = w.log["hits"], sum(p[3] for p in w.log["passes"])
        for _ in range(T):
            w.spawn()
            n = w.look_around()
            o = torch.from_numpy(w.observe())
            with torch.no_grad():
                d = net.dist(o)
                raw = d.sample()
                lp, val = d.log_prob(raw), net.value(o)[..., 0]
            mask = w.on & w.learnt
            before = dict(on=w.on.copy(), gap=n["gap"], lead=n["lead"], next=n["secs"].min(2),
                          since=np.clip(w.t - np.take_along_axis(w.last_pass, w.arm, 1), 0, 20))
            w.step(raw.numpy() > 0.5)
            r = rewards(w, before)
            for k, x in zip(buf, (o, raw, lp, val, torch.from_numpy(r.astype(np.float32)), torch.from_numpy((w.done | w.new_hit).astype(np.float32)),
                                  torch.from_numpy(mask)), strict=True):
                buf[k].append(x)
        w.spawn()
        w.look_around()
        with torch.no_grad():
            last = net.value(torch.from_numpy(w.observe()))[..., 0]
        x = {k: torch.stack(v) for k, v in buf.items()}
        adv, g = torch.zeros_like(x["r"]), torch.zeros_like(last)
        for t in reversed(range(T)):
            nv = last if t == T - 1 else x["v"][t + 1]
            live = 1 - x["d"][t]
            delta = x["r"][t] + GAMMA * nv * live - x["v"][t]
            g = delta + GAMMA * LAM * live * g
            adv[t] = g
        ret = adv + x["v"]
        m = x["m"].reshape(-1)
        o, a, lp0, A_, R = (y.reshape(-1, *y.shape[3:])[m] for y in (x["o"], x["a"], x["lp"], adv, ret))
        A_ = (A_ - A_.mean()) / (A_.std() + 1e-6)
        frac = (time.time() - t0) / (MINUTES * 60)
        for gr in opt.param_groups:
            gr["lr"] = 4e-4 * max(0.1, 1 - frac)
        for _ in range(4):
            for idx in torch.randperm(len(o)).split(4096):
                d = net.dist(o[idx])
                ratio = (d.log_prob(a[idx]) - lp0[idx]).exp()
                pg = -torch.min(ratio * A_[idx], ratio.clamp(0.8, 1.2) * A_[idx]).mean()
                vf = (net.value(o[idx])[..., 0] - R[idx]).square().mean()
                loss = pg + 0.5 * vf - 0.003 * d.entropy().mean()
                opt.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(net.parameters(), 0.5)
                opt.step()
        e1 = sum(p[3] for p in w.log["passes"])
        mv = x["m"]
        log.append(dict(it=it, minutes=round((time.time() - t0) / 60, 2), reward=float(x["r"][mv].mean()), crashes=w.log["hits"] - h0, entries=e1 - e0,
                        speed=float((x["o"][..., 0][mv] * 10).mean().detach()), go=float(x["a"][mv].mean()), samples=int(m.sum())))
        it += 1
        if it % 10 == 0:
            z = log[-10:]
            print("%4d %5.1f min reward %.4f crashes/1000 %.1f entries %d speed %.2f go %.2f" % (
                it, log[-1]["minutes"], np.mean([q["reward"] for q in z]), 1000 * sum(q["crashes"] for q in z) / max(1, sum(q["entries"] for q in z)),
                sum(q["entries"] for q in z), np.mean([q["speed"] for q in z]), log[-1]["go"]), flush=True)
            s = net.state_dict()
            np.savez(OUT, w0=s["body.0.weight"].numpy(), b0=s["body.0.bias"].numpy(), w1=s["body.2.weight"].numpy(), b1=s["body.2.bias"].numpy(),
                     w2=s["mean.weight"].numpy(), b2=s["mean.bias"].numpy())
            json.dump(log, open(LOG, "w"))
        if it % 25 == 0:
            seed += 1
            w = fresh(seed)
            for _ in range(80):
                w.spawn()
                w.look_around()
                w.step(net.dist(torch.from_numpy(w.observe())).probs.detach().numpy() > 0.5)


main()
