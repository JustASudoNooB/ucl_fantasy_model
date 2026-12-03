"""The four forecasts a viewer can choose between, and how they stay current.

    stat      the Dixon-Coles team model (elp.model), refitted on every run
    trees     the learned model (elp.learn), retrained whenever a league has new results
    market    bookmakers' average odds, margin removed (scorelines borrowed from the statistical grid)
    combined  a weighted blend of the three (log-linear pool of home/draw/away), with weights fitted on
              every past forecast none of the models had seen when it was made; refitted with the trees.
              Without odds for a match it uses the weights fitted for the two models alone.

Out-of-sample record (models/oos.csv): one row per finished top-flight match since 2024-25 with each
model's forecast as it would have been made before kick-off (statistical: refitted the Monday before;
trees: the booster in use before that match was added to training; market: pre-match odds). It is
built once by `elp learn --rebuild` (trees retrained monthly) and extended by every `elp learn`.
"""
from __future__ import annotations

import json
from datetime import timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from . import learn, model
from .config import LEAGUES, ODDS, SEASON
from .data import load

MODELS = learn.MODELS
OOS = MODELS / "oos.csv"
WEIGHTS = MODELS / "combined.json"
KEYS = ("stat", "trees", "market")
NAMES = {"combined": "Combined", "stat": "Statistical", "trees": "Trees", "market": "Bookmakers"}
FROM_SEASON = "2024-25"
PRE = (("B365H", "B365D", "B365A"), ("AvgH", "AvgD", "AvgA"), ("PSH", "PSD", "PSA"))   # later = sharper, wins


def hda(g: np.ndarray) -> np.ndarray:
    return np.array([np.tril(g, -1).sum(), np.trace(g), np.triu(g, 1).sum()])


def reweight(g: np.ndarray, p) -> np.ndarray:
    """The grid with its home-win, draw and away-win regions scaled to total p (shape kept)."""
    g = g / g.sum()
    cur = hda(g)
    lo, dg, up = np.tril(np.ones_like(g), -1), np.eye(len(g)), np.triu(np.ones_like(g), 1)
    out = g * (lo * p[0] / max(cur[0], 1e-12) + dg * p[1] / max(cur[1], 1e-12) + up * p[2] / max(cur[2], 1e-12))
    return out / out.sum()


def pool(ps: dict, w: dict) -> np.ndarray:
    lp = sum(w[k] * np.log(np.clip(np.asarray(ps[k], float), 1e-9, 1)) for k in w if ps.get(k) is not None and w[k] > 0)
    if isinstance(lp, int):                                      # no weight on any available model
        return np.asarray(ps["stat"], float)
    p = np.exp(lp)
    return p / p.sum()


def pool_grid(grids: dict, w: dict) -> np.ndarray:
    lg = sum(w[k] * np.log(np.clip(grids[k], 1e-12, 1)) for k in w if grids.get(k) is not None and w[k] > 0)
    if isinstance(lg, int):
        return grids["stat"]
    g = np.exp(lg - lg.max())
    return g / g.sum()


# ------------------------------------------------------------------------------------------------ odds

def pre_match_odds() -> dict[str, np.ndarray]:
    """match id -> pre-match implied probabilities (not closing prices: those come after a forecast)."""
    out = {}
    for p in ODDS.glob("20*_*.csv"):
        df = pd.read_csv(p)
        if "id" not in df:
            continue
        for cols in PRE:
            if not set(cols) <= set(df.columns):
                continue
            ok = df.dropna(subset=list(cols))
            for mid, h, d, a in zip(ok.id, ok[cols[0]], ok[cols[1]], ok[cols[2]]):
                if min(h, d, a) > 1:
                    q = np.array([1 / h, 1 / d, 1 / a])
                    out[mid] = q / q.sum()
    return out


def ledger_market() -> dict[str, np.ndarray]:
    from . import ledger
    out = {}
    for r in ledger.read():
        if r["source"] == "market" and r.get("p_home"):
            out[r["id"]] = np.array([float(r["p_home"]), float(r["p_draw"]), float(r["p_away"])])
    return out


# ------------------------------------------------------------------------------------ out-of-sample record

COLS = ["id", "league", "season", "date", "o"] + [f"{k}_{x}" for k in KEYS for x in "hda"]


def _monday(d: str) -> str:
    t = pd.Timestamp(d)
    return str((t - timedelta(days=t.weekday())).date())


def _stat_rows(df: pd.DataFrame, todo: pd.DataFrame) -> dict[str, np.ndarray]:
    out = {}
    todo = todo.assign(wk=[_monday(d) for d in todo.date])
    for (lg, season, wk), g in todo.groupby(["league", "season", "wk"]):
        f = model.fit(lg, df, wk, model.promoted_clubs(df, lg, season))
        for r in g.itertuples():
            out[r.id] = hda(f.scores(r.home, r.away))
    return out


