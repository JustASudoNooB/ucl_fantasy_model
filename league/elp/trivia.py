"""Daily trivia for Zero xG: three questions a day (easy, medium, hard), the same for every player.

Every question is computed from match data in this repository, so an answer can only be as wrong as the data:
  data/history/  openfootball seasons 2010-11 to 2022-23 (public domain), top-5 leagues
  data/matches/  2023-24 onwards (openfootball fixtures, football-data.co.uk results)
  data/scorers/  the current top-scorer lists (football-data.org)
A finished season is used only if every fixture of its double round robin has a result and the table computed
from those results has the champion and runner-up in VERIFIED, a hand-checked list.

The repository is public, so the questions are not kept in it. `python -m elp trivia` builds the next days'
sets with a seed derived from the game database's secret key and uploads them; players can read a question
only by starting its timer, and answers are checked by the database. In CI it prints counts, never questions.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import random
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from .config import LEAGUES, MATCHES, ROOT, SEASON
from .data import kickoff_utc
from .names import club_key
from .site import short

HISTORY = ROOT / "data" / "history"
SCORERS = ROOT / "data" / "scorers"
IST = ZoneInfo("Asia/Kolkata")          # a new set every midnight, India time; the database uses the same day
DAYS_AHEAD = 7                          # sets kept ready; each run rebuilds the days nobody has seen yet
CUTS = (0.34, 0.60)                     # difficulty below 0.34 is easy, below 0.60 medium, else hard
SETTLE = timedelta(hours=3)             # a match counts as finished three hours after kick-off
ART = {"en.1": "the Premier League", "es.1": "La Liga", "de.1": "the Bundesliga", "it.1": "Serie A", "fr.1": "Ligue 1"}
OBSCURE = {"en.1": 0.0, "es.1": 0.05, "it.1": 0.08, "de.1": 0.08, "fr.1": 0.12}
SRC_RESULTS = "Match results: openfootball and football-data.co.uk"
SRC_FD = "Football data provided by the Football-Data.org API"
KIND_W = {"champion": 1.0, "tf_champion": 0.8, "league_of": 0.7, "c_club": 1.0, "runner_up": 0.9, "points": 0.8, "gap": 0.6, "most_goals": 0.9, "fewest_conceded": 0.8,
          "most_draws": 0.6, "away_wins": 0.6, "biggest_win": 0.8, "scoreline": 1.0,
          "c_result": 1.6, "c_leader": 1.0, "c_top": 1.0, "c_compare": 1.2}
POPULAR = {"manchester city", "manchester united", "liverpool", "arsenal", "chelsea", "tottenham hotspur",
           "newcastle united", "real madrid", "barcelona", "atletico madrid", "bayern munchen", "borussia dortmund",
           "bayer leverkusen", "juventus", "inter", "internazionale milano", "milan", "napoli", "roma",
           "paris saint germain", "olympique marseille"}

# Champion and runner-up of every season used, as club keys (elp.names.club_key); "a|b" accepts either key.
VERIFIED = {
    "en.1": {"2010-11": ("manchester united", "chelsea"), "2011-12": ("manchester city", "manchester united"),
             "2012-13": ("manchester united", "manchester city"), "2013-14": ("manchester city", "liverpool"),
             "2014-15": ("chelsea", "manchester city"), "2015-16": ("leicester city", "arsenal"),
             "2016-17": ("chelsea", "tottenham hotspur"), "2017-18": ("manchester city", "manchester united"),
             "2018-19": ("manchester city", "liverpool"), "2019-20": ("liverpool", "manchester city"),
             "2020-21": ("manchester city", "manchester united"), "2021-22": ("manchester city", "liverpool"),
             "2022-23": ("manchester city", "arsenal"), "2023-24": ("manchester city", "arsenal"),
             "2024-25": ("liverpool", "arsenal"), "2025-26": ("arsenal", "manchester city")},
    "es.1": {"2012-13": ("barcelona", "real madrid"), "2013-14": ("atletico madrid", "barcelona"),
             "2014-15": ("barcelona", "real madrid"), "2015-16": ("barcelona", "real madrid"),
             "2016-17": ("real madrid", "barcelona"), "2017-18": ("barcelona", "atletico madrid"),
             "2018-19": ("barcelona", "atletico madrid"), "2019-20": ("real madrid", "barcelona"),
             "2020-21": ("atletico madrid", "real madrid"), "2021-22": ("real madrid", "barcelona"),
             "2022-23": ("barcelona", "real madrid"), "2023-24": ("real madrid", "barcelona"),
             "2024-25": ("barcelona", "real madrid"), "2025-26": ("barcelona", "real madrid")},
    "de.1": {"2010-11": ("borussia dortmund", "bayer leverkusen"), "2011-12": ("borussia dortmund", "bayern munchen"),
             "2012-13": ("bayern munchen", "borussia dortmund"), "2013-14": ("bayern munchen", "borussia dortmund"),
             "2014-15": ("bayern munchen", "wolfsburg"), "2015-16": ("bayern munchen", "borussia dortmund"),
             "2016-17": ("bayern munchen", "rb leipzig"), "2017-18": ("bayern munchen", "schalke"),
             "2018-19": ("bayern munchen", "borussia dortmund"), "2019-20": ("bayern munchen", "borussia dortmund"),
             "2020-21": ("bayern munchen", "rb leipzig"), "2021-22": ("bayern munchen", "borussia dortmund"),
             "2022-23": ("bayern munchen", "borussia dortmund"), "2023-24": ("bayer leverkusen", "stuttgart"),
             "2024-25": ("bayern munchen", "bayer leverkusen"), "2025-26": ("bayern munchen", "borussia dortmund")},
    "it.1": {"2013-14": ("juventus", "roma"), "2014-15": ("juventus", "roma"), "2015-16": ("juventus", "napoli"),
             "2016-17": ("juventus", "roma"), "2017-18": ("juventus", "napoli"), "2018-19": ("juventus", "napoli"),
             "2019-20": ("juventus", "inter|internazionale milano"),
             "2020-21": ("inter|internazionale milano", "milan"), "2021-22": ("milan", "inter|internazionale milano"),
             "2022-23": ("napoli", "lazio|lazio roma"), "2023-24": ("inter|internazionale milano", "milan"),
             "2024-25": ("napoli", "inter|internazionale milano"), "2025-26": ("inter|internazionale milano", "napoli")},
    "fr.1": {"2014-15": ("paris saint germain", "olympique lyonnais"),
             "2015-16": ("paris saint germain", "olympique lyonnais"), "2016-17": ("monaco", "paris saint germain"),
             "2017-18": ("paris saint germain", "monaco"), "2018-19": ("paris saint germain", "lille"),
             "2020-21": ("lille", "paris saint germain"), "2021-22": ("paris saint germain", "olympique marseille"),
             "2022-23": ("paris saint germain", "lens|racing lens"), "2023-24": ("paris saint germain", "monaco"),
             "2024-25": ("paris saint germain", "olympique marseille"),
             "2025-26": ("paris saint germain", "lens|racing lens")},
}

# Fuller club names than the app's short ones ("Man City"), keyed by club key; anything else uses elp.site.short.
DISPLAY = {
    "manchester city": "Manchester City", "manchester united": "Manchester United", "tottenham hotspur": "Tottenham Hotspur",
    "newcastle united": "Newcastle United", "west ham united": "West Ham United", "nottingham forest": "Nottingham Forest",
    "wolverhampton wanderers": "Wolverhampton Wanderers", "brighton hove albion": "Brighton & Hove Albion",
    "leeds united": "Leeds United", "bayern munchen": "Bayern Munich", "borussia dortmund": "Borussia Dortmund",
    "bayer leverkusen": "Bayer Leverkusen", "borussia monchengladbach": "Borussia Mönchengladbach",
    "bor monchengladbach": "Borussia Mönchengladbach", "hamburger": "Hamburger SV", "hertha": "Hertha Berlin",
    "1 fsv mainz": "Mainz 05", "1 koln": "1. FC Köln", "1 nurnberg": "1. FC Nürnberg", "1 union berlin": "Union Berlin",
    "spvgg greuther furth": "Greuther Fürth", "schalke": "Schalke 04", "paris saint germain": "Paris Saint-Germain",
    "olympique lyonnais": "Lyon", "olympique marseille": "Marseille", "montpellier hsc": "Montpellier",
    "stade rennais": "Rennes", "stade reims": "Reims", "stade brestois 29": "Brest", "racing lens": "Lens",
    "girondins bordeaux": "Bordeaux", "ea guingamp": "Guingamp", "dijon fco": "Dijon", "sm caen": "Caen",
    "nimes olympique": "Nîmes", "estac troyes": "Troyes", "es troyes": "Troyes", "nancy lorraine": "Nancy",
    "evian thonon gaillard": "Évian", "gazelec ajaccio": "Gazélec Ajaccio", "clermont foot 63": "Clermont",
    "strasbourg alsace": "Strasbourg", "internazionale milano": "Inter", "milan": "AC Milan", "lazio roma": "Lazio",
    "uc sampdoria": "Sampdoria", "spal ferrara": "SPAL", "delfino pescara": "Pescara", "chievo verona": "Chievo",
    "us sassuolo": "Sassuolo", "atletico madrid": "Atlético Madrid", "celta": "Celta Vigo", "celta vigo": "Celta Vigo",
    "rcd espanyol barcelona": "Espanyol", "espanyol barcelona": "Espanyol", "real sociedad futbol": "Real Sociedad",
    "rayo vallecano madrid": "Rayo Vallecano", "deportivo alaves": "Alavés", "real racing santander": "Racing Santander",
}


def name(raw: str) -> str:
    return DISPLAY.get(club_key(raw)) or short(raw)


def _is(raw: str, keys: str) -> bool:
    return club_key(raw) in keys.split("|")


def _day(d: str | date) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d.day} {d:%B %Y}"


def _weekday(d: str | date) -> str:
    d = date.fromisoformat(d) if isinstance(d, str) else d
    return f"{d:%A} {d.day} {d:%B}"


def _start(season: str) -> int:
    return int(season[:4])


def _rng(seed: bytes, *parts: object) -> random.Random:
    h = hmac.new(seed, "|".join(map(str, parts)).encode(), hashlib.sha256).digest()
    return random.Random(int.from_bytes(h[:8], "big"))


# ----------------------------------------------------------------------------------------------- seasons

@dataclass(frozen=True)
class Match:
    date: str
    time: str
    home: str
    away: str
    hg: int | None
    ag: int | None
    ht: tuple[int, int] | None

    @property
    def played(self) -> bool:
        return self.hg is not None


@dataclass
class Season:
    league: str
    season: str
    matches: list[Match]
    teams: list[str]
    table: list[dict]
    complete: bool
    verified: bool

    def row(self, team: str) -> dict:
        return next(r for r in self.table if r["team"] == team)


def table(matches: list[Match]) -> list[dict]:
    t: dict[str, dict] = {}
    for m in matches:
        for side in (m.home, m.away):
            t.setdefault(side, dict(team=side, p=0, w=0, d=0, l=0, gf=0, ga=0, pts=0, hw=0, aw=0))
        if not m.played:
            continue
        h, a = t[m.home], t[m.away]
        h["p"] += 1; a["p"] += 1
        h["gf"] += m.hg; h["ga"] += m.ag; a["gf"] += m.ag; a["ga"] += m.hg
        if m.hg > m.ag:
            h["w"] += 1; h["hw"] += 1; h["pts"] += 3; a["l"] += 1
        elif m.hg < m.ag:
            a["w"] += 1; a["aw"] += 1; a["pts"] += 3; h["l"] += 1
        else:
            h["d"] += 1; a["d"] += 1; h["pts"] += 1; a["pts"] += 1
    return sorted(t.values(), key=lambda r: (-r["pts"], -(r["gf"] - r["ga"]), -r["gf"], r["team"]))


def _read(path, league: str) -> list[Match]:
    out = []
    for m in json.loads(path.read_text(encoding="utf-8")).get("matches", []):
        if not m.get("date"):
            continue
        sc = m.get("score")
        ft = sc if isinstance(sc, list) else (sc or {}).get("ft") if isinstance(sc, dict) else None
        ht = (sc or {}).get("ht") if isinstance(sc, dict) else None
        ok = bool(ft) and len(ft) == 2 and None not in ft
        out.append(Match(m["date"], (m.get("time") or "").strip()[:5], m["team1"], m["team2"],
                         int(ft[0]) if ok else None, int(ft[1]) if ok else None,
                         (int(ht[0]), int(ht[1])) if ok and ht and len(ht) == 2 and None not in ht else None))
    return out


def seasons() -> list[Season]:
    return list(_seasons())


@lru_cache(maxsize=1)
def _seasons() -> tuple[Season, ...]:
    files: dict[tuple[str, str], object] = {}
    for folder in (HISTORY, MATCHES):          # data/matches wins where both hold a season
        for p in sorted(folder.glob("*_*.json")):
            season, code = p.stem.split("_", 1)
            if code in LEAGUES:
                files[(code, season)] = p
    out = []
    for (code, season), p in sorted(files.items()):
        ms = _read(p, code)
        teams = sorted({m.home for m in ms} | {m.away for m in ms})
        n = len(teams)
        pairs = {(m.home, m.away) for m in ms if m.played}
        complete = n >= 16 and len(pairs) == n * (n - 1) == sum(m.played for m in ms)
        tab = table(ms)
        ver = VERIFIED.get(code, {}).get(season)
        verified = bool(complete and ver and _is(tab[0]["team"], ver[0]) and _is(tab[1]["team"], ver[1]))
        out.append(Season(code, season, ms, teams, tab, complete, verified))
    return tuple(out)


# --------------------------------------------------------------------------------------------- questions

@dataclass
class Q:
    key: str          # kind|league|season|detail: never asked twice
    kind: str
    league: str
    season: str
    prompt: str
    options: list[str]
    answer: int
    note: str
    source: str
    d: float          # difficulty, 0 (easy) to 1
    ordered: bool = False   # numbers stay in order; other options are shuffled again for each player

    @property
    def tier(self) -> int:
        return 1 if self.d < CUTS[0] else 2 if self.d < CUTS[1] else 3

    def row(self, day: date, tier: int) -> dict:
        return dict(day=day.isoformat(), tier=tier, key=self.key, kind=self.kind, league=self.league,
                    prompt=self.prompt, options=self.options, answer=self.answer, ordered=self.ordered,
                    note=self.note, source=self.source)


def _q(seed: bytes, key: str, kind: str, s: Season | None, league: str, prompt: str, correct: str,
       wrong: list[str], note: str, d: float, source: str = SRC_RESULTS, ordered: bool = False,
       fewest: int = 3) -> Q | None:
    opts = [correct] + [w for w in dict.fromkeys(wrong) if w != correct][:3]
    if len(opts) < fewest or len(set(opts)) != len(opts):
        return None
    if not ordered:
        _rng(seed, "options", key).shuffle(opts)
    elif all(o.lstrip("-").isdigit() for o in opts):
        opts.sort(key=int)
    elif set(opts) == {"True", "False"}:
        opts = ["True", "False"]
    return Q(key, kind, league, s.season if s else SEASON, prompt, opts, opts.index(correct), note, source,
             round(min(d, 0.99), 3), ordered)


def _numbers(seed: bytes, key: str, n: int, lo: int = 0, spread: int = 6) -> list[int]:
    """n plus three distinct nearby values at least two apart, in random positions around n."""
    r = _rng(seed, "numbers", key)
    picks = [n]
    for width in (spread, spread * 2, spread * 4):      # wider only when n sits at the lower bound
        cands = [n + k for k in range(-width, width + 1) if k and n + k >= lo and n + k not in picks]
        r.shuffle(cands)
        for c in cands:
            if len(picks) == 4:
                break
            if all(abs(c - p) >= 2 for p in picks):
                picks.append(c)
        if len(picks) == 4:
            break
    return sorted(picks)


def _scores(seed: bytes, key: str, h: int, a: int) -> list[str]:
    r = _rng(seed, "scores", key)
    cands = [(a, h), (h + 1, a), (h, a + 1), (h - 1, a), (h, a - 1), (h + 1, a + 1), (h + 2, a), (h, a + 2)]
    cands = [c for c in dict.fromkeys(cands) if min(c) >= 0 and c != (h, a)]
    r.shuffle(cands)
    return [f"{x}-{y}" for x, y in cands[:3]]


def _age(s: Season) -> int:
    return max(0, _start(SEASON) - 1 - _start(s.season))


def _hist_d(base: float, s: Season, per_year: float = 0.025) -> float:
    return base + per_year * min(_age(s), 12) + OBSCURE[s.league]


def _leader(rows: list[dict], stat: str, margin: int, reverse: bool = True) -> list[dict] | None:
    rs = sorted(rows, key=lambda r: (-r[stat] if reverse else r[stat], r["team"]))
    gap = (rs[0][stat] - rs[1][stat]) if reverse else (rs[1][stat] - rs[0][stat])
    return rs if gap >= margin else None


_SEASONS_OF: dict[str, int] = {}


def _seasons_of(k: str) -> int:
    if not _SEASONS_OF:
        for s in seasons():
            if s.complete and s.verified:
                for t in s.teams:
                    _SEASONS_OF[club_key(t)] = _SEASONS_OF.get(club_key(t), 0) + 1
    return _SEASONS_OF.get(k, 1)


def historical(seed: bytes, s: Season) -> list[Q]:
    if not (s.complete and s.verified):
        return []
    L, art, yr = s.league, ART[s.league], s.season
    c, r = s.table[0], s.table[1]
    cn, rn = name(c["team"]), name(r["team"])
    gap = c["pts"] - r["pts"]
    others = [name(x["team"]) for x in s.table[1:6]]
    qs = []
    level = f"level on points with {rn} and ahead on goal difference" if gap == 0 else f"{gap} ahead of {rn}"
    qs.append(_q(seed, f"champion|{L}|{yr}", "champion", s, L, f"Who won {art} in {yr}?", cn, others[:3],
                 f"{cn} won with {c['pts']} points, {level}.", _hist_d(0.10, s)))
    tf = _rng(seed, "tf", L, yr)
    pos = 0 if tf.random() < 0.5 else tf.choice([1, 2])
    claim = name(s.table[pos]["team"])
    qs.append(_q(seed, f"tf_champion|{L}|{yr}", "tf_champion", s, L, f"True or false: {claim} won {art} in {yr}.",
                 "True" if pos == 0 else "False", ["False" if pos == 0 else "True"],
                 f"True: {cn} won it with {c['pts']} points." if pos == 0 else
                 f"False: {cn} won it. {claim} finished {('second', 'third')[pos - 1]}.",
                 _hist_d(0.06, s), ordered=True, fewest=2))
    qs.append(_q(seed, f"runner_up|{L}|{yr}", "runner_up", s, L, f"Who finished second in {art} in {yr}?", rn,
                 [cn] + [name(x["team"]) for x in s.table[2:5]],
                 f"{rn} finished on {r['pts']} points, {gap} behind champions {cn}." if gap else
                 f"{rn} finished level with champions {cn} on {r['pts']} points and lost out on goal difference.",
                 _hist_d(0.36, s)))
    nums = _numbers(seed, f"points|{L}|{yr}", c["pts"], lo=50)
    qs.append(_q(seed, f"points|{L}|{yr}", "points", s, L,
                 f"{cn} won {art} in {yr}. How many points did they finish with?", str(c["pts"]),
                 [str(n) for n in nums if n != c["pts"]],
                 f"{c['pts']} points: {c['w']} wins, {c['d']} draws and {c['l']} defeats in {c['p']} games.",
                 _hist_d(0.60, s), ordered=True))
    if gap > 0:
        nums = sorted({gap} | set(_rng(seed, "gap", L, yr).sample([g for g in range(1, max(gap + 7, 9)) if g != gap], 3)))
        qs.append(_q(seed, f"gap|{L}|{yr}", "gap", s, L, f"By how many points did {cn} win {art} in {yr}?", str(gap),
                     [str(n) for n in nums if n != gap], f"{cn} {c['pts']}, {rn} {r['pts']}.", _hist_d(0.55, s),
                     ordered=True))
    rows = s.table
    for stat, kind, margin, rev, base, prompt, verb in [
            ("gf", "most_goals", 4, True, 0.34, "Which club scored the most goals in {art} in {yr}?", "scored"),
            ("ga", "fewest_conceded", 3, False, 0.42, "Which club conceded the fewest goals in {art} in {yr}?", "conceded"),
            ("d", "most_draws", 2, True, 0.66, "Which club drew the most games in {art} in {yr}?", "drew"),
            ("aw", "away_wins", 2, True, 0.56, "Which club won the most away games in {art} in {yr}?", "won")]:
        rs = _leader(rows, stat, margin, rev)
        if not rs:
            continue
        unit = {"gf": "goals", "ga": "goals", "d": "games", "aw": "away games"}[stat]
        of = f" of {rs[0]['p'] // 2}" if stat == "aw" else f" of {rs[0]['p']}" if stat == "d" else f" in {rs[0]['p']} games"
        note = (f"{name(rs[0]['team'])} {verb} {rs[0][stat]}{of}. Next: {name(rs[1]['team'])} with {rs[1][stat]}."
                if stat in ("d", "aw") else
                f"{name(rs[0]['team'])} {verb} {rs[0][stat]} {unit}{of}. Next: {name(rs[1]['team'])} with {rs[1][stat]}.")
        qs.append(_q(seed, f"{kind}|{L}|{yr}", kind, s, L, prompt.format(art=art, yr=yr), name(rs[0]["team"]),
                     [name(x["team"]) for x in rs[1:4]], note, _hist_d(base, s)))
    wins = sorted((m for m in s.matches if m.hg != m.ag), key=lambda m: (-abs(m.hg - m.ag), -(m.hg + m.ag), m.date))
    if len(wins) > 4 and abs(wins[0].hg - wins[0].ag) > abs(wins[1].hg - wins[1].ag):
        line = lambda m: f"{name(m.home)} {m.hg}-{m.ag} {name(m.away)}"
        qs.append(_q(seed, f"biggest_win|{L}|{yr}", "biggest_win", s, L, f"Which was the biggest win in {art} in {yr}?",
                     line(wins[0]), [line(m) for m in wins[1:4]],
                     f"{line(wins[0])} on {_day(wins[0].date)}.", _hist_d(0.62, s)))
    lr = _rng(seed, "league_of", L, yr)
    for x in s.table:
        k = club_key(x["team"])
        # one season per club, chosen by the seed, so a club is asked about once
        if k in POPULAR or _rng(seed, "league_of_season", k).random() > 1 / max(1, _seasons_of(k)):
            continue
        leagues = [LEAGUES[c][0] for c in LEAGUES if c != L]
        lr.shuffle(leagues)
        qs.append(_q(seed, f"league_of|{L}|{k}", "league_of", s, L,
                     f"{name(x['team'])} played in which league in {yr}?", LEAGUES[L][0], leagues[:3],
                     f"{name(x['team'])} finished {_ordinal(s.table.index(x) + 1)} in {art} in {yr}, "
                     f"with {x['pts']} points.", _hist_d(0.40, s, 0.015) + 0.5 * OBSCURE[L]))
    top6 = {x["team"] for x in s.table[:6]}
    for m in s.matches:
        if m.home in top6 and m.away in top6:
            key = f"scoreline|{L}|{yr}|{m.date}|{club_key(m.home)}|{club_key(m.away)}"
            ht = f", half-time {m.ht[0]}-{m.ht[1]}" if m.ht else ""
            qs.append(_q(seed, key, "scoreline", s, L,
                         f"{name(m.home)} v {name(m.away)}, {LEAGUES[L][0]}, {_day(m.date)}. What was the final score?",
                         f"{m.hg}-{m.ag}", _scores(seed, key, m.hg, m.ag),
                         f"{name(m.home)} {m.hg}-{m.ag} {name(m.away)}{ht}.", _hist_d(0.46, s, 0.03)))
    return [q for q in qs if q]


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _finished(m: Match, league: str, now: datetime) -> bool:
    return m.played and kickoff_utc(league, m.date, m.time) + SETTLE <= now


def current(seed: bytes, s: Season, today: date, now: datetime) -> list[Q]:
    """This season's questions, each fixed to a date so it stays true when asked a few days later."""
    L, art = s.league, ART[s.league]
    qs: list[Q] = []
    lo = (today - timedelta(days=8)).isoformat()
    for m in s.matches:
        if lo <= m.date < today.isoformat() and _finished(m, L, now):
            big = club_key(m.home) in POPULAR or club_key(m.away) in POPULAR
            hn, an = name(m.home), name(m.away)
            win = hn if m.hg > m.ag else an if m.ag > m.hg else "Draw"
            key = f"c_result|{L}|{s.season}|{m.date}|{club_key(m.home)}|{club_key(m.away)}"
            q = _q(seed, key, "c_result", s, L, f"{hn} v {an} in {art} on {_weekday(m.date)}. Who won?",
                   win, [x for x in (hn, "Draw", an) if x != win], f"{hn} {m.hg}-{m.ag} {an}.",
                   0.14 + 2 * OBSCURE[L] if big else 0.38 + OBSCURE[L])
            if q:   # home, draw, away in that order
                q.options, q.ordered = [hn, "Draw", an], True
                q.answer = q.options.index(win)
                qs.append(q)
    # the table after the last date on which every scheduled match had finished
    dates = sorted({m.date for m in s.matches if m.date < today.isoformat() and any(x.date == m.date for x in s.matches)})
    for d in reversed(dates):
        day_ms = [m for m in s.matches if m.date == d]
        if all(_finished(m, L, now) for m in day_ms):
            later = [m for m in s.matches if m.date > d and m.played]
            if not later:
                tab = table([m for m in s.matches if m.date <= d and m.played])
                if len(tab) > 4 and tab[0]["pts"] - tab[1]["pts"] >= 2:
                    ld = tab[0]
                    qs.append(_q(seed, f"c_leader|{L}|{s.season}|{d}", "c_leader", s, L,
                                 f"Which club was top of {art} after the matches of {_day(d)}?", name(ld["team"]),
                                 [name(x["team"]) for x in tab[1:4]],
                                 f"{name(ld['team'])} had {ld['pts']} points from {ld['p']} games, "
                                 f"{ld['pts'] - tab[1]['pts']} ahead of {name(tab[1]['team'])}.", 0.10 + 2 * OBSCURE[L]))
            break
    qs += _scorer_questions(seed, s, now)
    return [q for q in qs if q]


