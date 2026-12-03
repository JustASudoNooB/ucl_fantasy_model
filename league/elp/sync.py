"""Refresh fixtures, results and odds. Runs on GitHub Actions (the sources are free and need no key).

1. openfootball season files (fixtures, some results) for the five top flights and their second tiers.
2. football-data.co.uk season CSVs: results merged into those files, and the full CSV (with the
   bookmakers' opening and closing odds) saved to data/odds/{season}_{div}.csv with our match ids.
3. football-data.co.uk fixtures.csv: odds for the coming week, saved to data/odds/upcoming.csv, so the
   market's view can be recorded next to the model's when a forecast is frozen.
"""
from __future__ import annotations

import io
import json

import httpx
import pandas as pd

from .config import LEAGUES, MATCHES, ODDS, ROOT, SECOND, SECOND_DIV, SEASON
from .data import match_id
from .names import club_key, name_map

OF = "https://raw.githubusercontent.com/openfootball/football.json/master"
FD = "https://www.football-data.co.uk"
UA = {"User-Agent": "euro-league-model (personal, non-commercial)"}


def _get(url: str) -> httpx.Response:
    return httpx.get(url, headers=UA, timeout=30, follow_redirects=True)


def _csv(content: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(io.StringIO(content.decode(enc)))
        except UnicodeDecodeError:
            continue
    raise ValueError("undecodable CSV")


def _divs() -> dict[str, str]:
    d = {code: LEAGUES[code][1] for code in LEAGUES}
    d.update({SECOND[c]: SECOND_DIV[SECOND[c]] for c in LEAGUES})
    return d


def _names(code: str) -> tuple[list[str], list[str]]:
    """Names used in this division (any season) and in the country's other division."""
    own, other = set(), set()
    for p in MATCHES.glob("*.json"):
        c = p.stem.split("_", 1)[1]
        if c.split(".")[0] != code.split(".")[0]:
            continue
        for m in json.loads(p.read_text(encoding="utf-8")).get("matches", []):
            if m.get("source") == "football-data.co.uk" and not m.get("round"):
                continue
            (own if c == code else other).update([m["team1"], m["team2"]])
    return sorted(own), sorted(other)


def openfootball(season: str = SEASON) -> list[str]:
    """Replace the fixture lists with openfootball's latest; results are merged back in by results()."""
    done = []
    for code in _divs():
        r = _get(f"{OF}/{season}/{code}.json")
        if r.status_code != 200:
            done.append(f"{code}:{r.status_code}")
            continue
        new = r.json()
        path = MATCHES / f"{season}_{code}.json"
        if path.exists():                               # keep results only football-data.co.uk had
            old = json.loads(path.read_text(encoding="utf-8"))
            have = {(m.get("date"), m["team1"], m["team2"]) for m in new.get("matches", [])}
            new["matches"] += [m for m in old.get("matches", []) if m.get("source") == "football-data.co.uk"
                               and not m.get("round") and (m.get("date"), m["team1"], m["team2"]) not in have]
        path.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        done.append(code)
    return done


def _merge(season: str, code: str, df: pd.DataFrame, nm: dict[str, str]) -> int:
    path = MATCHES / f"{season}_{code}.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"name": f"{code} {season}", "matches": []}
    by = {}
    for m in data["matches"]:
        by.setdefault((m["team1"], m["team2"]), []).append(m)
    added = 0
    for r in df.itertuples():
        t1, t2 = nm[r.HomeTeam], nm[r.AwayTeam]
        ft = [int(r.FTHG), int(r.FTAG)]
        cand = [m for m in by.get((t1, t2), []) if m.get("date") and abs((pd.Timestamp(m["date"]) - pd.Timestamp(r.date)).days) <= 3]
        if cand:
            m = cand[0]
            sc = m.get("score")
            if not (sc if isinstance(sc, list) else (sc or {}).get("ft")):
                m["date"], m["score"], m["source"] = r.date, {"ft": ft}, "football-data.co.uk"
                added += 1
            continue
        m = dict(round="", date=r.date, team1=t1, team2=t2, score={"ft": ft}, source="football-data.co.uk")
        data["matches"].append(m)
        by.setdefault((t1, t2), []).append(m)
        added += 1
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return added


def results(season: str = SEASON) -> list[str]:
    yy = season[2:4] + season[5:7]
    ODDS.mkdir(parents=True, exist_ok=True)
    done = []
    for code, div in _divs().items():
        r = _get(f"{FD}/mmz4281/{yy}/{div}.csv")
        if r.status_code != 200:
            done.append(f"{div}:{r.status_code}")
            continue
        df = _csv(r.content).dropna(subset=["HomeTeam", "AwayTeam"])
        df["date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
        own, other = _names(code)
        nm = name_map(sorted(set(df.HomeTeam) | set(df.AwayTeam)), own, other)
        played = df.dropna(subset=["FTHG", "FTAG", "date"])
        n = _merge(season, code, played, nm)
        if code in LEAGUES:
            df["id"] = [match_id(code, d, nm[h], nm[a]) for d, h, a in zip(df.date, df.HomeTeam, df.AwayTeam)]
            df.to_csv(ODDS / f"{season}_{div}.csv", index=False)
        done.append(f"{code}+{n}")
    return done


def upcoming() -> str:
    r = _get(f"{FD}/fixtures.csv")
    if r.status_code != 200:
        return f"fixtures.csv:{r.status_code}"
    df = _csv(r.content)
    df["date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
    out = []
    for code, (_, div, _) in LEAGUES.items():
        d = df[df.Div == div].copy()
        if d.empty:
            continue
        own, other = _names(code)
        nm = name_map(sorted(set(d.HomeTeam) | set(d.AwayTeam)), own, other)
        fx = {}
        for p in MATCHES.glob(f"{SEASON}_{code}.json"):
            for m in json.loads(p.read_text(encoding="utf-8"))["matches"]:
                fx.setdefault((m["team1"], m["team2"]), []).append(m["date"])
        ids = []
        for dt, h, a in zip(d.date, d.HomeTeam, d.AwayTeam):
            dates = [x for x in fx.get((nm[h], nm[a]), []) if x and abs((pd.Timestamp(x) - pd.Timestamp(dt)).days) <= 3]
            ids.append(match_id(code, dates[0], nm[h], nm[a]) if dates else None)
        d["id"] = ids
        out.append(d)
    if not out:
        return "fixtures.csv: no top-5 fixtures"
    up = pd.concat(out)
    up.to_csv(ODDS / "upcoming.csv", index=False)
    return f"upcoming odds: {up.id.notna().sum()}/{len(up)} matched"


ARCHIVE_COLS = ["Date", "Time", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "HS", "AS", "HST", "AST", "HF", "AF", "HC", "AC",
                "HY", "AY", "HR", "AR", "PSH", "PSD", "PSA", "PSCH", "PSCD", "PSCA", "AvgH", "AvgD", "AvgA",
                "AvgCH", "AvgCD", "AvgCA", "B365H", "B365D", "B365A", "BbAvH", "BbAvD", "BbAvA"]
ARCHIVE_SEASONS = [f"{y}-{str(y + 1)[2:]}" for y in range(2012, 2023)]


def archive(seasons: list[str] = ARCHIVE_SEASONS) -> str:
    """Past seasons of football-data.co.uk results and match statistics, both divisions, for training the
    learned models (data/archive/{season}_{code}.csv, club names in this project's spelling). Kept apart
    from data/matches so the match model and the app are unchanged by it."""
    out = ROOT / "data" / "archive"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for season in seasons:
        yy = season[2:4] + season[5:7]
        for code, div in _divs().items():
            path = out / f"{season}_{code}.csv"
            if path.exists():
                continue
            r = _get(f"{FD}/mmz4281/{yy}/{div}.csv")
            if r.status_code != 200:
                continue
            try:
                df = _csv(r.content).dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
            except Exception:  # noqa: BLE001
                continue
            df["date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
            own, other = _names(code)
            nm = name_map(sorted(set(df.HomeTeam) | set(df.AwayTeam)), own, other)
            df["home"], df["away"] = df.HomeTeam.map(nm), df.AwayTeam.map(nm)
            keep = ["date", "home", "away"] + [c for c in ARCHIVE_COLS[4:] if c in df]
            df[keep].dropna(subset=["date"]).to_csv(path, index=False)
            n += 1
    return f"archive: {n} files"


def run(history: bool = False) -> str:
    from . import scorers
    msgs = [f"openfootball: {', '.join(openfootball())}", f"results: {', '.join(results())}"]
    try:
        msgs.append(scorers.sync())
    except Exception as e:  # noqa: BLE001
        msgs.append(f"scorers failed: {type(e).__name__}")
    if history:
        for s in ("2023-24", "2024-25", "2025-26"):
            msgs.append(f"{s}: {', '.join(results(s))}")
        try:
            msgs.append(archive())
        except Exception as e:  # noqa: BLE001
            msgs.append(f"archive failed: {type(e).__name__}")
    try:
        msgs.append(upcoming())
    except Exception as e:  # noqa: BLE001
        msgs.append(f"upcoming odds failed: {type(e).__name__}")
    return "; ".join(msgs)
