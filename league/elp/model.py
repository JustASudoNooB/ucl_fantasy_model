"""Dixon-Coles team model, fitted per league.

log(home goals rate) = home + attack[home] - defence[away]
log(away goals rate) =        attack[away] - defence[home]
with the Dixon-Coles correction (rho) for 0-0, 1-0, 0-1 and 1-1, and older matches down-weighted by
exp(-xi * days). Each team's attack and defence are pulled toward a prior: zero for clubs that played
the previous top-flight season, and a weaker prior for newly promoted clubs, which would otherwise be
rated as average on a handful of matches.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

XI = 0.0019               # per day: a match a year old counts half (tuned in the backtest, see DECISIONS.md)
SHRINK = 2.0              # strength of the pull toward the prior (in weighted matches)
PROMOTED_PRIOR = (-0.25, -0.20)   # (attack, defence) prior for a club new to the division
MAX_GOALS = 10
SHOT_W = 0.4              # weight of the shots-on-target goal proxy in the fit (0 = goals only; tuned in the backtest)
TOTAL_K = 0.6             # 1 = expected total goals as fitted; <1 pulls each match's total toward the league average (tuned)
STRETCH = 1.15            # multiplies the fitted strength gaps; >1 trusts them more (tuned in the backtest)


@dataclass
class Fit:
    league: str
    teams: list[str]
    attack: np.ndarray
    defence: np.ndarray
    home: float
    rho: float
    asof: str
    n: int
    index: dict[str, int] = field(default_factory=dict)

    avg_total: float = 2.7

    def rates(self, home: str, away: str) -> tuple[float, float]:
        a = self._ad(home)
        b = self._ad(away)
        lh, la = float(np.exp(self.home + a[0] - b[1])), float(np.exp(b[0] - a[1]))
        if TOTAL_K != 1.0:                    # keep who is favoured, damp how many goals in total
            t = lh + la
            t2 = self.avg_total ** (1 - TOTAL_K) * t ** TOTAL_K
            lh, la = lh * t2 / t, la * t2 / t
        return lh, la

    def _ad(self, team: str) -> tuple[float, float]:
        i = self.index.get(team)
        if i is None:                                    # never seen: rate as a promoted club
            return STRETCH * PROMOTED_PRIOR[0], STRETCH * PROMOTED_PRIOR[1]
        return STRETCH * float(self.attack[i]), STRETCH * float(self.defence[i])

    def scores(self, home: str, away: str) -> np.ndarray:
        lh, la = self.rates(home, away)
        g = np.arange(MAX_GOALS + 1)
        m = np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))
        # Dixon-Coles low-score correction; clipped at 0 so a lopsided match (very high scoring rate)
        # cannot produce a negative probability
        m[0, 0] *= max(0.0, 1 - lh * la * self.rho)
        m[0, 1] *= max(0.0, 1 + lh * self.rho)
        m[1, 0] *= max(0.0, 1 + la * self.rho)
        m[1, 1] *= max(0.0, 1 - self.rho)
        return m / m.sum()


def _tau(hg, ag, lh, la, rho):
    t = np.ones_like(lh)
    t = np.where((hg == 0) & (ag == 0), 1 - lh * la * rho, t)
    t = np.where((hg == 0) & (ag == 1), 1 + lh * rho, t)
    t = np.where((hg == 1) & (ag == 0), 1 + la * rho, t)
    t = np.where((hg == 1) & (ag == 1), 1 - rho, t)
    return np.clip(t, 1e-6, None)


def fit(league: str, matches: pd.DataFrame, asof: str, promoted: set[str] | None = None,
        xi: float = XI, shrink: float = SHRINK, shot_w: float | None = None) -> Fit:
    """Fit on played matches of this league dated before `asof` (YYYY-MM-DD)."""
    d = matches[(matches.league == league) & matches.hg.notna() & (matches.date < asof)]
    d = d[d.date >= str(pd.Timestamp(asof) - pd.Timedelta(days=3 * 365))[:10]]
    teams = sorted(set(d.home) | set(d.away))
    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    hi = d.home.map(idx).to_numpy()
    ai = d.away.map(idx).to_numpy()
    hg = d.hg.to_numpy(dtype=float)
    ag = d.ag.to_numpy(dtype=float)
    # Strength is learned from a blend of goals and a shots-on-target goal proxy (shots on target carry
    # most of a side's chance quality; goals carry finishing luck). The low-score correction (rho)
    # stays on the real goals.
    w = SHOT_W if shot_w is None else shot_w
    yh, ya = hg, ag
    if w > 0 and "hst" in d:
        ok = d.hst.notna().to_numpy() & d.ast.notna().to_numpy()
        if ok.any():
            k = (hg[ok].sum() + ag[ok].sum()) / max(1.0, d.hst[ok].sum() + d.ast[ok].sum())
            yh = np.where(ok, (1 - w) * hg + w * k * d.hst.fillna(0).to_numpy(), hg)
            ya = np.where(ok, (1 - w) * ag + w * k * d.ast.fillna(0).to_numpy(), ag)
    age = (pd.Timestamp(asof) - pd.to_datetime(d.date)).dt.days.to_numpy()
    wt = np.exp(-xi * age)
    promoted = promoted or set()
    pa = np.array([PROMOTED_PRIOR[0] if t in promoted else 0.0 for t in teams])
    pd_ = np.array([PROMOTED_PRIOR[1] if t in promoted else 0.0 for t in teams])

    def nll(x):
        att, de, home, rho = x[:n], x[n:2 * n], x[2 * n], x[2 * n + 1]
        lh = np.exp(home + att[hi] - de[ai])
        la = np.exp(att[ai] - de[hi])
        ll = (yh * np.log(lh) - lh) + (ya * np.log(la) - la) + np.log(_tau(hg, ag, lh, la, rho))
        pen = shrink * (np.sum((att - pa) ** 2) + np.sum((de - pd_) ** 2)) + 50 * att.mean() ** 2
        return -np.sum(wt * ll) + pen

    def grad(x):  # analytic for the Poisson part; rho by finite difference
        att, de, home, rho = x[:n], x[n:2 * n], x[2 * n], x[2 * n + 1]
        lh = np.exp(home + att[hi] - de[ai])
        la = np.exp(att[ai] - de[hi])
        rh = wt * (yh - lh)
        ra = wt * (ya - la)
        g = np.zeros_like(x)
        np.add.at(g, hi, -rh)
        np.add.at(g, ai, -ra)
        np.add.at(g, n + ai, rh)
        np.add.at(g, n + hi, ra)
        g[2 * n] = -rh.sum()
        g[:n] += 2 * shrink * (att - pa) + 100 * att.mean() / n
        g[n:2 * n] += 2 * shrink * (de - pd_)
        e = 1e-5
        x2 = x.copy(); x2[2 * n + 1] += e
        g[2 * n + 1] = (nll(x2) - nll(x)) / e
        return g

    x0 = np.concatenate([pa, pd_, [0.25, -0.05]])
    bounds = [(-3, 3)] * (2 * n) + [(-1, 1), (-0.3, 0.3)]
    r = minimize(nll, x0, jac=grad, method="L-BFGS-B", bounds=bounds, options=dict(maxiter=500))
    x = r.x
    avg = float(np.average(hg + ag, weights=wt)) if len(d) else 2.7
    return Fit(league, teams, x[:n], x[n:2 * n], float(x[2 * n]), float(x[2 * n + 1]), asof, len(d), idx, avg)


def promoted_clubs(matches: pd.DataFrame, league: str, season: str) -> set[str]:
    """Clubs in this season's division that were not in it the season before."""
    y = int(season[:4])
    prev = f"{y - 1}-{str(y)[2:]}"
    now = matches[(matches.league == league) & (matches.season == season)]
    before = matches[(matches.league == league) & (matches.season == prev)]
    if before.empty:
        return set()
    return (set(now.home) | set(now.away)) - (set(before.home) | set(before.away))