def _scorer_questions(seed: bytes, s: Season, now: datetime) -> list[Q]:
    p = SCORERS / f"{s.league}.csv"
    if not p.exists():
        return []
    df = pd.read_csv(p)
    if df.empty or "read_at" not in df:
        return []
    read = pd.to_datetime(df["read_at"].iloc[0], utc=True).to_pydatetime()
    L, art = s.league, ART[s.league]
    # the list must cover whole match dates: every match that had kicked off when it was read had finished
    kicked = [m for m in s.matches if kickoff_utc(L, m.date, m.time) <= read]
    if not kicked or any(not (m.played and kickoff_utc(L, m.date, m.time) + SETTLE <= read) for m in kicked):
        return []
    asof = max(m.date for m in kicked)
    df = df.sort_values(["goals", "player"], ascending=[False, True]).reset_index(drop=True)
    who = lambda r: f"{r.player} ({name(r.team if isinstance(r.team, str) else r.team_fd)})"
    out = []
    if len(df) >= 4 and df.goals[0] > df.goals[1]:
        top = df.iloc[0]
        out.append(_q(seed, f"c_top|{L}|{s.season}|{asof}", "c_top", s, L,
                      f"Who was {art}'s top scorer after the matches of {_day(asof)}?", top.player,
                      list(df.player[1:4]), f"{who(top)} had {top.goals} goals; {who(df.iloc[1])} had {df.goals[1]}.",
                      0.16 + 2 * OBSCURE[L], SRC_FD))
    clubs = [x["team"] for x in table([m for m in s.matches if m.played])[:10]]
    for i, row in enumerate(df.head(12).itertuples()):
        club = row.team if isinstance(row.team, str) else None
        if not club or club not in s.teams:
            continue
        wrong = [name(c) for c in clubs if c != club]
        _rng(seed, "club", L, row.player).shuffle(wrong)
        out.append(_q(seed, f"c_club|{L}|{s.season}|{row.player}", "c_club", s, L,
                      f"After the matches of {_day(asof)}, {row.player} had {row.goals} goals in {art} this season. "
                      f"Which club was he playing for?", name(club), wrong[:3],
                      f"{row.player} plays for {name(club)}.", 0.12 + 0.03 * i + 2 * OBSCURE[L], SRC_FD))
    pool = df.iloc[1:16].drop_duplicates("goals")
    if len(pool) >= 4:
        r = _rng(seed, "compare", L, asof)
        pick = pool.iloc[sorted(r.sample(range(len(pool)), 4))]
        best = pick.iloc[0]
        rest = "; ".join(f"{x.player} {x.goals}" for x in pick.iloc[1:].itertuples())
        out.append(_q(seed, f"c_compare|{L}|{s.season}|{asof}|{'|'.join(sorted(pick.player))}", "c_compare", s, L,
                      f"After the matches of {_day(asof)}, which of these players had scored the most goals in {art} this season?",
                      best.player, list(pick.player[1:]), f"{who(best)} had {best.goals}; {rest}.",
                      0.44 + OBSCURE[L], SRC_FD))
    return out


