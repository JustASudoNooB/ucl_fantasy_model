"""Goalscorer forecasts: each likely scorer's chance to score in every league match, saved before kick-off
in ledger/scorers.csv (append-only, like the match ledger) and graded after the round.

A player's expected goals in a match = P(he plays) x his share of his club's goals while he plays x his
club's expected goals in that match (taken from the frozen match forecast).
- P(plays) = his league appearances / his club's league matches this season, capped at 0.95. The free
  data has no line-ups or injuries, so this is a season-long rate.
- share = his goals / his club's goals in the matches he played (appearances x club goals per match),
  pulled toward a typical share for his position with the weight of PRIOR_GOALS club goals.
- P(scores at least once) = 1 - exp(-expected goals).
The comparison (baseline) uses his season scoring rate alone: 1 - exp(-goals / club matches), which
ignores the opponent and home advantage.

Grading uses the scorer lists themselves: every sync keeps the players whose goals or appearances changed
(data/scorers/history/), so goals in a match = goals after it - goals before it, once his appearance
count shows the match. Football data provided by the Football-Data.org API (top 100 scorers a league:
a player with no goal yet is not listed and counts under "anyone else").

The weights are starting values, not tuned: there are no past seasons of scorer lists on the free plan,
so this model is graded live from 2 December 2026.
"""
from __future__ import annotations

import csv
import math
from datetime import datetime, timedelta, timezone

import pandas as pd

from . import __version__, ledger, scorers
from .config import LEAGUES, ROOT, SEASON
from .data import kickoff_utc, load, played_by_fixture, result_id

LEDGER = ROOT / "ledger" / "scorers.csv"
HISTORY = ROOT / "data" / "scorers" / "history"
GRADES = ROOT / "reports" / "scorer_grades.csv"
FIELDS = ["id", "league", "season", "date", "time", "home", "away", "team", "player", "position",
          "goals_before", "played_before", "club_played", "p_play", "share", "xg", "p_score", "p_base",
          "made_at", "version"]
PRIOR_GOALS = 10.0                              # weight of the position prior, in club goals
PRIOR_SHARE = {"FWD": 0.20, "MID": 0.08, "DEF": 0.035, "GK": 0.0}
MAX_PLAY = 0.95
MIN_XG = 0.02                                   # players below this are left to "anyone else"
CAP = 0.95                                      # listed players take at most 95% of a club's goals (own goals, others)
SETTLE = timedelta(hours=3)                     # a match counts as finished this long after kick-off
LATEST_KO = "21:00"                              # local: the latest usual kick-off, for fixtures without a time


def pos_group(position) -> str:
    p = str(position or "").lower()
    if "keep" in p:
        return "GK"
    if "def" in p or "back" in p:
        return "DEF"
    if "off" in p or "forw" in p or "wing" in p or "strik" in p:
        return "FWD"
    return "MID"


def club_stats(df: pd.DataFrame, league: str, before: datetime | None = None) -> dict[str, tuple[int, int]]:
    """Club -> (league matches played, goals scored) this season, from results before `before`."""
    s = df[(df.league == league) & (df.season == SEASON) & df.hg.notna()]
    if before is not None:
        s = s[[kickoff_utc(r.league, r.date, r.time) < before for r in s.itertuples()]]
    out: dict[str, list[int]] = {}
    for r in s.itertuples():
        for team, gf in ((r.home, int(r.hg)), (r.away, int(r.ag))):
            v = out.setdefault(team, [0, 0])
            v[0] += 1
            v[1] += gf
    return {k: (v[0], v[1]) for k, v in out.items()}


_FPL: dict = {}


def fpl_live(df: pd.DataFrame | None = None):
    """The Premier League FPL scorer model (elp.fpl), built once per run; None without FPL data."""
    if "live" not in _FPL:
        from . import fpl
        live = None
        try:
            d = load() if df is None else df
            ours = sorted(set(d[(d.league == "en.1") & (d.season == SEASON)].home))
            live = fpl.Live(ours, scorers.load("en.1").dropna(subset=["team"]))
            live = live if live.ok else None
        except Exception as e:  # noqa: BLE001
            print(f"fpl scorer model unavailable: {type(e).__name__}: {e}")
        _FPL["live"] = live
    return _FPL["live"]