def read_oos() -> pd.DataFrame:
    return pd.read_csv(OOS) if OOS.exists() else pd.DataFrame(columns=COLS)


def _write(rows: list[dict], old: pd.DataFrame | None = None) -> pd.DataFrame:
    new = pd.DataFrame(rows, columns=COLS)
    d = new if old is None or old.empty else pd.concat([old, new], ignore_index=True)
    d = d.drop_duplicates("id", keep="first").sort_values(["date", "league"])
    MODELS.mkdir(exist_ok=True)
    d.round(5).to_csv(OOS, index=False)
    return d


def _row(r, ps: dict) -> dict:
    o = "H" if r.hg > r.ag else "D" if r.hg == r.ag else "A"
    out = dict(id=r.id, league=r.league, season=r.season, date=r.date, o=o)
    for k in KEYS:
        p = ps.get(k)
        for i, x in enumerate("hda"):
            out[f"{k}_{x}"] = None if p is None else float(p[i])
    return out


def rebuild() -> str:
    """Whole record from FROM_SEASON: trees retrained at the start of every month on earlier matches."""
    t = learn.table()
    f = learn.features(t)
    df = load()
    odds = pre_match_odds() | ledger_market()
    test = f[f.league.isin(LEAGUES) & (f.season >= FROM_SEASON) & f.hg.notna()].copy()
    test["month"] = test.date.str[:7]
    trees = {}
    for m, g in test.groupby("month"):
        b = learn.train(f[f.date < m + "-01"])
        for mid, (lh, la) in zip(g.id, learn.rates(b, g)):
            trees[mid] = hda(learn.grid(lh, la))
    stat = _stat_rows(df, test)
    rows = [_row(r, dict(stat=stat.get(r.id), trees=trees.get(r.id), market=odds.get(r.id))) for r in test.itertuples()]
    d = _write(rows)
    return f"out-of-sample record rebuilt: {len(d)} matches"


def extend(f: pd.DataFrame, df: pd.DataFrame) -> int:
    """Add finished matches the record lacks. Their tree forecasts come from a booster trained only on
    matches before the earliest of them, so each is still a forecast made without its result."""
    old = read_oos()
    have = set(old.id)
    todo = f[f.league.isin(LEAGUES) & (f.season >= FROM_SEASON) & f.hg.notna() & ~f.id.isin(have)]
    odds = pre_match_odds() | ledger_market()
    if not old.empty:                                           # odds that arrived after the row was written
        miss = old.market_h.isna() & old.id.isin(odds.keys())
        for i in old.index[miss]:
            old.loc[i, ["market_h", "market_d", "market_a"]] = odds[old.at[i, "id"]]
    if todo.empty:
        if not old.empty:
            _write([], old)
        return 0
    b = learn.train(f[f.date < todo.date.min()])
    stat = _stat_rows(df, todo)
    tr = {mid: hda(learn.grid(lh, la)) for mid, (lh, la) in zip(todo.id, learn.rates(b, todo))}
    rows = [_row(r, dict(stat=stat.get(r.id), trees=tr.get(r.id), market=odds.get(r.id))) for r in todo.itertuples()]
    _write(rows, old)
    return len(rows)


# --------------------------------------------------------------------------------------------- weights

def _p(d: pd.DataFrame, k: str) -> np.ndarray:
    return d[[f"{k}_h", f"{k}_d", f"{k}_a"]].to_numpy(float)


def fit_weights(d: pd.DataFrame | None = None) -> dict:
    """Weights minimising log loss over the out-of-sample record, with and without the market."""
    d = read_oos() if d is None else d
    y = d.o.map({"H": 0, "D": 1, "A": 2}).to_numpy()
    out = {}
    for name, keys in (("with_market", KEYS), ("without_market", ("stat", "trees"))):
        ok = np.all([~np.isnan(_p(d, k)).any(1) for k in keys], axis=0)
        P = [np.log(np.clip(_p(d, k)[ok], 1e-9, 1)) for k in keys]
        yy = y[ok]

        def nll(w):
            lp = sum(wi * p for wi, p in zip(w, P))
            lp = lp - lp.max(1, keepdims=True)
            q = np.exp(lp)
            q /= q.sum(1, keepdims=True)
            return -np.mean(np.log(q[np.arange(len(yy)), yy]))

        r = minimize(nll, np.full(len(keys), 1 / len(keys)), bounds=[(0, 2)] * len(keys), method="L-BFGS-B")
        out[name] = dict(weights={k: round(float(w), 4) for k, w in zip(keys, r.x)}, n=int(ok.sum()),
                         logloss=round(float(r.fun), 4))
    MODELS.mkdir(exist_ok=True)
    WEIGHTS.write_text(json.dumps(out, indent=1))
    return out