def pool(seed: bytes, today: date, now: datetime | None = None) -> list[Q]:
    now = now or datetime.now(timezone.utc)
    qs: list[Q] = []
    for s in seasons():
        if s.season == SEASON:
            qs += current(seed, s, today, now)
        else:
            qs += historical(seed, s)
    return list({q.key: q for q in qs}.values())


# --------------------------------------------------------------------------------------------- selection

def _parts(key: str) -> tuple[str, str, str]:
    k = key.split("|")
    return k[0], k[1] if len(k) > 1 else "", k[2] if len(k) > 2 else ""


def pick(seed: bytes, day: date, qs: list[Q], used: set[str], recent: dict[str, int],
         recent_seasons: set[tuple[str, str]]) -> list[Q]:
    """One question per tier for `day`. Avoids keys already asked, a kind asked in the last two days, a league
    and season asked in the last week, and repeating a kind or league within the day."""
    rng = _rng(seed, "day", day.isoformat())
    chosen: list[Q] = []
    for tier in (1, 2, 3):
        by_kind: dict[str, list[Q]] = defaultdict(list)
        for q in qs:
            if q.tier == tier and q.key not in used:
                by_kind[q.kind].append(q)
        if not by_kind:
            raise RuntimeError(f"no {tier=} questions left for {day}")
        kinds = sorted(by_kind)
        weights = []
        for k in kinds:
            w = KIND_W.get(k, 1.0)
            if any(c.kind == k for c in chosen):
                w *= 0.02
            if recent.get(k, 99) <= 2:
                w *= 0.2
            weights.append(w)
        kind = rng.choices(kinds, weights)[0]
        cands = by_kind[kind]
        cw = [(0.25 if any(c.league == q.league for c in chosen) else 1.0) *
              (0.2 if (q.league, q.season) in recent_seasons else 1.0) for q in cands]
        q = rng.choices(cands, cw)[0]
        chosen.append(q)
        used.add(q.key)
    return chosen


