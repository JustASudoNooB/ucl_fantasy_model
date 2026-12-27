"""The model against the bookmakers, with an error range.

Three records, cleanest first:
- the season held out of tuning (HELD_OUT), from the out-of-sample record in models/oos.csv;
- the seasons the model's settings were tuned on, from the same record, which flatter it;
- the live ledger: forecasts saved before kick-off (reports/grades.csv), against prices at that moment.
The first two are scored against closing prices. Every past forecast was made by a model refitted on earlier matches.

RPS is lower-is-better, so a positive gap means the bookmakers were better. The range comes from redrawing whole
weeks (days for the short live record), so matches played together stay together.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import ensemble, scoring
from .backtest import REPORTS, market_close
from .data import load

HELD_OUT = "2024-25"          # never used for tuning, see DECISIONS.md


def gap_range(gap: pd.Series, group: pd.Series, n: int = 10_000, seed: int = 11) -> tuple[float, float]:
    """95% range of the average gap when whole groups of matches are redrawn."""
    g = pd.DataFrame({"gap": np.asarray(gap, float), "group": np.asarray(group)}).groupby("group")["gap"].agg(["sum", "size"])
    total, size = g["sum"].to_numpy(), g["size"].to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(g), (n, len(g)))
    low, high = np.percentile(total[pick].sum(axis=1) / size[pick].sum(axis=1), [2.5, 97.5])
    return float(low), float(high)


def line(name: str, model: pd.Series, market: pd.Series, group: pd.Series, base: pd.Series | None = None) -> dict:
    low, high = gap_range(model - market, group)
    out = dict(name=name, matches=int(len(model)), model=float(model.mean()), market=float(market.mean()),
               gap=float((model - market).mean()), low=low, high=high, base=None, share=None)
    if base is not None:
        out["base"] = float(base.mean())
        out["share"] = float((base.mean() - model.mean()) / (base.mean() - market.mean()))
    return out


def table(rows: list[dict]) -> str:
    out = ["| Record | Matches | Model RPS | Bookmakers' RPS | Base-rate RPS | Gap to bookmakers (95% range) | Share of their edge |",
           "|---|---|---|---|---|---|---|"]
    for r in rows:
        base = "" if r["base"] is None else f"{r['base']:.3f}"
        share = "" if r["share"] is None else f"{r['share']:.0%}"
        out.append(f"| {r['name']} | {r['matches']:,} | {r['model']:.3f} | {r['market']:.3f} | {base} "
                   f"| {r['gap']:+.4f} ({r['low']:+.4f} to {r['high']:+.4f}) | {share} |")
    return "\n".join(out)


def past_forecasts() -> pd.DataFrame:
    """RPS of the model, the closing price and the league's base rates for every past match that has all three."""
    df, close = load(), market_close()
    o = pd.read_csv(ensemble.OOS)
    o = o[o["id"].isin(close)].copy()
    base = {}
    for league, season in o[["league", "season"]].drop_duplicates().itertuples(index=False):
        past = df[(df["league"] == league) & df["hg"].notna() & (df["season"] < season)]
        base[league, season] = (np.mean(past["hg"] > past["ag"]), np.mean(past["hg"] == past["ag"]), np.mean(past["hg"] < past["ag"]))
    o["model"] = [scoring.rps((h, d, a), r) for h, d, a, r in zip(o["stat_h"], o["stat_d"], o["stat_a"], o["o"])]
    o["market"] = [scoring.rps(close[i], r) for i, r in zip(o["id"], o["o"])]
    o["base"] = [scoring.rps(base[lg, se], r) for lg, se, r in zip(o["league"], o["season"], o["o"])]
    o["week"] = pd.to_datetime(o["date"]).dt.to_period("W").astype(str)
    return o


def run() -> str:
    o = past_forecasts()
    held = o["season"] == HELD_OUT
    g = pd.read_csv(REPORTS / "grades.csv")
    live = g.pivot(index="id", columns="source", values="rps").dropna(subset=["model", "market"])
    day = live.index.to_series().str.split("|").str[1]
    rows = [line(name, x["model"], x["market"], x["week"], x["base"])
            for name, x in ((f"{HELD_OUT}, never used for tuning", o[held]),
                            (f"{o[~held]['season'].min()} and later, used for tuning, to {o['date'].max()}", o[~held]))]
    rows.append(line(f"Live, {day.min()} to {day.max()}", live["model"], live["market"], day))
    text = table(rows)
    (REPORTS / "scoreboard.md").write_text("# Model against the bookmakers\n\n" + text + "\n", encoding="utf-8")
    return text
