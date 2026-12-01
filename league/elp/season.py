"""Final-table forecasts: the rest of each league season simulated with the match model.

Every unplayed fixture of the current season is drawn from its forecast scoreline distribution,
N times over; each run adds the simulated results to the real table so far. Out of the N tables
come each club's chance of every finishing position, the title, the Champions League places and
relegation, and its expected points.

Tie-breaks are points, then goal difference, then goals scored. La Liga and Serie A use
head-to-head first, so their close calls are approximate.

`run()` writes reports/season.json (latest) and, on Mondays or when asked, freezes a copy in
ledger/season/{date}.json, so the season forecasts can be graded once the seasons end.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import __version__, ledger, model
from .config import LEAGUES, ROOT, SEASON
from .data import load

N = 10_000
# Champions League league-phase places by domestic position and relegation places (direct, then
# play-off), 2026-27 formats. Extra places (European performance spots, cup winners) are not modelled.
PLACES = {
    "en.1": dict(ucl=4, down=3, playoff=0),
    "es.1": dict(ucl=4, down=3, playoff=0),
    "de.1": dict(ucl=4, down=2, playoff=1),
    "it.1": dict(ucl=4, down=3, playoff=0),
    "fr.1": dict(ucl=3, down=2, playoff=1),
}
SEASONS_DIR = ROOT / "ledger" / "season"


def table(played: pd.DataFrame, teams: list[str]) -> pd.DataFrame:
    t = pd.DataFrame(0, index=teams, columns=["p", "w", "d", "l", "gf", "ga", "pts"])
    for r in played.itertuples():
        h, a, hg, ag = r.home, r.away, int(r.hg), int(r.ag)
        for team, f, g in ((h, hg, ag), (a, ag, hg)):
            t.loc[team, ["p", "gf", "ga"]] += [1, f, g]
            if f > g:
                t.loc[team, ["w", "pts"]] += [1, 3]
            elif f == g:
                t.loc[team, ["d", "pts"]] += [1, 1]
            else:
                t.loc[team, "l"] += 1
    return t


def simulate(league: str, df: pd.DataFrame, asof: str, n: int = N, seed: int = 7) -> dict:
    season = df[(df.league == league) & (df.season == SEASON)]
    teams = sorted(set(season.home) | set(season.away))
    played = season[season.hg.notna()]
    left = season[season.hg.isna()]
    now = table(played, teams)
    fit = model.fit(league, df, asof, model.promoted_clubs(df, league, SEASON))
    rng = np.random.default_rng(seed)
    idx = {t: i for i, t in enumerate(teams)}
    k = len(teams)
    pts = np.tile(now.pts.to_numpy(float), (n, 1))
    gf = np.tile(now.gf.to_numpy(float), (n, 1))
    ga = np.tile(now.ga.to_numpy(float), (n, 1))
    size = model.MAX_GOALS + 1
    for g in left.itertuples():
        m = fit.scores(g.home, g.away).ravel()
        draw = rng.choice(m.size, size=n, p=m / m.sum())
        hg, ag = draw // size, draw % size
        i, j = idx[g.home], idx[g.away]
        gf[:, i] += hg; ga[:, i] += ag; gf[:, j] += ag; ga[:, j] += hg
        pts[:, i] += np.where(hg > ag, 3, np.where(hg == ag, 1, 0))
        pts[:, j] += np.where(ag > hg, 3, np.where(hg == ag, 1, 0))
    gd = gf - ga
    # rank within each simulated season: points, then goal difference, then goals scored
    key = pts * 1e6 + (gd + 500) * 1e3 + gf
    order = np.argsort(-key, axis=1)
    pos = np.empty_like(order)
    pos[np.arange(n)[:, None], order] = np.arange(k)[None, :]
    rules = PLACES[league]
    rows = []
    for t in teams:
        i = idx[t]
        p = pos[:, i]
        rows.append(dict(team=t, played=int(now.loc[t, "p"]), points=int(now.loc[t, "pts"]),
                         gd=int(now.loc[t, "gf"] - now.loc[t, "ga"]),
                         exp_points=round(float(pts[:, i].mean()), 1),
                         title=round(float(np.mean(p == 0)), 4),
                         ucl=round(float(np.mean(p < rules["ucl"])), 4),
                         relegated=round(float(np.mean(p >= k - rules["down"])), 4),
                         playoff=round(float(np.mean((p >= k - rules["down"] - rules["playoff"]) & (p < k - rules["down"]))), 4),
                         positions=np.bincount(p, minlength=k).round(0).astype(int).tolist()))
    rows.sort(key=lambda r: -r["exp_points"])
    return dict(league=league, name=LEAGUES[league][0], played=int(len(played)), left=int(len(left)),
                ucl_places=rules["ucl"], relegation_places=rules["down"], playoff_places=rules["playoff"], teams=rows)


def run(n: int = N, freeze: bool | None = None) -> str:
    df = load()
    asof = str(ledger.now().date())
    out = dict(asof=asof, made_at=ledger.now().isoformat(timespec="seconds"), version=__version__, sims=n,
               leagues=[simulate(lg, df, asof, n) for lg in LEAGUES])
    path = ROOT / "reports" / "season.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    if freeze is None:
        freeze = ledger.now().weekday() == 0
    if freeze:
        SEASONS_DIR.mkdir(parents=True, exist_ok=True)
        f = SEASONS_DIR / f"{asof}.json"
        if not f.exists():                     # frozen copies are never overwritten
            f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    lines = []
    for lg in out["leagues"]:
        top = lg["teams"][:3]
        lines.append(f"{lg['name']}: " + ", ".join(f"{t['team']} {t['title']:.0%}" for t in top))
    return "\n".join(lines)
