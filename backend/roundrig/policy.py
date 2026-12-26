"""The learnt driver: a small network shared by every vehicle. It answers one question, go or give way. NumPy only, so the server does not need PyTorch."""

from functools import lru_cache
from pathlib import Path

import numpy as np

DATA = Path(__file__).parent / "data"

class Policy:
    def __init__(self, weights: dict):
        self.w = weights

    def __call__(self, obs: np.ndarray) -> np.ndarray:
        """True where the vehicle should go."""
        x = obs
        for i in (0, 1):
            x = np.tanh(x @ self.w[f"w{i}"].T + self.w[f"b{i}"])
        return (x @ self.w["w2"].T + self.w["b2"])[..., 0] > 0


@lru_cache(maxsize=1)
def load() -> Policy:
    with np.load(DATA / "policy.npz") as z:
        return Policy({k: z[k] for k in z.files})