def summarise(m: np.ndarray) -> dict:
    """Market-style numbers from a scoreline matrix."""
    g = np.arange(m.shape[0])
    tot = g[:, None] + g[None, :]
    i, j = np.unravel_index(np.argmax(m), m.shape)
    return dict(p_home=float(np.tril(m, -1).sum()), p_draw=float(np.trace(m)), p_away=float(np.triu(m, 1).sum()),
                xg_home=float((m.sum(1) * g).sum()), xg_away=float((m.sum(0) * g).sum()),
                p_over25=float(m[tot >= 3].sum()), p_btts=float(m[1:, 1:].sum()), top_score=f"{i}-{j}",
                p_top_score=float(m[i, j]))


def pick_score(grid) -> list:
    """The score to predict: most expected points under the usual predictor-game scoring (3 for the exact
    score, 1 for the right result), so it agrees with the likeliest result. The single likeliest cell is
    often 1-1 even when one side is a clear favourite. Returns [score, chance of that exact score]."""
    tot = sum(map(sum, grid)) or 1.0
    out = {"H": 0.0, "D": 0.0, "A": 0.0}
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            out["H" if i > j else "D" if i == j else "A"] += v / tot
    best, at = -1.0, (0, 0)
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            e = out["H" if i > j else "D" if i == j else "A"] + 2 * v / tot
            if e > best:
                best, at = e, (i, j)
    return [f"{at[0]}-{at[1]}", round(grid[at[0]][at[1]] / tot, 4)]
