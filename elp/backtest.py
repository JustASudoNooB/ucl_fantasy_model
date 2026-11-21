"""Walk-forward test: each week the model is refitted on matches before that Monday and predicts the
week's matches, so no forecast sees its own result. Compared with two simple baselines (thirds, and
each league's home/draw/away rates from earlier seasons) and, where the odds files are present, the
bookmakers' average closing prices."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import model, scoring
from .config import LEAGUES, ODDS, REPORTS
from .data import load


def _weeks(df: pd.DataFrame, season: str) -> list[str]:
    d = pd.to_datetime(df[(df.season == season) & df.hg.notna()].date)
    if d.empty:
        return []
    mondays = (d - pd.to_timedelta(d.dt.weekday, unit="D")).dt.strftime("%Y-%m-%d")
    return sorted(set(mondays))


def market_close() -> dict[str, tuple[float, float, float]]:
    """match id -> closing implied probabilities (overround removed), from data/odds when synced."""
    out = {}
    for p in ODDS.glob("*.csv"):
        try:
            df = pd.read_csv(p)
        except Exception:  # noqa: BLE001
            continue
        if "id" not in df or not {"AvgCH", "AvgCD", "AvgCA"} <= set(df.columns):
            continue
        for r in df.dropna(subset=["AvgCH", "AvgCD", "AvgCA"]).itertuples():
            q = np.array([1 / r.AvgCH, 1 / r.AvgCD, 1 / r.AvgCA])
            out[r.id] = tuple(q / q.sum())
    return out


def run(seasons=("2025-26", "2026-27"), xi: float = model.XI, shrink: float = model.SHRINK, quiet: bool = False) -> dict:
    df = load()
    mk = market_close()
    rows = []
    for league in LEAGUES:
        for season in seasons:
            prom = model.promoted_clubs(df, league, season)
            past = df[(df.league == league) & df.hg.notna() & (df.season < season)]
            base = [np.mean(past.hg > past.ag), np.mean(past.hg == past.ag), np.mean(past.hg < past.ag)]
            for wk in _weeks(df[df.league == league], season):
                end = str((pd.Timestamp(wk) + pd.Timedelta(days=7)).date())
                games = df[(df.league == league) & (df.season == season) & df.hg.notna() & (df.date >= wk) & (df.date < end)]
                if games.empty:
                    continue
                f = model.fit(league, df, wk, prom, xi=xi, shrink=shrink)
                for g in games.itertuples():
                    s = model.summarise(f.scores(g.home, g.away))
                    p = (s["p_home"], s["p_draw"], s["p_away"])
                    o = scoring.outcome(int(g.hg), int(g.ag))
                    r = dict(id=g.id, league=league, season=season, week=wk, o=o,
                             rps=scoring.rps(p, o), ll=scoring.logloss(p, o), hit=float(p["HDA".index(o)] == max(p)),
                             rps_third=scoring.rps((1 / 3,) * 3, o), rps_base=scoring.rps(tuple(base), o),
                             over_hit=float((s["p_over25"] >= .5) == (g.hg + g.ag >= 3)),
                             score_hit=float(s["top_score"] == f"{g.hg}-{g.ag}"))
                    if g.id in mk:
                        r["rps_market"] = scoring.rps(mk[g.id], o)
                        r["hit_market"] = float(mk[g.id]["HDA".index(o)] == max(mk[g.id]))
                    rows.append(r)
    res = pd.DataFrame(rows)
    cols = [c for c in ["rps", "ll", "hit", "rps_third", "rps_base", "over_hit", "score_hit", "rps_market", "hit_market"] if c in res]
    by = res.groupby(["season", "league"])[cols].mean().round(4)
    tot = res.groupby("season")[cols].mean().round(4)
    out = dict(xi=xi, shrink=shrink, n=len(res), by_season=tot.reset_index().to_dict("records"),
               by_league=by.reset_index().to_dict("records"))
    if not quiet:
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / "backtest.json").write_text(json.dumps(out, indent=1))
        res.to_csv(REPORTS / "backtest_rows.csv", index=False)
    return out
