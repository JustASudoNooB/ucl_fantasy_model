"""League matches from data/matches/{season}_{code}.json (openfootball layout, results merged in from
football-data.co.uk by elp.sync). One row per fixture; unplayed fixtures have no goals."""
from __future__ import annotations

import json
from datetime import datetime

import pandas as pd

from .config import LEAGUES, MATCHES


def match_id(league: str, date: str, home: str, away: str) -> str:
    return f"{league}|{date}|{home}|{away}"


# A fixture can move after its forecast is frozen (rescheduled, or the fixture list had the wrong day),
# and the result then arrives under a different id. Forecasts and results are matched on league and
# clubs with the dates at most this many days apart; a club pair meets once per league season.
DATE_SLACK = 4


def _days(a: str, b: str) -> int:
    return abs((datetime.fromisoformat(a[:10]) - datetime.fromisoformat(b[:10])).days)


def same_fixture(a: str, b: str) -> bool:
    if a == b:
        return True
    if a.count("|") < 3 or b.count("|") < 3:
        return False
    la, da, ha, aa = a.split("|", 3)
    lb, db, hb, ab = b.split("|", 3)
    return (la, ha, aa) == (lb, hb, ab) and _days(da, db) <= DATE_SLACK


def played_by_fixture(df: pd.DataFrame) -> dict[tuple, list[str]]:
    """(league, home, away) -> ids of finished matches."""
    out: dict[tuple, list[str]] = {}
    for mid in df[df.hg.notna()].id:
        lg, _, h, a = mid.split("|", 3)
        out.setdefault((lg, h, a), []).append(mid)
    return out


def result_id(mid: str, played: dict[tuple, list[str]]) -> str | None:
    """Id of the finished match a forecast id refers to: the same id, or the nearest date within
    DATE_SLACK days for the same league and clubs."""
    lg, d, h, a = mid.split("|", 3)
    c = [(_days(d, x.split("|", 2)[1]), x) for x in played.get((lg, h, a), [])]
    c = [x for x in c if x[0] <= DATE_SLACK]
    return min(c)[1] if c else None


def load(codes: list[str] | None = None) -> pd.DataFrame:
    rows = []
    for p in sorted(MATCHES.glob("*.json")):
        season, code = p.stem.split("_", 1)
        if codes is not None and code not in codes:
            continue
        for m in json.loads(p.read_text(encoding="utf-8")).get("matches", []):
            if not m.get("date"):
                continue
            sc = m.get("score")
            ft = sc if isinstance(sc, list) else (sc or {}).get("ft")
            played = bool(ft) and len(ft) == 2
            rows.append(dict(league=code, season=season, round=m.get("round", ""), date=m["date"],
                             time=(m.get("time") or "").strip()[:5], home=m["team1"], away=m["team2"],
                             hg=int(ft[0]) if played else None, ag=int(ft[1]) if played else None))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["hg"] = df["hg"].astype("Int64")
    df["ag"] = df["ag"].astype("Int64")
    df["id"] = [match_id(*r) for r in df[["league", "date", "home", "away"]].itertuples(index=False)]
    df = df.drop_duplicates("id", keep="last").sort_values(["date", "time", "league"]).reset_index(drop=True)
    return _shots(df)


def _shots(df: pd.DataFrame) -> pd.DataFrame:
    """Shots on target per side (hst, ast) from the football-data.co.uk files in data/odds, joined by
    match id. Missing where the files are not synced; the model then uses goals alone."""
    from .config import ODDS
    parts = []
    for p in ODDS.glob("*_*.csv"):
        try:
            d = pd.read_csv(p, usecols=lambda c: c in ("id", "HST", "AST"))
        except Exception:  # noqa: BLE001
            continue
        if {"id", "HST", "AST"} <= set(d.columns):
            parts.append(d.dropna())
    if not parts:
        return df.assign(hst=float("nan"), ast=float("nan"))
    sh = pd.concat(parts).drop_duplicates("id").rename(columns={"HST": "hst", "AST": "ast"})
    return df.merge(sh, on="id", how="left")


def kickoff_utc(league: str, date: str, time: str) -> datetime:
    """Kick-off in UTC. Fixtures without a time are treated as 12:00 local, the earliest usual slot."""
    tz = LEAGUES[league][2] if league in LEAGUES else None
    hh, mm = (time or "12:00").split(":")
    d = datetime.fromisoformat(date).replace(hour=int(hh), minute=int(mm))
    if tz is not None:
        d = d.replace(tzinfo=tz)
    return d.astimezone(__import__("datetime").timezone.utc)
