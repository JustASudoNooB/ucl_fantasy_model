"""Premier League scorer model from Fantasy Premier League data.

Data: every registered player in every league match since 2022-23 (when FPL began recording starts and
expected goals): the public archive at github.com/vaastav/Fantasy-Premier-League (MIT licence) for past
game weeks, and the official FPL API (fantasy.premierleague.com/api, no key) for the latest game weeks
and each player's availability flag (injured, suspended, doubtful with a percentage). Fetched on GitHub
Actions by `elp fpl-sync` into data/fpl/ (trimmed columns only).

Model: gradient-boosted trees (LightGBM, binary) for the chance a player scores at least once, from what
was known before kick-off: position, how often he has started and how many minutes he has played lately,
his expected goals and goals per 90 minutes (recent matches count most), his share of his club's
expected goals, the club's and the opponent's expected goals for the match, home or away, rest days.
For training, a club's expected goals in a match come from its recent FPL expected goals for and the
opponent's against; for live forecasts the statistical match model's goal rates take their place (same
scale: goals per match). Availability flags are applied after: out (injured, suspended, unavailable) = 0,
doubtful = the FPL percentage times the forecast.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict

import numpy as np
import pandas as pd

from .config import ROOT

DIR = ROOT / "data" / "fpl"
RAW = DIR / "raw"
SEASONS = ["2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
CURRENT = "2026-27"
ARCHIVE = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data/{season}/{file}"
API = "https://fantasy.premierleague.com/api/"
KEEP = ["element", "name", "position", "team", "fixture", "kickoff_time", "minutes", "starts", "goals_scored",
        "expected_goals", "opponent_team", "was_home", "GW"]
HL_START, HL_ATT, HL_TEAM = 5.0, 19.0, 10.0      # half-lives in matches (the UCL engine's, ufe/ml/data.py)
HOME, AWAY = 1.08, 0.93
POS = {"GK": 0, "DEF": 1, "MID": 2, "FWD": 3, "AM": 2}
FEATURES = ["pos", "start_rate", "min_rate", "started_last", "xg90", "g90", "log_n90", "xg_share",
            "lam_for", "lam_against", "home", "rest", "games"]
PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=15, min_data_in_leaf=200, feature_fraction=0.8,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=7, deterministic=True,
              force_row_wise=True, num_threads=2)
ROUNDS = 500
OUT_STATUS = {"i", "s", "u", "n"}                   # injured, suspended, unavailable, not available


# -------------------------------------------------------------------------------------------- fetching

def sync() -> str:
    """Archive seasons (trimmed) and the live API: latest game weeks, fixtures, players and their flags."""
    import httpx
    DIR.mkdir(parents=True, exist_ok=True)
    msgs = []
    for s in SEASONS:
        out = DIR / f"{s}.csv"
        if out.exists() and s != CURRENT:
            continue
        r = httpx.get(ARCHIVE.format(season=s, file="gws/merged_gw.csv"), timeout=60)
        t = httpx.get(ARCHIVE.format(season=s, file="teams.csv"), timeout=60)
        if r.status_code != 200 or t.status_code != 200:
            msgs.append(f"{s}:{r.status_code}")
            continue
        import io
        g = pd.read_csv(io.StringIO(r.text))
        teams = pd.read_csv(io.StringIO(t.text))
        g["opponent"] = g.opponent_team.map(dict(zip(teams.id, teams.name)))
        g[[c for c in KEEP if c in g] + ["opponent"]].to_csv(out, index=False)
        msgs.append(f"{s}:{len(g)}")
    try:
        msgs.append(_live(httpx))
    except Exception as e:  # noqa: BLE001
        msgs.append(f"live failed: {type(e).__name__}")
    return "fpl: " + ", ".join(msgs)


def _live(httpx) -> str:
    """Game weeks the archive lacks this season (event/{gw}/live), the fixture list and the players."""
    h = {"User-Agent": "zero-xg (personal, non-commercial)"}
    boot = httpx.get(API + "bootstrap-static/", headers=h, timeout=60).json()
    fx = httpx.get(API + "fixtures/", headers=h, timeout=60).json()
    teams = {t["id"]: t["name"] for t in boot["teams"]}
    pos = {e["id"]: e["singular_name_short"] for e in boot["element_types"]}
    players = pd.DataFrame([dict(element=p["id"], name=f'{p["first_name"]} {p["second_name"]}'.strip(), web=p["web_name"],
                                 team=teams.get(p["team"]), position=pos.get(p["element_type"]), status=p.get("status"),
                                 chance=p.get("chance_of_playing_next_round"), news=p.get("news") or "")
                            for p in boot["elements"]])
    players.to_csv(DIR / "players.csv", index=False)
    fixtures = pd.DataFrame([dict(fixture=f["id"], gw=f.get("event"), kickoff_time=f.get("kickoff_time"),
                                  home=teams.get(f["team_h"]), away=teams.get(f["team_a"]), finished=bool(f.get("finished")),
                                  hg=f.get("team_h_score"), ag=f.get("team_a_score")) for f in fx])
    fixtures.to_csv(DIR / "fixtures.csv", index=False)
    arch = DIR / f"{CURRENT}.csv"
    have = int(pd.read_csv(arch).GW.max()) if arch.exists() else 0
    done = [e["id"] for e in boot["events"] if e.get("finished") and e["id"] > have]
    rows = []
    fxi = fixtures.set_index("fixture")
    pl = players.set_index("element")
    for gw in done:
        live = httpx.get(API + f"event/{gw}/live/", headers=h, timeout=60).json()
        for el in live.get("elements", []):
            st = el.get("stats", {})
            for ex in el.get("explain", []) or [{"fixture": None}]:
                fid = ex.get("fixture")
                if fid not in fxi.index or el["id"] not in pl.index:
                    continue
                f, p = fxi.loc[fid], pl.loc[el["id"]]
                home = p.team == f.home
                n = max(1, len(el.get("explain", [])))          # double game weeks: split evenly (rare)
                rows.append(dict(element=el["id"], name=p["name"], position=p.position, team=p.team, fixture=fid,
                                 kickoff_time=f.kickoff_time, minutes=st.get("minutes", 0) / n, starts=st.get("starts", 0) / n,
                                 goals_scored=st.get("goals_scored", 0) / n, expected_goals=float(st.get("expected_goals") or 0) / n,
                                 opponent_team=None, was_home=home, GW=gw, opponent=f.away if home else f.home))
    pd.DataFrame(rows).to_csv(DIR / f"{CURRENT}_live.csv", index=False)
    return f"live game weeks {done[0] if done else '-'}-{done[-1] if done else '-'} ({len(rows)} rows), {len(players)} players"


# ----------------------------------------------------------------------------------------- the table

def table() -> pd.DataFrame:
    """Player-match rows, oldest first. Uses data/fpl/*.csv, or the raw archive files when present."""
    parts = []
    for s in SEASONS:
        p = DIR / f"{s}.csv"
        if p.exists():
            d = pd.read_csv(p)
        elif (RAW / f"{s}_merged_gw.csv").exists():
            d = pd.read_csv(RAW / f"{s}_merged_gw.csv")
            t = pd.read_csv(RAW / f"{s}_teams.csv")
            d["opponent"] = d.opponent_team.map(dict(zip(t.id, t.name)))
            d = d[[c for c in KEEP if c in d] + ["opponent"]]
        else:
            continue
        d["season"] = s
        parts.append(d)
        lv = DIR / f"{s}_live.csv"
        if s == CURRENT and lv.exists():
            x = pd.read_csv(lv)
            if len(x):
                x["season"] = s
                parts.append(x[x.GW > d.GW.max()])
    t = pd.concat(parts, ignore_index=True)
    t["date"] = t.kickoff_time.str[:10]
    t["was_home"] = t.was_home.astype(str).str.lower().isin(["true", "1"])
    t["position"] = t.position.replace({"AM": "MID"})
    return t.sort_values(["kickoff_time", "fixture", "element"]).reset_index(drop=True)


def _alpha(hl: float) -> float:
    return 0.5 ** (1 / hl)


def features(t: pd.DataFrame) -> pd.DataFrame:
    """Pre-match features for every row of t (each row sees only earlier matches). f.attrs["prow"] gives
    the same features for a coming match from the state after all of t."""
    a_s, a_a, a_t = _alpha(HL_START), _alpha(HL_ATT), _alpha(HL_TEAM)
    pl = defaultdict(lambda: dict(s=0.0, sw=0.0, m=0.0, xg=0.0, g=0.0, n90=0.0, last=0, games=0, date=None, season=None))
    tm = defaultdict(lambda: dict(xf=0.0, xa=0.0, w=0.0))
    out = []

    def team_lam(team, opp, home):
        a, b = tm[team], tm[opp]
        xf = a["xf"] / a["w"] if a["w"] else 1.35
        xa = b["xa"] / b["w"] if b["w"] else 1.35
        return math.sqrt(max(xf, .05) * max(xa, .05)) * (HOME if home else AWAY)

    def prow(e, team, opp, home, date, lam_for=None, lam_against=None):
        s = pl[e]
        lf = team_lam(team, opp, home) if lam_for is None else lam_for
        la = team_lam(opp, team, not home) if lam_against is None else lam_against
        a = tm[team]
        txg = max(0.3, a["xf"] / a["w"]) if a["w"] else 1.35
        xg90 = s["xg"] / s["n90"] if s["n90"] > 0 else np.nan
        return dict(start_rate=s["s"] / s["sw"] if s["sw"] else np.nan, min_rate=s["m"] / s["sw"] if s["sw"] else np.nan,
                    started_last=s["last"], xg90=xg90, g90=s["g"] / s["n90"] if s["n90"] > 0 else np.nan,
                    log_n90=math.log1p(s["n90"]), xg_share=xg90 / txg if xg90 == xg90 else np.nan,
                    lam_for=lf, lam_against=la, home=float(home), games=s["games"],
                    rest=min(30, (pd.Timestamp(date) - pd.Timestamp(s["date"])).days) if s["date"] else 30)

    for fid, g in t.groupby(["season", "fixture"], sort=False):
        # one fixture at a time: rows first (pre-match state), then update players and both clubs
        for r in g.itertuples():
            row = dict(idx=r.Index, pos=POS.get(r.position, 2), **prow(r.element, r.team, r.opponent, r.was_home, r.date))
            out.append(row)
        sides = {}
        for r in g.itertuples():
            s = pl[r.element]
            if s["season"] != r.season:
                s["season"], s["games"] = r.season, 0
            st = float(r.starts or 0) if r.starts == r.starts else float((r.minutes or 0) >= 60)
            s["s"] = s["s"] * a_s + st
            s["m"] = s["m"] * a_s + min(1.0, (r.minutes or 0) / 90)
            s["sw"] = s["sw"] * a_s + 1
            mins = (r.minutes or 0) / 90
            s["xg"] = s["xg"] * a_a + (r.expected_goals or 0)
            s["g"] = s["g"] * a_a + (r.goals_scored or 0)
            s["n90"] = s["n90"] * a_a + mins
            s["last"] = int(st > 0)
            s["games"] += 1
            s["date"] = r.date
            d = sides.setdefault(r.team, dict(opp=r.opponent, xg=0.0))
            d["xg"] += r.expected_goals or 0
        for team, d in sides.items():
            opp_xg = sides.get(d["opp"], {}).get("xg")
            if opp_xg is None:
                continue
            x = tm[team]
            x["xf"] = x["xf"] * a_t + d["xg"]
            x["xa"] = x["xa"] * a_t + opp_xg
            x["w"] = x["w"] * a_t + 1
    f = pd.DataFrame(out).set_index("idx").sort_index()
    f = t.join(f)
    f["scored"] = (f.goals_scored.fillna(0) >= 1).astype(int)
    f.attrs["prow"] = prow                     # pre-match features from the state after every row of t
    return f


def train(f: pd.DataFrame, rounds: int = ROUNDS):
    import lightgbm as lgb
    d = f[f.games.notna()]
    return lgb.train(PARAMS, lgb.Dataset(d[FEATURES].astype(float), d.scored), num_boost_round=rounds)


def predict(b, f: pd.DataFrame) -> np.ndarray:
    return b.predict(f[FEATURES].astype(float))


def baseline(f: pd.DataFrame) -> np.ndarray:
    """The current scorer formula on the same data, for comparison: P(plays) x share x club goals,
    with season-to-date appearances and goals (elp.players)."""
    from .players import MAX_PLAY, PRIOR_GOALS, PRIOR_SHARE
    out = np.zeros(len(f))
    names = {0: "GK", 1: "DEF", 2: "MID", 3: "FWD"}
    key = f.season + "|" + f.team
    stats = defaultdict(lambda: [0, 0.0])            # club: matches, goals
    pstats = defaultdict(lambda: [0, 0.0])           # player-season: appearances, goals
    for fid, g in f.groupby(["season", "fixture"], sort=False):
        for i, r in zip(g.index, g.itertuples()):
            cm, cg = stats[r.season + "|" + r.team]
            pa, pg = pstats[(r.season, r.element)]
            if cm == 0:
                out[f.index.get_loc(i)] = np.nan
                continue
            p_play = min(MAX_PLAY, pa / cm)
            club_while = pa * max(cg / cm, 0.3)
            prior = PRIOR_SHARE.get(names.get(r.pos, "MID"), 0.08)
            share = (pg + prior * PRIOR_GOALS) / (club_while + PRIOR_GOALS) if club_while + PRIOR_GOALS > 0 else prior
            xg = p_play * share * r.lam_for
            out[f.index.get_loc(i)] = 1 - math.exp(-xg)
        for team, gg in g.groupby("team"):
            k = gg.season.iloc[0] + "|" + team
            stats[k][0] += 1
            stats[k][1] += gg.goals_scored.fillna(0).sum()
        for r in g.itertuples():
            if (r.minutes or 0) > 0:
                pstats[(r.season, r.element)][0] += 1
                pstats[(r.season, r.element)][1] += r.goals_scored or 0
    return out


# ------------------------------------------------------------------------------------- live forecasts

def display(name: str, web: str) -> str:
    """'Bukayo Saka' from first+second name and FPL's short name; 'Gabriel' stays 'Gabriel'."""
    first = str(name).split()[0] if isinstance(name, str) and name.strip() else ""
    web = str(web or "").strip()
    if len(web) > 2 and web[1] == "." and web[0].isupper():          # "B.Fernandes" -> "Fernandes"
        web = web[2:].strip()
    if not first or not web or web.lower().startswith(first.lower()) or " " in web:
        return web or str(name)
    return f"{first} {web}"


class Live:
    """Premier League scorer forecasts from the FPL model, with availability flags applied."""

    def __init__(self, ours: list[str], fd: pd.DataFrame | None = None):
        self.ok = False
        pp = DIR / "players.csv"
        if not pp.exists():
            return
        from rapidfuzz import fuzz
        from .names import name_map
        self.t = table()
        self.f = features(self.t)
        self.prow = self.f.attrs["prow"]
        self.b = train(self.f)
        P = pd.read_csv(pp)
        self.tmap = name_map(sorted(set(P.team.dropna())), ours)            # FPL club -> ours
        self.rev = {v: k for k, v in self.tmap.items()}
        cur = self.t[self.t.season == CURRENT]
        played = cur[cur.minutes > 0]
        self.goals = played.groupby("element").goals_scored.sum().to_dict()
        self.apps = played.groupby("element").size().to_dict()
        self.club_n = cur.groupby("team").fixture.nunique().to_dict()
        names = {}
        for r in P.itertuples():
            nm = display(r.name, r.web)
            club = self.tmap.get(r.team)
            if fd is not None and club is not None:                    # football-data's spelling when it is him
                cands = fd[fd.team == club]
                best, sc = None, 0
                for x in cands.player:
                    v = max(fuzz.token_set_ratio(x, r.name), fuzz.token_set_ratio(x, nm))
                    if v > sc:
                        best, sc = x, v
                if best is not None and sc >= 88:
                    nm = best
            names[r.element] = nm
        P["display"] = P.element.map(names)
        self.P = P
        self.ok = True

    def forecast(self, home: str, away: str, date: str, lam_h: float, lam_a: float) -> list[dict]:
        if not self.ok or home not in self.rev or away not in self.rev:
            return []
        out = []
        for team, opp, is_home, lf, la in ((home, away, True, lam_h, lam_a), (away, home, False, lam_a, lam_h)):
            ft, fo = self.rev[team], self.rev[opp]
            sq = self.P[self.P.team == ft]
            rows, keep = [], []
            for r in sq.itertuples():
                if r.status in OUT_STATUS and not (isinstance(r.chance, (int, float)) and r.chance == r.chance and r.chance > 0):
                    continue
                x = dict(pos=POS.get(r.position, 2), **self.prow(r.element, ft, fo, is_home, date, lf, la))
                rows.append(x)
                keep.append(r)
            if not rows:
                continue
            p = predict(self.b, pd.DataFrame(rows))
            n = self.club_n.get(ft, 0)
            for r, x, pr in zip(keep, rows, p):
                ch = r.chance if isinstance(r.chance, (int, float)) and r.chance == r.chance else None
                if r.status == "d" and ch is not None:
                    pr *= ch / 100
                xg = -math.log(max(1e-9, 1 - pr))
                if xg < 0.02:
                    continue
                g, a = int(self.goals.get(r.element, 0)), int(self.apps.get(r.element, 0))
                pg = {0: "GK", 1: "DEF", 2: "MID", 3: "FWD"}[x["pos"]]
                out.append(dict(team=team, player=r.display, position=pg, goals_before=g, played_before=a, club_played=n,
                                p_play=round(float(x["start_rate"]), 4) if x["start_rate"] == x["start_rate"] else 0.0,
                                share=xg / lf if lf else 0.0, xg=xg, p_score=float(pr),
                                p_base=1 - math.exp(-g / n) if n else 0.0,
                                flag=(r.news if r.status != "a" and isinstance(r.news, str) else "")))
        return sorted(out, key=lambda x: -x["xg"])

    def results(self, team: str, date: str) -> dict[str, tuple[int, int]] | None:
        """display name -> (played 0/1, goals) for this club's match on that date, once FPL has it."""
        if not self.ok or team not in self.rev:
            return None
        d = pd.Timestamp(date)
        m = self.t[(self.t.season == CURRENT) & (self.t.team == self.rev[team])]
        m = m[(pd.to_datetime(m.date) - d).abs() <= pd.Timedelta(days=1)]
        if m.empty:
            return None
        nm = dict(zip(self.P.element, self.P.display))
        return {nm.get(r.element, r.name): (int((r.minutes or 0) > 0), int(r.goals_scored or 0)) for r in m.itertuples()}
