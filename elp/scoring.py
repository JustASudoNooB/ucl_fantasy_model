"""Scores for probability forecasts. Lower is better for all three loss measures."""
from __future__ import annotations

import math


def outcome(hg: int, ag: int) -> str:
    return "H" if hg > ag else "A" if hg < ag else "D"


def rps(p: tuple[float, float, float], o: str) -> float:
    """Ranked probability score over the ordered outcomes home, draw, away."""
    e = {"H": (1, 0, 0), "D": (0, 1, 0), "A": (0, 0, 1)}[o]
    c1 = p[0] - e[0]
    c2 = (p[0] + p[1]) - (e[0] + e[1])
    return 0.5 * (c1 * c1 + c2 * c2)


def logloss(p: tuple[float, float, float], o: str) -> float:
    return -math.log(max(1e-9, p["HDA".index(o)]))


def brier(p: tuple[float, float, float], o: str) -> float:
    e = {"H": (1, 0, 0), "D": (0, 1, 0), "A": (0, 0, 1)}[o]
    return sum((a - b) ** 2 for a, b in zip(p, e))


def verdict(p: tuple[float, float, float], o: str) -> str:
    """hit: the favourite won. close: a miss, but the result had at least 30%. miss: 20-30%.
    upset: the result had under 20%, which should happen about one match in five or fewer."""
    q = p["HDA".index(o)]
    if q == max(p):
        return "hit"
    return "close" if q >= 0.30 else "miss" if q >= 0.20 else "upset"