def plan(seed: bytes, today: date, existing: list[dict], days: int = DAYS_AHEAD,
         now: datetime | None = None) -> list[dict]:
    """Rows for every tier missing today and for the next `days` days. Existing rows for today or earlier are
    kept as they are (a question never changes once it can be played); later days are rebuilt from scratch."""
    qs = pool(seed, today, now)
    kept = [r for r in existing if date.fromisoformat(str(r["day"])[:10]) <= today]
    used = {r["key"] for r in kept}
    recent: dict[str, int] = {}
    recent_seasons: set[tuple[str, str]] = set()
    rows = []
    have_today = {int(r["tier"]) for r in kept if date.fromisoformat(str(r["day"])[:10]) == today}
    for i in range(0, days + 1):
        day = today + timedelta(days=i)
        recent.clear(); recent_seasons.clear()
        for r in kept + rows:
            ago = (day - date.fromisoformat(str(r["day"])[:10])).days
            if 0 < ago <= 7:
                kind, league, season = _parts(r["key"])
                recent[kind] = min(recent.get(kind, 99), ago)
                recent_seasons.add((league, season))
        if i == 0 and have_today == {1, 2, 3}:
            continue
        picked = pick(seed, day, qs, used, recent, recent_seasons)
        rows += [q.row(day, t) for t, q in zip((1, 2, 3), picked) if not (i == 0 and t in have_today)]
    return rows