def forecast(league: str, home: str, away: str, xg_home: float, xg_away: float,
             sc: pd.DataFrame, clubs: dict[str, tuple[int, int]], date: str | None = None) -> list[dict]:
    """Scorer forecasts for one match from the clubs' expected goals. Premier League: the FPL model
    (every registered player, availability flags applied) when its data is present; otherwise, and in the
    other leagues, the current scorer list."""
    if league == "en.1" and date is not None:
        live = fpl_live()
        if live is not None:
            rows = live.forecast(home, away, date, xg_home, xg_away)
            if rows:
                return rows
    out = []
    for team, lam in ((home, xg_home), (away, xg_away)):
        played_c, gf_c = clubs.get(team, (0, 0))
        if played_c == 0 or lam is None or not lam > 0:
            continue
        per_match = max(gf_c / played_c, 0.3)
        rows = []
        for r in sc[sc.team == team].itertuples():
            g, a = int(r.goals or 0), int(r.played or 0)
            if a <= 0:
                continue
            grp = pos_group(r.position)
            share = (g + PRIOR_SHARE[grp] * PRIOR_GOALS) / (a * per_match + PRIOR_GOALS)
            p_play = min(MAX_PLAY, a / played_c)
            rows.append(dict(team=team, player=r.player, position=grp, goals_before=g, played_before=a,
                             club_played=played_c, p_play=p_play, share=share, xg=p_play * share * lam,
                             p_base=1 - math.exp(-g / played_c)))
        tot = sum(x["xg"] for x in rows)
        scale = min(1.0, CAP * lam / tot) if tot > 0 else 1.0
        for x in rows:
            x["xg"] *= scale
            x["p_score"] = 1 - math.exp(-x["xg"])
            if x["xg"] >= MIN_XG:
                out.append(x)
    return sorted(out, key=lambda x: -x["xg"])


