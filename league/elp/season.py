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
from dataclasses import replace

import numpy as np
import pandas as pd

from . import __version__, ledger, model, scorers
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
PRIOR_SHARE, PRIOR_GOALS = 0.10, 12.0       # scorer-share shrinkage (see _scorers)
SIGMA = 0.0                                  # club-strength spread per simulated season (tuned in evaluate.season_backtest)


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


def simulate(league: str, df: pd.DataFrame, asof: str, n: int = N, seed: int = 7, season_id: str = SEASON,
             sigma: float | None = None, groups: int = 100, equal: bool = False, with_scorers: bool = True,
             fitted: model.Fit | None = None) -> dict:
    """Simulate the rest of `season_id` from `asof`: matches dated before `asof` with a result count
    as played; everything else is drawn from the model fitted on matches before `asof`.
    sigma: spread of each club's strength around its estimate for the rest of the season (log
    scale; drawn once per simulated season, in `groups` blocks), so the forecast allows for clubs
    getting better or worse. equal: every club rated the same (the no-skill baseline).
    fitted: a model already fitted on matches before `asof` (saves refitting in backtests)."""
    sigma = SIGMA if sigma is None else sigma
    season = df[(df.league == league) & (df.season == season_id)]
    teams = sorted(set(season.home) | set(season.away))
    is_played = season.hg.notna() & (season.date < asof)
    played = season[is_played]
    left = season[~is_played]
    now = table(played, teams)
    fit = fitted or model.fit(league, df, asof, model.promoted_clubs(df, league, season_id))
    if equal:
        fit = replace(fit, attack=np.zeros_like(fit.attack), defence=np.zeros_like(fit.defence))
    rng = np.random.default_rng(seed)
    idx = {t: i for i, t in enumerate(teams)}
    k = len(teams)
    pts = np.tile(now.pts.to_numpy(float), (n, 1))
    gf = np.tile(now.gf.to_numpy(float), (n, 1))
    ga = np.tile(now.ga.to_numpy(float), (n, 1))
    size = model.MAX_GOALS + 1
    groups = groups if sigma > 0 else 1
    edges = np.linspace(0, n, groups + 1).astype(int)
    for b in range(groups):
        lo, hi = edges[b], edges[b + 1]
        if hi <= lo:
            continue
        f = fit
        if sigma > 0:                          # one strength draw per block of simulated seasons
            f = replace(fit, attack=fit.attack + rng.normal(0, sigma, fit.attack.shape),
                        defence=fit.defence + rng.normal(0, sigma, fit.defence.shape))
        for g in left.itertuples():
            m = f.scores(g.home, g.away).ravel()
            draw = rng.choice(m.size, size=hi - lo, p=m / m.sum())
            hg, ag = draw // size, draw % size
            i, j = idx[g.home], idx[g.away]
            gf[lo:hi, i] += hg; ga[lo:hi, i] += ag; gf[lo:hi, j] += ag; ga[lo:hi, j] += hg
            pts[lo:hi, i] += np.where(hg > ag, 3, np.where(hg == ag, 1, 0))
            pts[lo:hi, j] += np.where(ag > hg, 3, np.where(hg == ag, 1, 0))
    gd = gf - ga
    players = _scorers(league, teams, now, gf - now.gf.to_numpy(float)[None, :], rng) if with_scorers else None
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
    out = dict(league=league, name=LEAGUES[league][0], played=int(len(played)), left=int(len(left)),
               ucl_places=rules["ucl"], relegation_places=rules["down"], playoff_places=rules["playoff"], teams=rows)
    if players is not None:
        names, goals_now, final = players
        top = final.max(axis=1, keepdims=True)
        win = (final == top) / np.maximum(1, (final == top).sum(axis=1, keepdims=True))   # ties share the prize
        order = np.argsort(-final.mean(axis=0))[:20]
        out["scorers"] = [dict(player=names[c][0], team=names[c][1], goals=int(goals_now[c]),
                               exp_goals=round(float(final[:, c].mean()), 1), top_scorer=round(float(win[:, c].mean()), 4))
                          for c in order]
        out["_final_goals"] = (names, final)          # for the Golden Shoe across leagues; dropped before saving
    return out


