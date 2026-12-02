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


TOTALS = (("PC>2.5", "PC<2.5"), ("AvgC>2.5", "AvgC<2.5"), ("B365C>2.5", "B365C<2.5"))


def market_totals() -> dict[str, float]:
    """match id -> bookmakers' closing probability of over 2.5 goals (margin removed)."""
    out = {}
    for p in ODDS.glob("*_*.csv"):
        try:
            df = pd.read_csv(p)
        except Exception:  # noqa: BLE001
            continue
        if "id" not in df:
            continue
        for o, u in reversed(TOTALS):
            if not {o, u} <= set(df.columns):
                continue
            ok = df.dropna(subset=[o, u])
            for mid, a, b in zip(ok.id, ok[o], ok[u]):
                if min(a, b) > 1:
                    out[mid] = (1 / a) / (1 / a + 1 / b)
    return out


def binary(p: pd.Series, y: pd.Series) -> dict:
    p = p.clip(1e-6, 1 - 1e-6)
    return dict(brier=round(float(((p - y) ** 2).mean()), 4),
                logloss=round(float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean()), 4),
                hit=round(float(((p >= .5) == (y == 1)).mean()), 4))


def bands(p: pd.Series, y: pd.Series) -> list[dict]:
    b = (p * 10).clip(upper=9.999).astype(int)
    g = pd.DataFrame(dict(b=b, p=p, y=y)).groupby("b").agg(n=("p", "size"), predicted=("p", "mean"), observed=("y", "mean")).reset_index()
    g["band"] = [f"{10 * x}-{10 * x + 10}%" for x in g.b]
    return g.drop(columns="b").round(4).to_dict("records")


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


def _pts(pick: str, hg, ag) -> float:
    """Predictor-game points: 3 for the exact score, 1 for the right result only."""
    h, a = map(int, pick.split("-"))
    if (h, a) == (int(hg), int(ag)):
        return 3.0
    return 1.0 if scoring.outcome(h, a) == scoring.outcome(int(hg), int(ag)) else 0.0


def run(seasons=("2025-26", "2026-27"), xi: float = model.XI, shrink: float = model.SHRINK, quiet: bool = False,
        shot_w: float | None = None) -> dict:
    df = load()
    mk = market_close()
    mt = market_totals()
    rows = []
    for league in LEAGUES:
        for season in seasons:
            prom = model.promoted_clubs(df, league, season)
            past = df[(df.league == league) & df.hg.notna() & (df.season < season)]
            base = [np.mean(past.hg > past.ag), np.mean(past.hg == past.ag), np.mean(past.hg < past.ag)]
            # no-skill scoreline baseline: how often each score happened in earlier seasons of the league
            sc = (past.hg.clip(upper=model.MAX_GOALS).astype(int).astype(str) + "-" + past.ag.clip(upper=model.MAX_GOALS).astype(int).astype(str))
            freq = (sc.value_counts() + 0.5) / (len(sc) + 0.5 * (model.MAX_GOALS + 1) ** 2)
            floor = 0.5 / (len(sc) + 0.5 * (model.MAX_GOALS + 1) ** 2)
            base_over = float(np.mean(past.hg + past.ag >= 3)) if len(past) else 0.5
            base_btts = float(np.mean((past.hg > 0) & (past.ag > 0))) if len(past) else 0.5
            for wk in _weeks(df[df.league == league], season):
                end = str((pd.Timestamp(wk) + pd.Timedelta(days=7)).date())
                games = df[(df.league == league) & (df.season == season) & df.hg.notna() & (df.date >= wk) & (df.date < end)]
                if games.empty:
                    continue
                f = model.fit(league, df, wk, prom, xi=xi, shrink=shrink, shot_w=shot_w)
                for g in games.itertuples():
                    mat = f.scores(g.home, g.away)
                    s = model.summarise(mat)
                    pk = model.pick_score(mat.tolist())[0]
                    p = (s["p_home"], s["p_draw"], s["p_away"])
                    o = scoring.outcome(int(g.hg), int(g.ag))
                    r = dict(id=g.id, league=league, season=season, week=wk, o=o, p=p,
                             rps=scoring.rps(p, o), ll=scoring.logloss(p, o), hit=float(p["HDA".index(o)] == max(p)),
                             rps_third=scoring.rps((1 / 3,) * 3, o), rps_base=scoring.rps(tuple(base), o),
                             over_hit=float((s["p_over25"] >= .5) == (g.hg + g.ag >= 3)),
                             score_hit=float(s["top_score"] == f"{g.hg}-{g.ag}"),
                             pick_hit=float(pk == f"{g.hg}-{g.ag}"), pick_pts=_pts(pk, g.hg, g.ag), top_pts=_pts(s["top_score"], g.hg, g.ag),
                             p_over=s["p_over25"], over=float(g.hg + g.ag >= 3), base_over=base_over,
                             p_btts=s["p_btts"], btts=float(g.hg > 0 and g.ag > 0), base_btts=base_btts,
                             ll_score=-float(np.log(max(1e-9, mat[min(int(g.hg), model.MAX_GOALS), min(int(g.ag), model.MAX_GOALS)]))),
                             ll_score_base=-float(np.log(freq.get(f"{min(int(g.hg), model.MAX_GOALS)}-{min(int(g.ag), model.MAX_GOALS)}", floor))),
                             pm_over=mt.get(g.id, np.nan))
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
    out["goals"] = dict(
        over25=dict(model=binary(res.p_over, res.over), base_rate=binary(res.base_over, res.over), calibration=bands(res.p_over, res.over)),
        btts=dict(model=binary(res.p_btts, res.btts), base_rate=binary(res.base_btts, res.btts), calibration=bands(res.p_btts, res.btts)),
        scoreline=dict(model_logloss=round(float(res.ll_score.mean()), 4), base_logloss=round(float(res.ll_score_base.mean()), 4),
                       top_score_hit=round(float(res.score_hit.mean()), 4),
                       pick_hit=round(float(res.pick_hit.mean()), 4), pick_points=round(float(res.pick_pts.mean()), 4),
                       top_points=round(float(res.top_pts.mean()), 4)))
    mo = res.dropna(subset=["pm_over"])
    if len(mo):
        out["goals"]["over25"]["vs_market"] = dict(n=int(len(mo)), model=binary(mo.p_over, mo.over), market=binary(mo.pm_over, mo.over),
                                                    calibration_market=bands(mo.pm_over, mo.over))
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