def read() -> list[dict]:
    if not LEDGER.exists():
        return []
    with open(LEDGER, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _append(rows: list[dict]) -> int:
    have = {(r["id"], r["player"]) for r in read()}
    new = [r for r in rows if (r["id"], r["player"]) not in have]
    if not new:
        return 0
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    first = not LEDGER.exists()
    with open(LEDGER, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if first:
            w.writeheader()
        for r in new:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    return len(new)


def freeze(df: pd.DataFrame | None = None) -> str:
    """Save scorer forecasts for every match in the match ledger that has not kicked off and has none
    yet. The clubs' expected goals come from the frozen match forecast, so both records agree."""
    df = load() if df is None else df
    now = ledger.now()
    done = {r["id"] for r in read()}
    todo = [r for r in ledger.read() if r["source"] == "model" and r["id"] not in done
            and kickoff_utc(r["league"], r["date"], r["time"]) > now]
    if not todo:
        return "scorers: nothing new to freeze"
    made = now.isoformat(timespec="seconds")
    rows = []
    cache: dict[str, tuple[pd.DataFrame, dict]] = {}
    for m in todo:
        lg = m["league"]
        if lg not in cache:
            cache[lg] = (scorers.load(lg).dropna(subset=["team"]), club_stats(df, lg, now))
        sc, clubs = cache[lg]
        for x in forecast(lg, m["home"], m["away"], float(m["xg_home"]), float(m["xg_away"]), sc, clubs, m["date"]):
            rows.append(dict(x, id=m["id"], league=lg, season=m["season"], date=m["date"], time=m["time"],
                             home=m["home"], away=m["away"], made_at=made, version=__version__))
    n = _append(rows)
    return f"scorers: {len(todo)} matches, {n} player forecasts saved"


# ---------------------------------------------------------------------------- grading

def _history(code: str) -> pd.DataFrame:
    p = HISTORY / f"{code}.csv"
    if not p.exists():
        return pd.DataFrame(columns=["read_at", "player", "team", "goals", "played"])
    h = pd.read_csv(p)
    h["t"] = pd.to_datetime(h.read_at, utc=True)
    return h.sort_values("t")


def _reads(code: str) -> list[datetime]:
    p = HISTORY / "reads.csv"
    if not p.exists():
        return []
    r = pd.read_csv(p)
    return sorted(pd.to_datetime(r[r.code == code].read_at, utc=True).dt.to_pydatetime())


def _club_count(club: pd.DataFrame, t: datetime) -> int:
    """Appearances of the club's most-used listed player in the latest read up to t."""
    d = club[club.t <= t]
    if d.empty:
        return -1
    last = d[d.t == d.t.max()]
    return int(last.played.max())


def _club_matches(df: pd.DataFrame, lg: str, team: str, date: str) -> int:
    """League matches the club has played this season up to and including date."""
    d = df[(df.league == lg) & (df.season == SEASON) & df.hg.notna() & (df.date <= date)]
    return int(((d.home == team) | (d.away == team)).sum())


def _value(h: pd.DataFrame, player: str, team: str, t: datetime):
    d = h[(h.player == player) & (h.team == team) & (h.t <= t)]
    if d.empty:
        return None
    last = d.iloc[-1]
    return int(last.goals), int(last.played)


def grade() -> pd.DataFrame:
    """Goals in each forecast match, from the scorer-list history: the first read after the match whose
    appearance counts for the club show it. Rows stay ungraded until then."""
    rows = read()
    if not rows:
        return pd.DataFrame()
    df = load()
    fx = played_by_fixture(df)
    now = ledger.now()
    out = []
    hist, reads = {}, {}
    by_match: dict[str, list[dict]] = {}
    for r in rows:
        by_match.setdefault(r["id"], []).append(r)
    for mid, rs in by_match.items():
        lg = rs[0]["league"]
        rid = result_id(mid, fx)
        if rid is None:
            continue
        date = rid.split("|", 2)[1]                            # the day it was played, if the match moved
        t0 = rs[0]["time"] if isinstance(rs[0]["time"], str) and ":" in rs[0]["time"] else None
        # without a kick-off time, wait for the day's last slot: the lists add an appearance at kick-off and
        # the goals later, so a read during the match would count him as played without his goals
        ko = kickoff_utc(lg, date, t0 or LATEST_KO)
        if now < ko + SETTLE:
            continue
        if lg not in hist:
            hist[lg], reads[lg] = _history(lg), _reads(lg)
        h = hist[lg]
        cands = [t for t in reads[lg] if t >= ko + SETTLE]
        for team in {r["team"] for r in rs}:
            if lg == "en.1":                                   # Premier League: FPL's per-match minutes and goals
                live = fpl_live(df)
                fr = live.results(team, date) if live is not None else None
                if fr is not None:
                    for r in (x for x in rs if x["team"] == team):
                        v = fr.get(r["player"])
                        if v is None:
                            continue
                        out.append(dict(id=mid, league=lg, date=date, week=week_of(ko), team=team, player=r["player"],
                                        p_score=float(r["p_score"]), p_base=float(r["p_base"]), xg=float(r["xg"]),
                                        played=v[0], goals=v[1] if v[0] else 0, scored=int(v[0] == 1 and v[1] > 0)))
                    continue
            club = h[h.team == team]
            # The list can lag a matchday. Grade only when it shows the club exactly one match further on
            # than at kick-off, and that match is this one: the club's most-used player has as many
            # appearances as the club has played league matches (from the results), before and after.
            n_club = _club_matches(df, lg, team, date)
            if _club_count(club, ko) != n_club - 1:
                continue
            after = next((t for t in cands if _club_count(club, t) == n_club), None)
            if after is None:
                continue
            for r in (x for x in rs if x["team"] == team):
                b, a = _value(club, r["player"], team, ko), _value(club, r["player"], team, after)
                if b is None:
                    b = (int(r["goals_before"]), int(r["played_before"]))
                if a is None:
                    continue
                dp, dg = a[1] - b[1], a[0] - b[0]
                if dp < 0 or dp > 1 or dg < 0:
                    continue                                  # unclear: two matches between reads, or a correction
                out.append(dict(id=mid, league=lg, date=date, week=week_of(ko), team=team, player=r["player"],
                                p_score=float(r["p_score"]), p_base=float(r["p_base"]), xg=float(r["xg"]),
                                played=dp, goals=dg if dp else 0, scored=int(dp == 1 and dg > 0)))
    g = pd.DataFrame(out)
    if not g.empty:
        GRADES.parent.mkdir(exist_ok=True)
        g.to_csv(GRADES, index=False)
    return g


def summary(g: pd.DataFrame | None = None) -> dict:
    g = grade() if g is None else g
    if g is None or g.empty:
        return {}
    brier = float(((g.p_score - g.scored) ** 2).mean())
    base = float(((g.p_base - g.scored) ** 2).mean())
    bands = []
    edges = [0, .1, .2, .3, .4, .5, 1.0]
    for lo, hi in zip(edges, edges[1:]):
        d = g[(g.p_score >= lo) & (g.p_score < hi)]
        if len(d):
            bands.append(dict(band=f"{round(lo * 100)}-{round(hi * 100)}%", n=int(len(d)),
                              predicted=round(float(d.p_score.mean()), 3), observed=round(float(d.scored.mean()), 3)))
    return dict(n=int(len(g)), matches=int(g.id.nunique()), brier=round(brier, 4), brier_base=round(base, 4),
                scored=int(g.scored.sum()), expected=round(float(g.p_score.sum()), 1), calibration=bands)


def week_of(t: datetime) -> str:
    """Football weeks run Tuesday to Monday, so a weekend round and its Monday game stay together and a
    midweek round joins the weekend after it. Returned as the Tuesday's date."""
    t = t.astimezone(timezone.utc)
    start = (t - timedelta(days=(t.weekday() - 1) % 7)).date()
    return start.isoformat()


def history_append(code: str, df: pd.DataFrame, read_at: str) -> int:
    """Keep the players whose goals or appearances changed since the last read (all of them on the
    first read), and log the read, so goals per match can be worked out later."""
    HISTORY.mkdir(parents=True, exist_ok=True)
    p = HISTORY / f"{code}.csv"
    cols = ["read_at", "player", "team", "goals", "assists", "penalties", "played"]
    cur = df.dropna(subset=["team"])[["player", "team", "goals", "assists", "penalties", "played"]].copy()
    if p.exists():
        old = pd.read_csv(p)
        last = old.sort_values("read_at").groupby(["player", "team"]).tail(1).set_index(["player", "team"])
        keep = []
        for r in cur.itertuples(index=False):
            k = (r.player, r.team)
            if k not in last.index or int(last.loc[k, "goals"]) != int(r.goals) or int(last.loc[k, "played"]) != int(r.played):
                keep.append(r._asdict())
        new = pd.DataFrame(keep, columns=cur.columns)
    else:
        new = cur
    if len(new):
        new.insert(0, "read_at", read_at)
        new[cols].to_csv(p, mode="a", header=not p.exists(), index=False)
    log = HISTORY / "reads.csv"
    with open(log, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(["code", "read_at"])
        w.writerow([code, read_at])
    return len(new)