def _scorers(league: str, teams: list[str], now: pd.DataFrame, future_gf: np.ndarray, rng):
    """Credit every simulated future goal of a club to one of its scorers (or to 'others'), in
    proportion to each player's share of the club's goals so far, scaled by how often he has
    played (matches played / club matches), so a regular starter keeps his share and a player
    back from injury is not over-credited. Returns names, goals so far and final goals per sim."""
    sc = scorers.load(league)
    if sc.empty:
        return None
    sc = sc.dropna(subset=["team"])
    sc = sc[sc.team.isin(teams)]
    names, now_goals, cols = [], [], []
    n = future_gf.shape[0]
    final = []
    for t_i, t in enumerate(teams):
        g = sc[sc.team == t]
        if g.empty:
            continue
        club_goals = max(1.0, float(now.loc[t, "gf"]))
        club_games = max(1.0, float(now.loc[t, "p"]))
        # Hot streaks regress: each share is pulled toward a typical scorer's share (PRIOR_SHARE) with
        # the weight of PRIOR_GOALS club goals. Not yet validated (no past scorer data on the free
        # plan); graded once the season's scorer forecasts can be checked.
        raw = (g.goals.to_numpy(float) + PRIOR_SHARE * PRIOR_GOALS) / (club_goals + PRIOR_GOALS)
        share = raw * np.clip(g.played.to_numpy(float) / club_games, 0.3, 1.0)
        share = share / max(1.0, share.sum() / 0.95)                       # leave room for other scorers
        p = np.append(share, max(0.0, 1 - share.sum()))
        goals = future_gf[:, t_i].astype(int)
        alloc = rng.multinomial(goals, p / p.sum())                        # (n, players + others)
        for k, r in enumerate(g.itertuples()):
            names.append((r.player, t))
            now_goals.append(int(r.goals))
            final.append(int(r.goals) + alloc[:, k])
    if not final:
        return None
    return names, np.array(now_goals), np.stack(final, axis=1).reshape(n, -1)


def run(n: int = N, freeze: bool | None = None) -> str:
    df = load()
    asof = str(ledger.now().date())
    leagues = [simulate(lg, df, asof, n) for lg in LEAGUES]
    # Golden Shoe (top-5 leagues only; every goal there counts double, so the ranking is by goals)
    pool = [(lg["_final_goals"], lg["name"]) for lg in leagues if "_final_goals" in lg]
    shoe = []
    if pool:
        names = [(p, t, name) for (nm, _), name in pool for (p, t) in nm]
        allg = np.concatenate([f for (_, f), _ in pool], axis=1)
        top = allg.max(axis=1, keepdims=True)
        win = (allg == top) / np.maximum(1, (allg == top).sum(axis=1, keepdims=True))
        for c in np.argsort(-allg.mean(axis=0))[:15]:
            shoe.append(dict(player=names[c][0], team=names[c][1], league=names[c][2],
                             exp_goals=round(float(allg[:, c].mean()), 1), win=round(float(win[:, c].mean()), 4)))
    for lg in leagues:
        lg.pop("_final_goals", None)
    out = dict(asof=asof, made_at=ledger.now().isoformat(timespec="seconds"), version=__version__, sims=n,
               leagues=leagues, golden_shoe=shoe,
               source_note="Scorers: football data provided by the Football-Data.org API. Golden Shoe here counts the top five leagues only.")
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
    lines = [("Golden Shoe: " + ", ".join(f"{x['player']} {x['win']:.0%}" for x in shoe[:3])) if shoe else "Golden Shoe: no scorer data"]
    for lg in out["leagues"]:
        top = lg["teams"][:3]
        lines.append(f"{lg['name']}: " + ", ".join(f"{t['team']} {t['title']:.0%}" for t in top))
    return "\n".join(lines)
