"""Forecast every unplayed top-5 league match in the next few days and freeze it in the ledger."""
from __future__ import annotations

import csv
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from . import __version__, ensemble, ledger, model, players
from .config import LEAGUES, ODDS, PICKS, ROOT, SEASON
from .data import kickoff_utc, load

TEMPLATE = ROOT / "picks" / "next_matches.csv"
DETAILS = ROOT / "ledger" / "details.jsonl"
GRID = 7                                   # scorelines 0-6 goals a side are kept for the match page


def detail(fit: "model.Fit", home: str, away: str) -> dict:
    """What a match page shows besides the headline numbers: the score grid, each side's scoring
    rate, and the ratings behind them (multiples of an average club in the league)."""
    m = fit.scores(home, away)
    lh, la = fit.rates(home, away)
    ah, dh = fit._ad(home)
    aa, da = fit._ad(away)
    return dict(grid=np.round(m[:GRID, :GRID], 4).tolist(), lam=[round(lh, 3), round(la, 3)],
                home_adv=round(float(np.exp(fit.home)), 3),
                attack=[round(float(np.exp(ah)), 3), round(float(np.exp(aa)), 3)],
                concede=[round(float(np.exp(-dh)), 3), round(float(np.exp(-da)), 3)], rho=round(fit.rho, 4))


def read_details() -> dict[str, dict]:
    if not DETAILS.exists():
        return {}
    out = {}
    for line in DETAILS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out.setdefault(d["id"], d)                 # first record wins: append-only, like the ledger
    return out


def save_details(df: pd.DataFrame, fits: dict, fc: "ensemble.Forecaster | None" = None) -> int:
    """Details for every saved match forecast that has not kicked off and has none yet, with the other
    models' score grids (trees, bookmakers, combined) frozen beside the statistical one."""
    have = read_details()
    now = ledger.now()
    todo = [r for r in ledger.read() if r["source"] == "model" and r["id"] not in have
            and kickoff_utc(r["league"], r["date"], r["time"]) > now]
    if not todo:
        return 0
    asof = str(now.date())
    DETAILS.parent.mkdir(parents=True, exist_ok=True)
    with open(DETAILS, "a", encoding="utf-8") as f:
        for r in todo:
            lg = r["league"]
            if lg not in fits:
                fits[lg] = model.fit(lg, df, asof, model.promoted_clubs(df, lg, SEASON))
            d = dict(id=r["id"], made_at=now.isoformat(timespec="seconds"), version=__version__,
                     **detail(fits[lg], r["home"], r["away"]))
            if fc is not None:
                gs = fc.grids(lg, r["id"], r["home"], r["away"])
                d["models"] = {k: np.round(g[:GRID, :GRID], 4).tolist() for k, g in gs.items() if g is not None and k != "stat"}
            f.write(json.dumps(d, separators=(",", ":")) + "\n")
    return len(todo)


def upcoming(df: pd.DataFrame, hours: int) -> pd.DataFrame:
    t = ledger.now()
    up = df[df.league.isin(list(LEAGUES)) & df.hg.isna() & (df.season == SEASON)].copy()
    up["ko"] = [kickoff_utc(r.league, r.date, r.time) for r in up.itertuples()]
    return up[(up.ko > t) & (up.ko <= t + timedelta(hours=hours))]


def market_now() -> dict[str, tuple[float, float, float]]:
    """id -> implied probabilities from data/odds/upcoming.csv (written by elp.sync)."""
    p = ODDS / "upcoming.csv"
    if not p.exists():
        return {}
    df = pd.read_csv(p)
    out = {}
    for r in df.dropna(subset=["id", "AvgH", "AvgD", "AvgA"]).itertuples():
        q = [1 / r.AvgH, 1 / r.AvgD, 1 / r.AvgA]
        s = sum(q)
        out[r.id] = tuple(x / s for x in q)
    return out


def run(hours: int = 30, template_days: int = 8) -> str:
    """Freeze forecasts for matches kicking off within `hours` (late enough to use the latest results,
    early enough that the twice-daily run never misses a kick-off), and list the next `template_days`
    days of fixtures for Zero's picks."""
    df = load()
    write_template(upcoming(df, template_days * 24))
    nz = add_zero(df)
    up = upcoming(df, hours)
    if up.empty:
        return f"no league matches in the next {hours} hours; {nz} of Zero's picks recorded"
    asof = str(ledger.now().date())
    fits = {lg: model.fit(lg, df, asof, model.promoted_clubs(df, lg, SEASON)) for lg in up.league.unique()}
    made = ledger.now().isoformat(timespec="seconds")
    mk = market_now()
    fc = ensemble.Forecaster(df, fits, mk)
    rows = []
    for g in up.itertuples():
        s = model.summarise(fits[g.league].scores(g.home, g.away))
        p = (s["p_home"], s["p_draw"], s["p_away"])
        base = dict(id=g.id, league=g.league, season=g.season, round=g.round, date=g.date, time=g.time,
                    home=g.home, away=g.away, made_at=made, version=__version__)
        rows.append(dict(base, source="model", pick="HDA"[p.index(max(p))], **s))
        gs = fc.grids(g.league, g.id, g.home, g.away)
        for src in ("trees", "combined"):
            if gs.get(src) is not None:
                t = model.summarise(gs[src])
                q = (t["p_home"], t["p_draw"], t["p_away"])
                rows.append(dict(base, source=src, pick="HDA"[q.index(max(q))], **t))
        if g.id in mk:
            q = mk[g.id]
            rows.append(dict(base, source="market", p_home=q[0], p_draw=q[1], p_away=q[2], pick="HDA"[q.index(max(q))]))
    n = ledger.append(rows)
    nd = save_details(df, fits, fc)
    sc = players.freeze(df)
    return (f"{len(up)} matches in the next {hours} hours: {n} new ledger rows, {nd} match details; {sc}; "
            f"{nz} of Zero's picks recorded")


def add_zero(df: pd.DataFrame) -> int:
    """Move Zero's picks into the ledger, but only those committed before kick-off."""
    known = df.set_index("id")
    rows = []
    for r in ledger.zero_picks():
        mid = r.get("id")
        if mid not in known.index:
            continue
        g = known.loc[mid]
        ko = kickoff_utc(g.league, g.date, g.time)
        when = r["committed"] or ledger.now()
        if when >= ko:
            continue                                   # saved after kick-off: not counted
        rows.append(dict(id=mid, league=g.league, season=g.season, round=g["round"], date=g.date, time=g.time,
                         home=g.home, away=g.away, source="zero", made_at=when.isoformat(timespec="seconds"),
                         pick=r["pick"], score_pick=(r.get("score") or "").strip(),
                         scorer_pick=(r.get("scorer") or "").strip(), note=(r.get("note") or "").strip(), version="zero"))
    return ledger.append(rows)


def write_template(up: pd.DataFrame) -> None:
    """picks/next_matches.csv: the coming matches with empty pick columns, and no model numbers, so
    Zero's picks are his own. Copy the rows you want into picks/zero.csv and fill them in."""
    TEMPLATE.parent.mkdir(exist_ok=True)
    with open(TEMPLATE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kickoff_utc", "home", "away", "pick", "score", "scorer", "note"])
        for g in up.sort_values("ko").itertuples():
            w.writerow([g.id, g.ko.strftime("%a %d %b %H:%M"), g.home, g.away, "", "", "", ""])
    if not PICKS.exists():
        with open(PICKS, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(["id", "pick", "score", "scorer", "note"])
