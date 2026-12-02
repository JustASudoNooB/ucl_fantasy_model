"""Match previews for the site: head-to-head record, this season's team numbers and discipline.

    h2h       every league meeting between two clubs in the data: top flights from the openfootball
              history files (2010-11 to 2022-23, by league) plus both top two divisions since 2023-24
    numbers   this season's per-game figures from the football-data.co.uk files in data/odds: goals,
              expected goals, shots, shots on target, corners, fouls, yellow and red cards, overall and
              at the venue of the coming match, with league averages for comparison

Player-against-opponent records, suspensions and injuries are not in any free source this project
uses, so the previews leave them out and say so.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from functools import lru_cache

import pandas as pd

from .config import LEAGUES, ODDS, ROOT, SEASON
from .names import club_key

HISTORY = ROOT / "data" / "history"
ALIAS = {"inter": "internazionale milano", "estac troyes": "es troyes", "lens": "racing lens",
         "strasbourg": "strasbourg alsace"}
N_LAST = 6


def key(name: str) -> str:
    k = club_key(name)
    return ALIAS.get(k, k)


# ------------------------------------------------------------------------------------------ head to head

@lru_cache(maxsize=1)
def _meetings() -> dict[frozenset, list[tuple]]:
    """frozenset(key a, key b) -> [(date, league, home key, home goals, away goals)], newest first."""
    from .data import load
    rows: dict[tuple, tuple] = {}
    for p in sorted(HISTORY.glob("*_*.json")):
        season, code = p.stem.split("_", 1)
        for m in json.loads(p.read_text(encoding="utf-8")).get("matches", []):
            sc = m.get("score")
            ft = sc.get("ft") if isinstance(sc, dict) else sc if isinstance(sc, list) else None
            if not m.get("date") or not ft or len(ft) != 2 or None in ft:
                continue
            h, a = key(m["team1"]), key(m["team2"])
            rows[(m["date"], h, a)] = (m["date"], code, h, int(ft[0]), int(ft[1]))
    df = load()
    for r in df[df.hg.notna()].itertuples():
        h, a = key(r.home), key(r.away)
        rows[(r.date, h, a)] = (r.date, r.league, h, int(r.hg), int(r.ag))
    out: dict[frozenset, list[tuple]] = defaultdict(list)
    for (d, h, a), v in rows.items():
        out[frozenset((h, a))].append(v)
    for v in out.values():
        v.sort(key=lambda x: x[0], reverse=True)
    return dict(out)


def since() -> dict[str, str]:
    """First season of top-flight history per league."""
    first: dict[str, str] = {}
    for p in sorted(HISTORY.glob("*_*.json")):
        season, code = p.stem.split("_", 1)
        if code in LEAGUES and code not in first:
            first[code] = season
    return first


def h2h(home: str, away: str, before: str | None = None) -> dict:
    """League meetings, from the point of view of the coming fixture's home side."""
    kh, ka = key(home), key(away)
    ms = [m for m in _meetings().get(frozenset((kh, ka)), []) if before is None or m[0] < before]
    w = d = l = gf = ga = 0
    vw = vd = vl = 0
    for date, lg, hk, hg, ag in ms:
        f, a = (hg, ag) if hk == kh else (ag, hg)
        gf += f
        ga += a
        res = "W" if f > a else "D" if f == a else "L"
        w += res == "W"
        d += res == "D"
        l += res == "L"
        if hk == kh:                                    # same venue as the coming match
            vw += res == "W"
            vd += res == "D"
            vl += res == "L"
    last = [[date, lg, hk == kh, hg, ag] for date, lg, hk, hg, ag in ms[:N_LAST]]
    return dict(n=len(ms), w=w, d=d, l=l, gf=gf, ga=ga, venue=[vw, vd, vl], last=last)


# ---------------------------------------------------------------------------------------- season numbers

STATS = {"xG": ("xgf", "xga"), "S": ("sh", "sha"), "ST": ("sot", "sota"), "C": ("cor", "cora"), "F": ("fo", "foa"),
         "Y": ("yc", "yca"), "R": ("rc", "rca")}


def _rows(league: str, season: str = SEASON) -> pd.DataFrame:
    """One row per club per match: that club's figures (own) and its opponent's (against)."""
    p = ODDS / f"{season}_{LEAGUES[league][1]}.csv"
    if not p.exists():
        return pd.DataFrame()
    d = pd.read_csv(p)
    if "id" not in d:
        return pd.DataFrame()
    d = d.dropna(subset=["id", "FTHG", "FTAG"])
    parts = d["id"].str.split("|", expand=True)
    out = []
    for side in ("H", "A"):
        o = "A" if side == "H" else "H"
        t = pd.DataFrame({"team": parts[2] if side == "H" else parts[3], "home": side == "H", "date": parts[1]})
        t["gf"], t["ga"] = ((d.FTHG, d.FTAG) if side == "H" else (d.FTAG, d.FTHG))
        t["gf"], t["ga"] = t["gf"].values, t["ga"].values
        for a, (own, opp) in STATS.items():
            t[own] = d[side + a].values if side + a in d else math.nan
            t[opp] = d[o + a].values if o + a in d else math.nan
        out.append(t)
    return pd.concat(out, ignore_index=True)


def _avg(t: pd.DataFrame) -> dict:
    n = len(t)
    if not n:
        return dict(n=0)
    r = dict(n=n)
    for c in ("gf", "ga", "xgf", "xga", "sh", "sha", "sot", "sota", "cor", "fo", "yc", "rc"):
        if c in t and t[c].notna().any():
            r[c] = round(float(t[c].mean()), 2)
    r["cs"] = int((t.ga == 0).sum())                       # clean sheets
    r["fts"] = int((t.gf == 0).sum())                      # failed to score
    r["btts"] = int(((t.gf > 0) & (t.ga > 0)).sum())
    r["o25"] = int(((t.gf + t.ga) > 2).sum())
    if "rc" in t:
        r["reds"] = int(t.rc.fillna(0).sum())
        r["yellows"] = int(t.yc.fillna(0).sum())
    return r


def numbers(league: str) -> dict:
    """{'avg': league per-game averages, 'teams': {club: {'all':…, 'home':…, 'away':…, 'cards_rank': n}}}."""
    t = _rows(league)
    if t.empty:
        return dict(avg={}, teams={})
    teams = {}
    for name, g in t.groupby("team"):
        teams[name] = {"all": _avg(g), "home": _avg(g[g.home]), "away": _avg(g[~g.home])}
    # rank by cards a game (yellow 1, red 3), 1 = most booked
    pts = {n: (v["all"].get("yc", 0) + 3 * v["all"].get("rc", 0)) for n, v in teams.items()}
    for i, n in enumerate(sorted(pts, key=lambda n: -pts[n])):
        teams[n]["cards_rank"] = i + 1
    return dict(avg=_avg(t), teams=teams, clubs=len(teams))


def preview(league: str, home: str, away: str, nums: dict) -> dict:
    tm = nums.get("teams", {})
    h, a = tm.get(home, {}), tm.get(away, {})
    return dict(h2h=h2h(home, away),
                home={"all": h.get("all"), "venue": h.get("home"), "cards_rank": h.get("cards_rank")},
                away={"all": a.get("all"), "venue": a.get("away"), "cards_rank": a.get("cards_rank")})
