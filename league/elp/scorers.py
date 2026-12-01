"""Top scorers per league from the football-data.org API (free plan: the 100 leading scorers of each
league this season, with goals, assists, penalties and matches played). Needs the key in the
UFE_FOOTBALL_DATA_KEY environment variable (a GitHub secret; never stored in the repository, as the
provider's terms require). Football data provided by the Football-Data.org API.

Writes data/scorers/{league}.csv with the club names matched to the fixture files.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone

import httpx
import pandas as pd

from .config import LEAGUES, MATCHES, ROOT, SEASON
from .names import name_map

OUT = ROOT / "data" / "scorers"
API = "https://api.football-data.org/v4"
CODES = {"en.1": "PL", "es.1": "PD", "de.1": "BL1", "it.1": "SA", "fr.1": "FL1"}


def _clubs(code: str) -> list[str]:
    p = MATCHES / f"{SEASON}_{code}.json"
    if not p.exists():
        return []
    m = json.loads(p.read_text(encoding="utf-8")).get("matches", [])
    return sorted({x["team1"] for x in m} | {x["team2"] for x in m})


def sync(key: str | None = None) -> str:
    key = key or os.environ.get("UFE_FOOTBALL_DATA_KEY", "")
    if not key:
        return "scorers: no UFE_FOOTBALL_DATA_KEY"
    OUT.mkdir(parents=True, exist_ok=True)
    read_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    done = []
    for code, comp in CODES.items():
        r = httpx.get(f"{API}/competitions/{comp}/scorers", params={"limit": 100},
                      headers={"X-Auth-Token": key}, timeout=30)
        time.sleep(6.5)                                  # free plan: 10 requests a minute
        if r.status_code != 200:
            done.append(f"{comp}:{r.status_code}")
            continue
        rows = []
        for s in r.json().get("scorers", []):
            rows.append(dict(player=s["player"]["name"], team_fd=s["team"]["name"], tla=s["team"].get("tla"),
                             position=s["player"].get("section") or s["player"].get("position"),
                             goals=s.get("goals") or 0, assists=s.get("assists") or 0,
                             penalties=s.get("penalties") or 0, played=s.get("playedMatches") or 0, read_at=read_at))
        df = pd.DataFrame(rows)
        if df.empty:
            done.append(f"{comp}:0")
            continue
        nm = name_map(sorted(df.team_fd.unique()), _clubs(code), [])
        df["team"] = df.team_fd.map(nm)
        df.to_csv(OUT / f"{code}.csv", index=False)
        from .players import history_append          # local import: players imports this module
        history_append(code, df, read_at)
        done.append(f"{comp}:{len(df)}")
    return "scorers: " + ", ".join(done)


def load(code: str) -> pd.DataFrame:
    p = OUT / f"{code}.csv"
    if not p.exists():
        return pd.DataFrame(columns=["player", "team", "goals", "assists", "penalties", "played"])
    return pd.read_csv(p)
