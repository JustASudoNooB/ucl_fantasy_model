"""Learned match model ("Trees"): gradient-boosted trees (LightGBM) that predict each side's goals from what
was known before kick-off, trained on every league season in the data, both divisions, all leagues pooled.

Inputs for each side, built only from that club's earlier matches:
    Elo rating (promoted and relegated clubs inherit the average rating of the clubs they replace),
    recent goals, shots, shots on target and corners for and against (exponentially weighted, recent
    matches count most), points per game, the same at this venue, rest days, matches played this season,
    whether the club came up this season; and the opponent's same numbers, home or away, and the league.
Output: expected goals for each side (Poisson objective), turned into a scoreline grid with the same
low-score correction as the statistical model, so every number the app shows can come from it.

Retrained by `elp learn` whenever any league has new results (after every matchday); the trained
boosters live in league/models/. Independent of the statistical model: it never sees its ratings.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict

import numpy as np
import pandas as pd
from scipy.stats import poisson

from .config import LEAGUES, ODDS, ROOT, SECOND, SECOND_DIV
from .data import load

ARCHIVE = ROOT / "data" / "archive"
MODELS = ROOT / "models"
HALF = 6.0                       # matches: half-life of the recent-form averages
ELO_K, ELO_HOME, ELO_START = 20.0, 60.0, 1500.0
RHO = -0.05                      # low-score correction for the grid (Dixon-Coles tau)
MAX_GOALS = 10
PARAMS = dict(objective="poisson", learning_rate=0.03, num_leaves=15, min_data_in_leaf=150,
              feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=7, deterministic=True,
              force_row_wise=True, num_threads=2)
ROUNDS = 800
STATS = [("hs", "as_"), ("hst", "ast"), ("hc", "ac")]
TIER = {c: 1 for c in LEAGUES} | {c: 2 for c in SECOND_DIV}
DIV = {v[1]: k for k, v in LEAGUES.items()} | {v: k for k, v in SECOND_DIV.items()}


# ------------------------------------------------------------------------------------------- match table

def _stats_2023() -> pd.DataFrame:
    """Shots and corners for the top flights since 2023-24 (football-data.co.uk files in data/odds)."""
    out = []
    for p in sorted(ODDS.glob("20*_*.csv")):
        d = pd.read_csv(p)
        if "id" not in d:
            continue
        cols = {"HS": "hs", "AS": "as_", "HST": "hst", "AST": "ast", "HC": "hc", "AC": "ac"}
        d = d.rename(columns=cols)
        out.append(d[["id"] + [c for c in cols.values() if c in d]])
    return pd.concat(out, ignore_index=True).drop_duplicates("id", keep="last") if out else pd.DataFrame(columns=["id"])


def table() -> pd.DataFrame:
    """Every match in the data, oldest first: league code, season, date, clubs, goals (NaN if not played)
    and match statistics where the source has them."""
    rows = []
    for p in sorted(ARCHIVE.glob("*_*.csv")):
        season, code = p.stem.split("_", 1)
        d = pd.read_csv(p)
        d = d.rename(columns={"FTHG": "hg", "FTAG": "ag", "HS": "hs", "AS": "as_", "HST": "hst", "AST": "ast",
                              "HC": "hc", "AC": "ac"})
        d["league"], d["season"] = code, season
        rows.append(d[[c for c in ["league", "season", "date", "home", "away", "hg", "ag", "hs", "as_", "hst", "ast",
                                   "hc", "ac"] if c in d]])
    cur = load()
    cur = cur.merge(_stats_2023(), on="id", how="left")
    cur["hg"], cur["ag"] = cur.hg.astype(float), cur.ag.astype(float)
    rows.append(cur[[c for c in ["league", "season", "date", "home", "away", "hg", "ag", "hs", "as_", "hst", "ast", "hc",
                                 "ac", "id"] if c in cur]])
    t = pd.concat(rows, ignore_index=True)
    if "id" not in t:
        t["id"] = None
    t["id"] = t["id"].fillna(t.league + "|" + t.date + "|" + t.home + "|" + t.away)
    t = t.drop_duplicates("id", keep="last")
    t = t[t.league.isin(TIER)].sort_values(["date", "league"]).reset_index(drop=True)
    for c in ["hs", "as_", "hst", "ast", "hc", "ac"]:
        if c not in t:
            t[c] = np.nan
    return t


# ---------------------------------------------------------------------------------------------- features

SIDE = ["elo", "gf", "ga", "sf", "sa", "tf", "ta", "cf", "ca", "pts", "vgf", "vga", "rest", "n", "up"]
FEATURES = ["h_" + f for f in SIDE] + ["a_" + f for f in SIDE] + ["elo_d", "tier", "lg"]


class _Club:
    __slots__ = ("elo", "ew", "w", "vew", "vw", "last", "season", "n", "up", "tier")

    def __init__(self, elo):
        self.elo, self.ew, self.w = elo, defaultdict(float), defaultdict(float)
        self.vew, self.vw = {True: defaultdict(float), False: defaultdict(float)}, {True: 0.0, False: 0.0}
        self.last, self.season, self.n, self.up, self.tier = None, None, 0, 0, None

    def mean(self, k):
        return self.ew[k] / self.w[k] if self.w[k] > 0 else np.nan

    def vmean(self, home, k):
        return self.vew[home][k] / self.vw[home] if self.vw[home] > 0 else np.nan


def _upd(club: _Club, home: bool, vals: dict):
    a = 0.5 ** (1 / HALF)
    for k, v in vals.items():
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        club.ew[k] = club.ew[k] * a + v
        club.w[k] = club.w[k] * a + 1
    vv = club.vew[home]
    for k in ("gf", "ga"):
        vv[k] = vv[k] * a + vals[k]
    club.vw[home] = club.vw[home] * a + 1


def features(t: pd.DataFrame) -> pd.DataFrame:
    """One row per match with both clubs' pre-match numbers. Played matches update the state after
    their row is written, so no row sees its own result."""
    clubs: dict[str, _Club] = {}
    members: dict[tuple, set] = defaultdict(set)          # (league, season) -> clubs
    for r in t[["league", "season", "home", "away"]].itertuples():
        members[(r.league, r.season)].update([r.home, r.away])
    seasons = sorted({s for _, s in members})
    prev = {s: seasons[i - 1] for i, s in enumerate(seasons) if i}
    started: set = set()
    out = []
    for r in t.itertuples():
        key = (r.league, r.season)
        if key not in started:                              # season start: newcomers inherit leavers' ratings
            started.add(key)
            before = members.get((r.league, prev.get(r.season)), set())
            now = members[key]
            leavers = [clubs[c].elo for c in before - now if c in clubs]
            base = float(np.mean(leavers)) if leavers else (ELO_START if TIER[r.league] == 1 else ELO_START - 150)
            for c in now - before:
                cl = clubs.get(c)
                if cl is None:
                    clubs[c] = cl = _Club(base)
                elif before:
                    cl.elo = base
                cl.up = int(bool(before) and cl.tier is not None and cl.tier > TIER[r.league])
            for c in now:
                if c in clubs:
                    if c in before:
                        clubs[c].up = 0
                    clubs[c].tier = TIER[r.league]
        h, a = clubs.setdefault(r.home, _Club(ELO_START)), clubs.setdefault(r.away, _Club(ELO_START))
        row = dict(id=r.id, league=r.league, season=r.season, date=r.date, home=r.home, away=r.away, hg=r.hg, ag=r.ag)
        for p, c, home in (("h_", h, True), ("a_", a, False)):
            if c.season != r.season:
                c.season, c.n = r.season, 0
            row.update({p + "elo": c.elo, p + "gf": c.mean("gf"), p + "ga": c.mean("ga"), p + "sf": c.mean("sf"),
                        p + "sa": c.mean("sa"), p + "tf": c.mean("tf"), p + "ta": c.mean("ta"), p + "cf": c.mean("cf"),
                        p + "ca": c.mean("ca"), p + "pts": c.mean("pts"), p + "vgf": c.vmean(home, "gf"),
                        p + "vga": c.vmean(home, "ga"), p + "n": c.n, p + "up": c.up,
                        p + "rest": min(30, (pd.Timestamp(r.date) - pd.Timestamp(c.last)).days) if c.last else 30})
        row["elo_d"] = h.elo + ELO_HOME - a.elo
        row["tier"] = TIER[r.league]
        row["lg"] = r.league.split(".")[0]
        out.append(row)
        if pd.isna(r.hg):
            continue
        hg, ag = float(r.hg), float(r.ag)
        e = 1 / (1 + 10 ** (-(h.elo + ELO_HOME - a.elo) / 400))
        s = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
        k = ELO_K * (1 + abs(hg - ag)) ** 0.5
        h.elo += k * (s - e)
        a.elo -= k * (s - e)
        for c, gf, ga, sf, sa, tf, ta, cf, ca, home in (
                (h, hg, ag, r.hs, r.as_, r.hst, r.ast, r.hc, r.ac, True),
                (a, ag, hg, r.as_, r.hs, r.ast, r.hst, r.ac, r.hc, False)):
            _upd(c, home, dict(gf=gf, ga=ga, sf=sf, sa=sa, tf=tf, ta=ta, cf=cf, ca=ca,
                               pts=3.0 if gf > ga else 1.0 if gf == ga else 0.0))
            c.last, c.n = r.date, c.n + 1
    f = pd.DataFrame(out)
    f["lg"] = f.lg.astype("category")
    return f


def _sides(f: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Two training rows per match, one per side: own numbers, opponent's numbers, home flag."""
    own = ["h_" + s for s in SIDE]
    opp = ["a_" + s for s in SIDE]
    names = ["o_" + s for s in SIDE] + ["x_" + s for s in SIDE]
    H = f[own + opp].to_numpy(dtype=float)
    A = f[opp + own].to_numpy(dtype=float)
    X = pd.DataFrame(np.vstack([H, A]), columns=names)
    X["home"] = np.r_[np.ones(len(f)), np.zeros(len(f))]
    X["elo_d"] = np.r_[f.elo_d.to_numpy(), -f.elo_d.to_numpy()]
    X["tier"] = np.r_[f.tier.to_numpy(), f.tier.to_numpy()]
    X["lg"] = pd.Categorical(np.r_[f.lg.astype(str).to_numpy(), f.lg.astype(str).to_numpy()], categories=sorted(set(f.lg.astype(str)) | {"en", "es", "de", "it", "fr"}))
    y = np.r_[f.hg.to_numpy(dtype=float), f.ag.to_numpy(dtype=float)]
    return X, y