def weights() -> dict:
    if WEIGHTS.exists():
        return json.loads(WEIGHTS.read_text())
    return {"with_market": {"weights": {"stat": 0.0, "trees": 0.0, "market": 1.0}},
            "without_market": {"weights": {"stat": 0.5, "trees": 0.5}}}


def record() -> dict:
    """Each model's out-of-sample scores by season (shown in the app beside the live record)."""
    d = read_oos()
    if d.empty:
        return {}
    w = weights()
    y = d.o.map({"H": 0, "D": 1, "A": 2}).to_numpy()
    ps = {k: _p(d, k) for k in KEYS}
    comb = []
    for i in range(len(d)):
        row = {k: (None if np.isnan(ps[k][i]).any() else ps[k][i]) for k in KEYS}
        ww = w["with_market"]["weights"] if row["market"] is not None else w["without_market"]["weights"]
        comb.append(pool(row, ww))
    ps["combined"] = np.array(comb)
    out = {}
    for k, P in ps.items():
        ok = ~np.isnan(P).any(1)
        for season in sorted(set(d.season)) + ["all"]:
            m = ok & ((d.season == season).to_numpy() if season != "all" else True)
            if not m.any():
                continue
            p, yy = P[m], y[m]
            cum = np.cumsum(p, 1)[:, :2]
            yc = np.cumsum(np.eye(3)[yy], 1)[:, :2]
            out.setdefault(k, {})[season] = dict(n=int(m.sum()), hit=round(float((p.argmax(1) == yy).mean()), 4),
                                                rps=round(float(0.5 * ((cum - yc) ** 2).sum(1).mean()), 4),
                                                logloss=round(float(-np.log(np.clip(p[np.arange(len(yy)), yy], 1e-9, 1)).mean()), 4))
    return out


# --------------------------------------------------------------------------------------------- running

def learn_run(force: bool = False) -> str:
    """After every matchday (any league with new results): extend the out-of-sample record, refit the
    combined weights and retrain the trees on everything. The trained booster is not committed
    (models/trees.txt is rebuilt in seconds); trees.json records what it was trained on."""
    t = learn.table()
    fp = learn.fingerprint(t)
    changed = force or learn.meta().get("trained_on") != fp or not OOS.exists()
    f = learn.features(t)
    msg = "models up to date (no new results)"
    if changed:
        msg = rebuild() if not OOS.exists() else f"out-of-sample record +{extend(f, load())}"
        fit_weights()
    if changed or not (MODELS / "trees.txt").exists():
        learn.save(learn.train(f), fp, dict(weights=weights()))
    if not changed:
        return msg
    wm = weights()["with_market"]["weights"]
    wo = weights()["without_market"]["weights"]
    return (f"{msg}; trees retrained on {int(f.hg.notna().sum())} matches; combined weights with odds "
            + ", ".join(f"{k} {v:.2f}" for k, v in wm.items()) + "; without odds "
            + ", ".join(f"{k} {v:.2f}" for k, v in wo.items()))


class Forecaster:
    """Every model's scoreline grid for coming matches."""

    def __init__(self, df: pd.DataFrame, fits: dict, market: dict):
        self.fits, self.market = fits, market
        self.booster = learn.load_booster()
        f = None
        if self.booster is None:                                 # local runs: train once in memory
            f = learn.features(learn.table())
            self.booster = learn.train(f)
        self.w = weights()
        self.rates = {}
        if self.booster is not None:
            f = learn.features(learn.table()) if f is None else f
            up = f[f.hg.isna() & f.league.isin(LEAGUES)]
            if len(up):
                self.rates = dict(zip(up.id, map(tuple, learn.rates(self.booster, up))))

    def grids(self, league: str, mid: str, home: str, away: str) -> dict[str, np.ndarray | None]:
        st = self.fits[league].scores(home, away)
        st = st / st.sum()
        g = {"stat": st, "trees": None, "market": None}
        if mid in self.rates:
            g["trees"] = learn.grid(*self.rates[mid])
        q = self.market.get(mid)
        if q is not None:
            g["market"] = reweight(st, q)
        ps = {k: (hda(v) if v is not None else None) for k, v in g.items()}
        w = self.w["with_market"]["weights"] if q is not None else self.w["without_market"]["weights"]
        w = {k: v for k, v in w.items() if ps.get(k) is not None}
        g["combined"] = reweight(pool_grid(g, w), pool(ps, w))
        return g


def summary(g: np.ndarray, n: int = 7) -> dict:
    s = model.summarise(g)
    return dict(p=[round(s["p_home"], 4), round(s["p_draw"], 4), round(s["p_away"], 4)],
                xg=[round(s["xg_home"], 2), round(s["xg_away"], 2)], over=round(s["p_over25"], 4),
                btts=round(s["p_btts"], 4), top=s["top_score"], pick=model.pick_score(g[:n, :n].tolist()),
                grid=np.round(g[:n, :n], 4).tolist())
