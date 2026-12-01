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


# Closing prices, sharpest first: Pinnacle, then the market average, then Bet365.
CLOSING = (("PSCH", "PSCD", "PSCA"), ("AvgCH", "AvgCD", "AvgCA"), ("B365CH", "B365CD", "B365CA"))


def market_close() -> dict[str, tuple[float, float, float]]:
    """match id -> closing implied probabilities (margin removed proportionally), from data/odds
    when synced. Uses the sharpest closing price the file has for that match."""
    out = {}
    for p in ODDS.glob("*_*.csv"):
        try:
            df = pd.read_csv(p)
        except Exception:  # noqa: BLE001
            continue
        if "id" not in df:
            continue
        for cols in reversed(CLOSING):                 # sharper sources overwrite weaker ones
            if not set(cols) <= set(df.columns):
                continue
            ok = df.dropna(subset=list(cols))
            for mid, h, d, a in zip(ok.id, ok[cols[0]], ok[cols[1]], ok[cols[2]]):
                if min(h, d, a) <= 1:
                    continue
                q = np.array([1 / h, 1 / d, 1 / a])
                out[mid] = tuple(q / q.sum())
    return out


def calibration(res: pd.DataFrame, col: str = "p") -> list[dict]:
    """Forecast probabilities of every outcome (home, draw, away) in 10% bands against how often
    that outcome happened. A well-calibrated model has observed close to predicted in every band."""
    rows = []
    for k, o in enumerate("HDA"):
        rows += [dict(p=float(p[k]), hit=float(out == o)) for p, out in zip(res[col], res.o)]
    c = pd.DataFrame(rows)
    c["band"] = (c.p * 10).clip(upper=9.999).astype(int)
    g = c.groupby("band").agg(n=("p", "size"), predicted=("p", "mean"), observed=("hit", "mean")).reset_index()
    g["band"] = [f"{10 * b}-{10 * b + 10}%" for b in g.band]
    return g.round(4).to_dict("records")


def run(seasons=("2025-26", "2026-27"), xi: float = model.XI, shrink: float = model.SHRINK, quiet: bool = False,
        shot_w: float | None = None) -> dict:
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
                f = model.fit(league, df, wk, prom, xi=xi, shrink=shrink, shot_w=shot_w)
                for g in games.itertuples():
                    s = model.summarise(f.scores(g.home, g.away))
                    p = (s["p_home"], s["p_draw"], s["p_away"])
                    o = scoring.outcome(int(g.hg), int(g.ag))
                    r = dict(id=g.id, league=league, season=season, week=wk, o=o, p=p,
                             rps=scoring.rps(p, o), ll=scoring.logloss(p, o), hit=float(p["HDA".index(o)] == max(p)),
                             rps_third=scoring.rps((1 / 3,) * 3, o), rps_base=scoring.rps(tuple(base), o),
                             over_hit=float((s["p_over25"] >= .5) == (g.hg + g.ag >= 3)),
                             score_hit=float(s["top_score"] == f"{g.hg}-{g.ag}"))
                    if g.id in mk:
                        q = mk[g.id]
                        r.update(pm=q, rps_market=scoring.rps(q, o), ll_market=scoring.logloss(q, o),
                                 hit_market=float(q["HDA".index(o)] == max(q)))
                    rows.append(r)
    res = pd.DataFrame(rows)
    cols = [c for c in ["rps", "ll", "hit", "rps_third", "rps_base", "over_hit", "score_hit", "rps_market", "ll_market", "hit_market"] if c in res]
    by = res.groupby(["season", "league"])[cols].mean().round(4)
    tot = res.groupby("season")[cols].mean().round(4)
    out = dict(xi=xi, shrink=shrink, n=len(res), by_season=tot.reset_index().to_dict("records"),
               by_league=by.reset_index().to_dict("records"), calibration=calibration(res))
    if "pm" in res:                                    # like for like: only matches the market priced
        m = res.dropna(subset=["rps_market"])
        out["vs_market"] = dict(n=int(len(m)), rps_model=round(m.rps.mean(), 4), rps_market=round(m.rps_market.mean(), 4),
                                ll_model=round(m.ll.mean(), 4), ll_market=round(m.ll_market.mean(), 4),
                                gap=round(m.rps.mean() - m.rps_market.mean(), 4),
                                by_season=m.groupby("season")[["rps", "rps_market"]].mean().round(4).reset_index().to_dict("records"),
                                calibration_market=calibration(m, "pm"))
    if not quiet:
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / "backtest.json").write_text(json.dumps(out, indent=1))
        res.drop(columns=[c for c in ("p", "pm") if c in res]).to_csv(REPORTS / "backtest_rows.csv", index=False)
    return out
