"""League matches from data/matches/{season}_{code}.json (openfootball layout, results merged in from
football-data.co.uk by elp.sync). One row per fixture; unplayed fixtures have no goals."""
from __future__ import annotations

import json
from datetime import datetime

import pandas as pd

from .config import LEAGUES, MATCHES


def match_id(league: str, date: str, home: str, away: str) -> str:
    return f"{league}|{date}|{home}|{away}"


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
    return df


def kickoff_utc(league: str, date: str, time: str) -> datetime:
    """Kick-off in UTC. Fixtures without a time are treated as 12:00 local, the earliest usual slot."""
    tz = LEAGUES[league][2] if league in LEAGUES else None
    hh, mm = (time or "12:00").split(":")
    d = datetime.fromisoformat(date).replace(hour=int(hh), minute=int(mm))
    if tz is not None:
        d = d.replace(tzinfo=tz)
    return d.astimezone(__import__("datetime").timezone.utc)
