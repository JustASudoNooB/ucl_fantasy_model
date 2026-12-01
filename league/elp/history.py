"""Week-by-week history of the season forecasts: every Monday of the season, each club's chance of the
title, a Champions League place and relegation, its expected points and its strength rating.

A Monday with a frozen copy in ledger/season/ uses it (made on the day). Mondays before the frozen copies
began are reconstructed from the results known on that date, with the current model, and are marked as
reconstructed. Strength = expected goal difference per match against an average club of the league on
neutral ground.

`python -m elp history` adds any missing Monday to reports/history.json (run on Mondays by the workflow).
"""
from __future__ import annotations

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd

from . import ledger, model, season
from .config import LEAGUES, REPORTS, ROOT, SEASON
from .data import load

OUT = REPORTS / "history.json"
FROZEN = ROOT / "ledger" / "season"
N_RECON = 2000


def strength(fit: "model.Fit", team: str) -> float:
    a, d = fit._ad(team)
    return round(float(fit.avg_total / 2 * (np.exp(a) - np.exp(-d))), 3)


def mondays(df: pd.DataFrame, league: str, until: date) -> list[str]:
    s = df[(df.league == league) & (df.season == SEASON)]
    if s.empty:
        return []
    first = date.fromisoformat(s.date.min())
    d = first + timedelta(days=(7 - first.weekday()) % 7 or 7)       # the Monday after the first matchday
    out = []
    while d <= until:
        out.append(d.isoformat())
        d += timedelta(days=7)
    return out


def _frozen(day: str, league: str) -> dict | None:
    p = FROZEN / f"{day}.json"
    if not p.exists():
        return None
    for lg in json.loads(p.read_text(encoding="utf-8")).get("leagues", []):
        if lg.get("league") == league:
            return {t["team"]: t for t in lg["teams"]}
    return None


def run(n: int = N_RECON) -> str:
    df = load()
    hist = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    today = ledger.now().date()
    added = 0
    for lg in LEAGUES:
        h = hist.setdefault(lg, {"dates": [], "reconstructed": [], "teams": {}})
        for day in mondays(df, lg, today):
            if day in h["dates"]:
                continue
            fit = model.fit(lg, df, day, model.promoted_clubs(df, lg, SEASON))
            fz = _frozen(day, lg)
            if fz is None:
                sim = season.simulate(lg, df, day, n=n, season_id=SEASON, with_scorers=False, fitted=fit)
                teams = {t["team"]: t for t in sim["teams"]}
            else:
                teams = fz
            i = len(h["dates"])
            h["dates"].append(day)
            h["reconstructed"].append(fz is None)
            for name, t in teams.items():
                rec = h["teams"].setdefault(name, {k: [] for k in ("title", "ucl", "down", "exp", "strength")})
                for k in rec:                                    # pad clubs first seen late
                    rec[k] += [None] * (i - len(rec[k]))
                rec["title"].append(t["title"])
                rec["ucl"].append(t["ucl"])
                rec["down"].append(t["relegated"])
                rec["exp"].append(t["exp_points"])
                rec["strength"].append(strength(fit, name))
            added += 1
    REPORTS.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(hist, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return f"history: {added} league-weeks added"