# ------------------------------------------------------------------------------------- train and predict

def train(f: pd.DataFrame, rounds: int = ROUNDS):
    import lightgbm as lgb
    d = f[f.hg.notna()]
    X, y = _sides(d)
    return lgb.train(PARAMS, lgb.Dataset(X, y, categorical_feature=["lg"]), num_boost_round=rounds)


def rates(booster, f: pd.DataFrame) -> np.ndarray:
    """(n, 2) expected goals, home and away, for the rows of f."""
    X, _ = _sides(f)
    mu = booster.predict(X)
    n = len(f)
    return np.c_[mu[:n], mu[n:]]


def grid(lh: float, la: float, rho: float = RHO) -> np.ndarray:
    g = np.arange(MAX_GOALS + 1)
    m = np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))
    m[0, 0] *= max(1e-6, 1 - lh * la * rho)
    m[0, 1] *= max(1e-6, 1 + lh * rho)
    m[1, 0] *= max(1e-6, 1 + la * rho)
    m[1, 1] *= max(1e-6, 1 - rho)
    return m / m.sum()


# ----------------------------------------------------------------------------------------- saved models

def fingerprint(t: pd.DataFrame) -> dict[str, int]:
    """Finished matches per league: retraining is due when any count changes."""
    p = t[t.hg.notna()]
    return {k: int(v) for k, v in p.groupby("league").size().items()}


def save(booster, fp: dict, extra: dict | None = None):
    MODELS.mkdir(exist_ok=True)
    booster.save_model(str(MODELS / "trees.txt"))
    meta = dict(trained_on=fp, matches=int(sum(fp.values())), features=FEATURES, rounds=ROUNDS, half=HALF)
    meta.update(extra or {})
    (MODELS / "trees.json").write_text(json.dumps(meta, indent=1))


def load_booster():
    import lightgbm as lgb
    p = MODELS / "trees.txt"
    return lgb.Booster(model_file=str(p)) if p.exists() else None


def meta() -> dict:
    p = MODELS / "trees.json"
    return json.loads(p.read_text()) if p.exists() else {}


def digest(path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:10] if path.exists() else ""