# ------------------------------------------------------------------------------------------------ upload

def _api(fn: str, payload: dict) -> object:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    if not url or not key:
        raise SystemExit("trivia: SUPABASE_URL and SUPABASE_SECRET_KEY are not set; nothing uploaded.")
    headers = {"apikey": key, "Content-Type": "application/json", "Accept": "application/json"}
    if key.startswith("eyJ"):        # legacy service_role key (a JWT); new sb_secret_ keys go in apikey only
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(f"{url}/rest/v1/rpc/{fn}", data=json.dumps(payload).encode(), headers=headers,
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read().decode()
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:300]
        raise SystemExit(f"trivia: {fn} failed with HTTP {e.code}: {detail}") from None
    return json.loads(body) if body else None


def seed_from_env() -> bytes:
    secret = os.environ.get("TRIVIA_SEED") or os.environ.get("SUPABASE_SECRET_KEY") or "local-dev"
    return hashlib.sha256(b"zero-xg trivia|" + secret.encode()).digest()


def run(days: int = DAYS_AHEAD, dry: bool = False, show: bool = False) -> None:
    now = datetime.now(timezone.utc)
    today = now.astimezone(IST).date()
    seed = seed_from_env()
    existing = [] if dry else (_api("trivia_keys", {}) or [])
    rows = plan(seed, today, existing, days, now)
    qs = pool(seed, today, now)
    tiers = defaultdict(int)
    for q in qs:
        tiers[q.tier] += 1
    print(f"trivia: {len(qs)} questions available (easy {tiers[1]}, medium {tiers[2]}, hard {tiers[3]}); "
          f"{len(rows)} new rows for {today} to {today + timedelta(days=days)}")
    if show:
        if os.environ.get("CI"):
            raise SystemExit("trivia: --show is for local runs only; CI logs of a public repository are public.")
        for r in rows:
            print(f"\n{r['day']} tier {r['tier']} [{r['kind']}] {r['prompt']}")
            for i, o in enumerate(r["options"]):
                print(f"   {'*' if i == r['answer'] else ' '} {o}")
            print(f"   {r['note']}")
    if dry:
        return
    res = _api("trivia_put", {"rows": rows}) or {}
    print(f"trivia: uploaded; {res}")
