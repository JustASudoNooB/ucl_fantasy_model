"""End-to-end engine: data -> team model -> fixture probabilities -> player rates -> joint
simulation -> optimisation. Every step reads overrides from data/processed when present:

  odds_md{N}.csv        bookmaker 1X2 (+ over 2.5) prices -> market-implied goal rates, blended in
  availability.csv      news / injury layer: player id, p_available, reason, source, updated
  lineups_md{N}.csv     confirmed (or predicted) line-ups: player id, role (start | bench | out)
  players_feed.csv      official UCL Fantasy player list (replaces the bundled demo pool)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from .config import ROOT, rules, settings, team_lookup
from .evaluate import grade
from .ingest import fpl as fpl_mod
from .ingest import team_news
from .ingest.openfootball import add_current_ucl, load_matches
from .models import player_rates
from .models.scoreline import blend_lambdas, implied_lambdas, match_probs, remove_margin, rescale_total
from .models.simulate import SimResult, simulate_matchday, summarise_players
from .models.team_ratings import TeamModel, fit, fit_kwargs
from .models.tournament import simulate_league_phase
from .models.player_rates import slug
from .timeutil import IST, day_index, kickoff_dt

SEED = ROOT / "data" / "seed"
PROC = ROOT / "data" / "processed"


def load_fixtures() -> pd.DataFrame:
    synced = PROC / "fixtures.csv"
    f = pd.read_csv(synced if synced.exists() else SEED / "fixtures_2026_27.csv")
    f["kickoff_cet"] = f["kickoff_cet"].fillna("21:00").replace("", "21:00")
    f["fixture_id"] = [f"MD{m}-{h}-{a}" for m, h, a in zip(f.md, f.home, f.away)]
    return f


def base_pool() -> pd.DataFrame:
    """Players with published prices: the bundled list plus extra verified prices."""
    p = pd.read_csv(SEED / "players_2026_27.csv")
    extra = SEED / "prices_extra_2026_27.csv"
    if extra.exists():
        p = pd.concat([p, pd.read_csv(extra)], ignore_index=True)
    p["price_status"] = "verified"
    p["note"] = p["note"].fillna("") if "note" in p else ""
    p["id"] = [f"{t}-{slug(n)}" for t, n in zip(p.team, p.name)]
    return p.drop_duplicates(subset=["id"])


OFFICIAL = SEED / "official_squads_2026_27.csv"
# official availability flags -> start-probability multipliers when no fresher team news exists.
# UEFA's own flags in the game feed, refreshed on every sync: status I (injured), D (doubtful),
# S (suspended), NIS (not in the squad list) and the note "Unlikely to start next game".
# Checked on MD4 with the copy saved before its deadline (33 clubs): 0 of 85 injured started (one
# came off the bench), 1 of 121 not-in-squad, 0 of 3 suspended, 8 of 25 doubtful (32%; unflagged 41%).
# Multipliers on the start and substitute probabilities are in settings.yaml (availability).
STATUS_WORD = {"I": "Injured", "D": "Doubtful", "S": "Suspended", "NIS": "Not in squad"}


def legacy_pool() -> pd.DataFrame:
    """Article prices plus players added from team news (before the full price list existed)."""
    p = base_pool()
    added = SEED / "players_added_2026_27.csv"
    if added.exists():
        a = pd.read_csv(added)
        a["note"] = a["note"].fillna("")
        a["id"] = [f"{t}-{slug(n)}" for t, n in zip(a.team, a.name)]
        p = pd.concat([p, a[~a.id.isin(p.id)]], ignore_index=True)
    return p


def load_pool() -> pd.DataFrame:
    """Every player the game lists, with official prices.

    1. data/seed/official_squads_2026_27.csv (every club page of the game's price list,
       reconciled with the article pool by scripts/import_official_squads.py), plus the article
       players that page did not show (kept with their article price or flagged 'unknown'),
       or the article pool alone when that file is missing;
    2. then data/processed/players_feed.csv (the game's own feed, `ufe sync --feed`) laid over it
       when it looks complete; a partial or malformed feed is ignored with a printed note."""
    return _overlay_feed(_official_pool())


FEED_MIN_PLAYERS, FEED_MIN_TEAMS = 300, 30


def _read_feed() -> pd.DataFrame | None:
    """The synced game feed, or None when it is missing or does not look like the full player list
    (a partial or wrong-matchday response must never replace the pool)."""
    feed = PROC / "players_feed.csv"
    if not feed.exists():
        return None
    try:
        f = pd.read_csv(feed)
    except Exception as e:                                   # empty or truncated file
        print(f"players_feed.csv ignored: {e}")
        return None
    need = {"name", "team", "pos", "price"}
    if not need <= set(f.columns) or len(f) < FEED_MIN_PLAYERS or f.team.nunique() < FEED_MIN_TEAMS:
        print(f"players_feed.csv ignored: {len(f)} rows, {f.team.nunique() if 'team' in f else 0} clubs, "
              f"columns {sorted(f.columns)}")
        return None
    return f[f.price.notna() & f.team.notna() & f.name.notna()]


def _initial_surname(a: str, b: str) -> float:
    """90 when two spellings share the surname and the first initial ("J. Bellingham" / "Jude
    Bellingham"), or one is the surname alone and it is the other's surname; else 0."""
    from .names import norm
    x, y = norm(a).replace(".", " ").split(), norm(b).replace(".", " ").split()
    if not x or not y or x[-1] != y[-1] or len(x[-1]) < 3:
        return 0.0
    if len(x) == 1 or len(y) == 1:
        return 90.0
    return 90.0 if x[0][0] == y[0][0] else 0.0


STATUS_OVERRIDES = SEED / "status_overrides.csv"


def _live_overrides() -> pd.DataFrame:
    if not STATUS_OVERRIDES.exists():
        return pd.DataFrame(columns=["id", "status", "source", "as_of", "until"])
    o = pd.read_csv(STATUS_OVERRIDES, dtype=str).fillna("")
    return o[o.until >= pd.Timestamp.now(tz="Asia/Kolkata").strftime("%Y-%m-%d")]


def _status_overrides(pool: pd.DataFrame) -> pd.DataFrame:
    """Flags read from the Fantasy app itself (screenshots), for when the public feed lags it.
    On 8 Dec 2026 the feed still showed Olise "Unlikely to start" and Upamecano unflagged while
    the app showed the reverse. Each row holds until its `until` date (inclusive)."""
    if not STATUS_OVERRIDES.exists():
        return pool
    for r in _live_overrides().itertuples():
        pool.loc[pool.id == r.id, "status"] = r.status
    return pool


def _overlay_feed(pool: pd.DataFrame) -> pd.DataFrame:
    """Official feed prices, positions, ownership and status laid over the pool by club + name,
    keeping the pool's player ids (every model, news file and manager file keys on them).
    Feed players the pool lacks are added with ids built the same way."""
    f = _read_feed()
    if f is None:
        return pool
    pool = pool.copy()
    ids, near = _feed_ids(pool, f)
    f = f.assign(id=[ids.get(i) for i in f.index])
    hit = f[f.id.notna()].drop_duplicates("id").set_index("id")
    on = pool.id.isin(hit.index)
    pool.loc[on, "price"] = pool.loc[on, "id"].map(hit.price).values
    pool.loc[on, "pos"] = pool.loc[on, "id"].map(hit.pos).values
    if "selected" in hit:
        pool.loc[on, "own_pct"] = pd.to_numeric(pool.loc[on, "id"].map(hit.selected), errors="coerce").values
    if "points" in hit:
        pool.loc[on, "pts_to_date"] = pd.to_numeric(pool.loc[on, "id"].map(hit.points), errors="coerce").values
    pool.loc[on, "price_status"] = "verified"
    pool.loc[on, "source"] = "ucl_feed"
    if "status" in hit:                               # UEFA's current flag replaces any older status
        st = hit.status.fillna("").astype(str).str.strip().map(lambda x: STATUS_WORD.get(x, "Available" if x == "" else x))
        if "trained" in hit:
            st = st.where(~(hit.trained.fillna("").astype(str).str.startswith("Unlikely") & (st == "Available")), "Unlikely to start")
        pool.loc[on, "status"] = pool.loc[on, "id"].map(st).values
    pool = _status_overrides(pool)
    new = f[f.id.isna() & ~f.index.isin(near)].copy()
    if len(new):
        new["id"] = [f"{t}-{slug(n)}" for t, n in zip(new.team, new.name)]
        if "points" in new:
            new["pts_to_date"] = pd.to_numeric(new.points, errors="coerce")
        new = new[~new.id.isin(pool.id)].assign(price_status="verified", source="ucl_feed", note="")
        pool = pd.concat([pool, new[[c for c in pool.columns if c in new.columns]]], ignore_index=True)
    return pool.drop_duplicates(subset=["id"]).reset_index(drop=True)


def _feed_ids(pool: pd.DataFrame, f: pd.DataFrame) -> tuple[dict, set]:
    """Feed row index -> pool id by club + name (ambiguous near-misses returned separately)."""
    ids, near = {}, set()
    short = f["short"] if "short" in f else f["name"]
    for t, grp in pool.groupby("team"):
        cand = list(zip(grp.id, grp.name))
        for i in f.index[f.team == t]:
            names = {str(f.at[i, "name"]), str(short[i])}
            full = str(f.at[i, "name"])
            sc = [(max(max(team_news._score(n, str(c[1])) for n in names), _initial_surname(full, str(c[1]))), c[0])
                  for c in cand]
            if sum(_initial_surname(full, str(c[1])) > 0 for c in cand) > 1:   # two players share it
                sc = [(max(team_news._score(n, str(c[1])) for n in names), c[0]) for c in cand]
            s, best = max(sc, default=(0, None))
            if s >= 86:
                ids[i] = best
            elif s >= 70:
                near.add(i)                      # probably a pool player under another spelling
    return ids, near


def feed_points(pool: pd.DataFrame, path: Path) -> pd.Series:
    """Season fantasy points per pool id from a saved copy of the game feed (players_feed.csv or
    feed_pre_md{N}.csv). Feed players the pool lacks keep the id the overlay gives them."""
    f = pd.read_csv(path)
    if "points" not in f:
        return pd.Series(dtype=float)
    f = f[f.team.notna() & f.name.notna()]
    ids, _ = _feed_ids(pool, f)
    pid = [ids.get(i) or f"{t}-{slug(n)}" for i, t, n in zip(f.index, f.team, f.name)]
    return pd.Series(pd.to_numeric(f.points, errors="coerce").to_numpy(), index=pid).groupby(level=0).max()


def _official_pool() -> pd.DataFrame:
    p = legacy_pool()
    if not OFFICIAL.exists():
        return p
    o = pd.read_csv(OFFICIAL)
    o = o[o.price.notna()].copy()
    legacy = p.drop_duplicates("id").set_index("id")
    moved = o["moved_from"] if "moved_from" in o else pd.Series(index=o.index, dtype=object)
    o["note"] = [legacy.note.get(m if isinstance(m, str) else i, "") for i, m in zip(o.id, moved)]
    o["note"] = o["note"].fillna("")
    o["price_status"] = "official"
    keep = p[~p.id.isin(o.id) & ~p.id.isin(moved.dropna())]
    cols = ["id", "name", "team", "pos", "price", "source", "as_of", "note", "price_status", "status", "own_pct",
            "pts_to_date", "start_pct", "g90", "a90", "sot90", "kp90", "mins_sample"]
    o = o[[c for c in cols if c in o]]
    out = pd.concat([o, keep], ignore_index=True)
    out["status"] = out["status"].fillna("") if "status" in out else ""
    return out.drop_duplicates(subset=["id"]).reset_index(drop=True)


@dataclass
class Engine:
    as_of: str = "2026-10-13"
    n_sims: int | None = None
    seed: int | None = None
    _sims: dict = field(default_factory=dict)
    _news: dict = field(default_factory=dict)
    _xi: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- data + models
    @cached_property
    def cfg(self) -> dict:
        return settings().raw

    @cached_property
    def fixtures(self) -> pd.DataFrame:
        return load_fixtures()

    @cached_property
    def matches(self) -> pd.DataFrame:
        return add_current_ucl(load_matches(), self.fixtures)

    @cached_property
    def team_model(self) -> TeamModel:
        return fit(self.matches, as_of=self.as_of, **fit_kwargs(self.cfg["team_model"]))

    @cached_property
    def fpl(self) -> fpl_mod.FPLData:
        return fpl_mod.load()

    @cached_property
    def pool(self) -> pd.DataFrame:
        return load_pool()

    @cached_property
    def domestic_gpm(self) -> dict[str, float]:
        """Each UCL club's expected goals per domestic league match (team model vs its league
        rivals, home and away averaged): the denominator for per-90 goal shares."""
        m, tm = self.matches, self.team_model
        cups = {"cl", "el", "conf", "ucl_current"}
        out = {}
        for t in team_lookup():
            rows = m[((m.home_id == t) | (m.away_id == t)) & ~m.comp.isin(cups)]
            if rows.empty:
                continue
            latest = rows.season.max()
            comp = rows[rows.season == latest].comp.mode().iloc[0]
            lg = m[(m.comp == comp) & (m.season == latest)]
            rivals = (set(lg.home_id) | set(lg.away_id)) - {t}
            grp = tm.groups.get(t, "EUR")
            lam = [(tm.lambdas(t, r, comp_group=grp)[0] + tm.lambdas(r, t, comp_group=grp)[1]) / 2
                   for r in rivals if r in tm.index]
            if lam:
                out[t] = float(np.mean(lam))
        return out

    @cached_property
    def player_tables(self) -> tuple[pd.DataFrame, dict]:
        strength = {t: self.team_model.rating(t) for t in team_lookup()}
        use_form = bool((self.cfg.get("player_form") or {}).get("enabled", True))
        players, others = player_rates.build(self.pool, self.fpl, team_strength=strength, team_gpm=self.domestic_gpm,
                                             use_current_form=use_form, ucl_obs=self.ucl_obs())
        extra = [c for c in ("status", "own_pct", "pts_to_date", "start_pct", "g90", "a90") if c in self.pool]
        players["avail"] = 1.0                 # availability multiplier (UEFA's flags are applied per matchday
        if extra:                              # in xi_players), kept for _xi_update
            players = players.merge(self.pool[["id"] + extra], on="id", how="left")
        av = PROC / "availability.csv"
        if av.exists():
            a = pd.read_csv(av).set_index("id")
            m = players.id.isin(a.index)
            pa = players.loc[m, "id"].map(a.p_available).clip(0, 1)
            players.loc[m, "p_start"] = players.loc[m, "p_start"] * pa
            players.loc[m, "p_sub"] = players.loc[m, "p_sub"] * pa
            players.loc[m, "avail"] = players.loc[m, "avail"] * pa
        return players, others

    @property
    def players(self) -> pd.DataFrame:
        return self.player_tables[0]

    @property
    def others(self) -> dict:
        return self.player_tables[1]

    # ---------------------------------------------------------------- fixtures with probabilities
    def fixture_table(self, md: int) -> pd.DataFrame:
        return self._lineup_adjust(md, self._base_fixture_table(md)).reset_index(drop=True)

    def _base_fixture_table(self, md: int) -> pd.DataFrame:
        """Goal rates from the team model and the market, before any line-up adjustment."""
        f = self.fixtures[self.fixtures.md == md].copy()
        di = day_index(f.date.tolist())
        f["day"] = f.date.map(di)
        f["kickoff_ist"] = [kickoff_dt(d, k).astimezone(IST).strftime("%a %d %b %H:%M")
                            for d, k in zip(f.date, f.kickoff_cet)]
        odds = self._odds(md)
        lam, src = [], []
        w = self.cfg["market"]["blend_weight"]
        for r in f.itertuples():
            model = self.team_model.lambdas(r.home, r.away)
            market = None
            if odds is not None and r.fixture_id in odds.index:
                o = odds.loc[r.fixture_id]
                ph, pdr, pa = remove_margin([o.home_odds, o.draw_odds, o.away_odds], self.cfg["market"]["margin_method"])
                p_over, line = None, 2.5
                if pd.notna(o.get("total_line", np.nan)) and pd.notna(o.get("over_odds", np.nan)) and pd.notna(o.get("under_odds", np.nan)):
                    p_over = float(remove_margin([o.over_odds, o.under_odds], "proportional")[0])
                    line = float(o.total_line)
                elif "over25_odds" in o and pd.notna(o.get("over25_odds")) and pd.notna(o.get("under25_odds")):
                    p_over = float(remove_margin([o.over25_odds, o.under25_odds], "proportional")[0])
                market = implied_lambdas(ph, pdr, pa, p_over, rho=self.team_model.rho, line=line)
                if p_over is None:
                    # 1X2 prices pin the supremacy but hardly the total: keep the model's total.
                    # MD3: 1X2-implied totals came to 57.7 goals (actual 74, model 70.6).
                    market = rescale_total(market, model[0] + model[1])
            lam.append(blend_lambdas(model, market, w))
            src.append("model+market" if market else "model")
        f["lh"], f["la"] = zip(*lam) if lam else ([], [])
        f["rho"] = self.team_model.rho
        f["lambda_source"] = src
        k = float(self.cfg["team_model"].get("predictive_sd_scale", 1.0))
        sds = [self.team_model.log_sd(r.home, r.away, k) for r in f.itertuples()]
        shrink = [(1 - w) if s_ == "model+market" else 1.0 for s_ in src]     # market prices carry their own
        f["sh"] = [a * c for (a, _), c in zip(sds, shrink)] if sds else []
        f["sa"] = [b * c for (_, b), c in zip(sds, shrink)] if sds else []
        return f.reset_index(drop=True)

    def _odds(self, md: int) -> pd.DataFrame | None:
        from .ingest.frozen import frozen_mode, pre_path
        p = PROC / f"odds_md{md}.csv"
        if frozen_mode() and pre_path(p).exists():    # backtests: the prices known at the deadline
            p = pre_path(p)
        return pd.read_csv(p).set_index("fixture_id") if p.exists() else None

    def _lineup_adjust(self, md: int, f: pd.DataFrame) -> pd.DataFrame:
        """Scale each side's goal rate by who is expected to play (team news / confirmed XIs).

        Attacking weight per player w = xG share + 0.6 * xA share. The change in expected weight on
        the pitch, dS = sum((p_start_prior - p_start_now) * w), lowers the rate by `strength_adjust`
        per unit (replacements recover the rest), clipped to `strength_clip`. Without news the
        prior and current tables are identical and nothing changes."""
        cfg = self.cfg.get("news") or {}
        k = float(cfg.get("strength_adjust", 0.5))
        lo, hi = cfg.get("strength_clip", [0.88, 1.06])
        # baseline: the XI-history table without news, so only news and confirmed XIs move the
        # rates (the team ratings already come from the matches those XIs played). It gets the same
        # eleven-starters normalisation as the current table, or that step alone would move the rates.
        base = self._normalise_starts(self.xi_players(md))
        prior = base.set_index("id")
        now = self.players_for(md).set_index("id")
        o0, o1 = self._others_given(base), self.others_for(md)
        w = prior.xg_share.fillna(0) + 0.6 * prior.xa_share.fillna(0)
        s0 = (prior.p_start * w).groupby(prior.team).sum()
        s1 = (now.p_start.reindex(prior.index).fillna(prior.p_start) * w).groupby(prior.team).sum()
        ph = lambda o, t: float(o.get(t, {}).get("others_xg", 0.0)) + 0.6 * float(o.get(t, {}).get("others_xa", 0.0))
        mult = {}
        for t in s0.index:
            S0, S1 = float(s0[t]) + ph(o0, t), float(s1[t]) + ph(o1, t)
            mult[t] = float(np.clip(1 - k * (S0 - S1) / max(S0, 1e-6), lo, hi))
        mult = pd.Series(mult)
        f = f.copy()
        f["att_mult_home"] = [float(mult.get(t, 1.0)) for t in f.home]
        f["att_mult_away"] = [float(mult.get(t, 1.0)) for t in f.away]
        f["lh"] = f.lh * f.att_mult_home
        f["la"] = f.la * f.att_mult_away
        return f

    def match_probabilities(self, md: int) -> list[dict]:
        out = []
        for r in self.fixture_table(md).itertuples():
            mp = match_probs(r.lh, r.la, r.rho, sh=r.sh, sa=r.sa)
            d = mp.to_dict()
            d.update(fixture_id=r.fixture_id, md=md, home=r.home, away=r.away, date=r.date, kickoff_cet=r.kickoff_cet,
                     kickoff_ist=r.kickoff_ist, day=int(r.day), status=r.status, lambda_source=r.lambda_source,
                     home_goals=None if pd.isna(r.home_goals) else int(r.home_goals),
                     away_goals=None if pd.isna(r.away_goals) else int(r.away_goals))
            out.append(d)
        return out

    # ---------------------------------------------------------------- simulation
    def xi_history(self, md: int) -> list[int]:
        """Earlier matchdays (latest first, at most two) whose actual UCL starting XIs are on file:
        data/seed/lineups/md{k}_actual_xis.txt, or the confirmed line-ups the API-Football sync
        saved as data/processed/lineups_md{k}.csv."""
        cfg = self.cfg.get("xi_history") or {}
        if not cfg.get("enabled", True):
            return []
        return [k for k in range(md - 1, 0, -1)
                if grade.xis_path(k) is not None or (PROC / f"lineups_md{k}.csv").exists()][:2]

    @staticmethod
    def _xi_started(k: int, players: pd.DataFrame) -> tuple[set, set]:
        """(ids of the players who started matchday k, clubs whose XI is known)."""
        x = grade.load_xis(k)
        if x is not None:
            return {i for i in grade._match_names(x, players) if i}, set(x.team)
        lu = pd.read_csv(PROC / f"lineups_md{k}.csv")
        ids = set(lu[lu.role == "start"].id)
        return ids, set(players[players.id.isin(ids)].team)

    def _xi_update(self, md: int, players: pd.DataFrame) -> pd.DataFrame:
        """Start probabilities pulled toward who started this season's earlier UCL matches.

        Beta update with the model's start probability as the prior mean and `kappa` pseudo-counts:
        p = (kappa * p_model + sum_k w_k * started_k) / (kappa + sum_k w_k), weight 1 for the latest
        XI on file and `decay` for the one before. It acts on the start probability before the
        injury/status multipliers, so a player ruled out stays out. Tested on MD2 and MD3: start log
        loss 0.388 -> 0.358 and 0.483 -> 0.422, 33 more actual starters among the clubs' top 11s."""
        prev = self.xi_history(md)
        if not prev:
            return players
        cfg = self.cfg.get("xi_history") or {}
        kappa, decay = float(cfg.get("kappa", 1.0)), float(cfg.get("decay", 0.7))
        k_gk = float(cfg.get("kappa_gk", kappa))            # keepers rotate less: their history can count more
        players = players.copy()
        av = players["avail"] if "avail" in players else pd.Series(1.0, index=players.index)
        base = (players.p_start / av.where(av > 0, 1.0)).clip(0, 1)
        kap = pd.Series(np.where(players.pos == "GK", k_gk, kappa), index=players.index)
        num, den = kap * base, kap.copy()
        for w, k in zip((1.0, decay), prev):
            started, teams = self._xi_started(k, players)
            has = players.team.isin(teams).astype(float)
            num = num + w * has * players.id.isin(started)
            den = den + w * has
        players["p_start"] = (num / den * av).clip(0, 1)
        return players

    # ------------------------------------------------- the game feed as it was known at `as_of`
    @cached_property
    def md_at_as_of(self) -> int:
        """The matchday still to be played (or being played) at `as_of`."""
        last = self.fixtures.groupby("md").date.max()
        nxt = last[last.astype(str).str.slice(0, 10) >= str(self.as_of)[:10]]
        return int(nxt.index.min()) if len(nxt) else int(last.index.max()) + 1

    @cached_property
    def feed_snapshot(self) -> pd.DataFrame | None:
        """UEFA's game feed per pool id. Live: the current feed. Backtests (frozen inputs): the copy
        saved before the deadline of the matchday at `as_of`, or nothing when there is none."""
        from .ingest.frozen import frozen_mode
        path = PROC / (f"feed_pre_md{self.md_at_as_of}.csv" if frozen_mode() else "players_feed.csv")
        if not path.exists():
            return None
        try:
            f = pd.read_csv(path)
        except Exception:
            return None
        if not {"name", "team"} <= set(f.columns) or f.empty:
            return None
        f = f[f.team.notna() & f.name.notna()]
        ids, _ = _feed_ids(self.pool, f)
        f = f.assign(id=[ids.get(i) for i in f.index])
        f = f.dropna(subset=["id"]).drop_duplicates("id").set_index("id")
        if not frozen_mode():                             # app flags read by hand beat a lagging feed
            code = {v: k for k, v in STATUS_WORD.items()} | {"Available": ""}
            for r in _live_overrides().itertuples():
                if r.id in f.index:
                    f.loc[r.id, "status"] = code.get(r.status, r.status)
                    if "trained" in f:
                        f.loc[r.id, "trained"] = r.source.removeprefix("app: ")
        return f

    def ucl_obs(self) -> pd.DataFrame | None:
        """This season's UCL minutes, goals, assists and recoveries per player from the feed
        snapshot, with the club's average expected goals in the matchdays already played."""
        f = self.feed_snapshot
        if f is None or "mins" not in f or not (self.cfg.get("ucl_obs") or {}).get("enabled", True):
            return None
        f = f[pd.to_numeric(f.mins, errors="coerce").fillna(0) > 0]
        if f.empty:
            return None
        lam: dict[str, list] = {}
        for k in sorted(self.fixtures.md.unique()):
            if int(k) >= self.md_at_as_of:
                break
            try:
                ft = self._base_fixture_table(int(k))
            except Exception:
                continue
            for r in ft.itertuples():
                lam.setdefault(r.home, []).append(float(r.lh))
                lam.setdefault(r.away, []).append(float(r.la))
        num = lambda c: pd.to_numeric(f[c], errors="coerce").fillna(0.0) if c in f else 0.0
        return pd.DataFrame(dict(id=f.index, minutes=num("mins"), goals=num("goals"), assists=num("assists"),
                                 recoveries=num("recoveries"),
                                 team_lambda=[float(np.mean(lam.get(t, [1.4]))) for t in f.team])).reset_index(drop=True)

    def availability(self, md: int) -> pd.Series:
        """Multiplier on each player's start and substitute chances for matchday `md` from UEFA's
        flags at `as_of`. Injuries and doubts fade for later matchdays; a suspension counts for the
        next one only; a player outside the squad list stays out."""
        f = self.feed_snapshot
        if f is None or "status" not in f:
            return pd.Series(dtype=float)
        cfg = self.cfg.get("availability") or {}
        gap = max(int(md) - self.md_at_as_of, 0)
        fade = float(cfg.get("fade", 0.5)) ** gap
        st = f.status.fillna("").astype(str).str.strip()
        m = pd.Series(1.0, index=f.index)
        m[st == "I"] = 1 - (1 - float(cfg.get("injured", 0.03))) * fade
        m[st == "D"] = 1 - (1 - float(cfg.get("doubtful", 0.65))) * fade
        m[st == "S"] = float(cfg.get("suspended", 0.0)) if gap == 0 else 1.0
        m[st == "NIS"] = float(cfg.get("not_in_squad", 0.0))
        if "trained" in f:
            unl = f.trained.fillna("").astype(str).str.startswith("Unlikely") & (st == "")
            m[unl] = 1 - (1 - float(cfg.get("unlikely", 0.4))) * fade
        return m

    def _normalise_starts(self, players: pd.DataFrame) -> pd.DataFrame:
        """Exactly eleven start: every player's log-odds in a club move by the same amount until the
        club's expected starters equal `team_total` (11 less the unlisted players' share), with
        outfield players capped at `cap`. MD1-4: outfield players the model had at 90%+ started 83%
        of the time, keepers 96%; start log loss 0.447 -> 0.438, better on each of the four
        matchdays when the two numbers were chosen on the other three (scratch test, 10 Nov)."""
        cfg = self.cfg.get("start") or {}
        if not cfg.get("normalise", True):
            return players
        total, cap, cap_gk = float(cfg.get("team_total", 10.8)), float(cfg.get("cap", 0.87)), float(cfg.get("cap_gk", 0.97))
        players = players.copy()
        caps = np.where(players.pos.to_numpy() == "GK", cap_gk, cap)
        p0 = np.minimum(players.p_start.to_numpy(float), caps)
        out = p0.copy()
        for team, idx in players.groupby("team").indices.items():
            p, c = p0[idx], caps[idx]
            live = p > 1e-4
            if live.sum() < 11:                      # too few listed players to fill a line-up
                continue
            z = np.log(p[live] / (1 - np.minimum(p[live], 0.999)))
            lo, hi = -8.0, 8.0
            for _ in range(40):
                mid = (lo + hi) / 2
                if np.minimum(1 / (1 + np.exp(-(z + mid))), c[live]).sum() > total:
                    hi = mid
                else:
                    lo = mid
            q = p.copy()
            q[live] = np.minimum(1 / (1 + np.exp(-(z + (lo + hi) / 2))), c[live])
            out[idx] = q
        players["p_start"] = out
        return players

    def xi_players(self, md: int) -> pd.DataFrame:
        """Player table after UEFA's availability flags and the XI-history update, before any team
        news (cached per matchday)."""
        if md not in self._xi:
            base = self.players
            a = self.availability(md)
            if len(a):
                base = base.copy()
                m = base.id.map(a).fillna(1.0).to_numpy()
                base["p_start"] = base.p_start * m
                base["p_sub"] = base.p_sub * m
                base["avail"] = base.avail * m
            self._xi[md] = self._xi_update(md, base)
        return self._xi[md]

    def players_for(self, md: int) -> pd.DataFrame:
        """Player table with this matchday's confirmed/predicted line-ups applied (if provided)."""
        players = self.xi_players(md).copy()
        # 1) this matchday's predicted line-ups + injuries (Bayes update at full strength)
        news = team_news.load_for(md, players)
        snap = self.feed_snapshot                         # UEFA's flags confirm (or not) a file's absences
        uefa = None if snap is None or "status" not in snap else players[players.id.isin(snap.index)].set_index("id").avail.to_dict()
        logs, covered = [], set()
        if news is not None:
            k = float(news.attrs.get("strength", 1.0))
            # weaker evidence counts for less, including its absences unless UEFA's feed confirms them
            cfg = None if k >= 0.999 else team_news.softened(team_news._cfg(), k)
            players, log = team_news.apply(players, news, cfg, uefa=uefa)
            logs.append(log)
            covered = set(news.team)
        # 2) clubs without news for this matchday reuse the latest earlier news, softened, unless
        #    that matchday's actual XIs are already in the start probabilities (_xi_update)
        hit = team_news.latest_news_before(md)
        xi = self.xi_history(md)
        if hit is not None and xi and xi[0] >= hit[0]:
            hit = None
        carried_from = None
        if hit is not None:
            old = team_news.match(team_news.parse(hit[1]), players)
            old = old[~old.team.isin(covered)]
            if len(old):
                k = float(team_news._cfg().get("carry_forward", 0.5)) ** max(md - hit[0], 1)
                cfg = {**team_news.softened(team_news._cfg(), k), "_carried": True}
                players, log = team_news.apply(players, old, cfg)
                logs.append(log)
                carried_from = hit[0]
        if logs:
            unmatched = news[news.id.isna()] if news is not None else pd.DataFrame()
            self._news[md] = dict(log=pd.concat(logs, ignore_index=True), unmatched=unmatched, carried_from=carried_from)
        players = self._normalise_starts(players)
        lp = PROC / f"lineups_md{md}.csv"                 # confirmed line-ups override predictions
        if lp.exists():
            lu = pd.read_csv(lp)
            role = dict(zip(lu.id, lu.role))
            teams_with = set(players[players.id.isin(lu.id)].team)
            for i, r in players.iterrows():
                if r.team not in teams_with:
                    continue
                rl = role.get(r.id, "out")
                players.at[i, "p_start"] = 1.0 if rl == "start" else 0.0
                players.at[i, "p_sub"] = r.p_sub if rl == "bench" else 0.0
        return players

    def others_for(self, md: int) -> dict:
        """Unlisted-player block for one matchday. When team news or confirmed XIs name the
        starters, the unlisted players' expected starts shrink to what the named players leave
        uncovered (never below 25% of the prior, which keeps their substitute minutes)."""
        return self._others_given(self.players_for(md))

    def _others_given(self, now: pd.DataFrame) -> dict:
        prior = self.players
        n_now = now.groupby("team").p_start.sum()
        n_pri = prior.groupby("team").p_start.sum()
        out = {}
        for team, o in self.others.items():
            o = dict(o)
            k0 = float(o.get("others_on_pitch", 0.0))
            if k0 > 0 and abs(float(n_now.get(team, 0)) - float(n_pri.get(team, 0))) > 1e-6:
                k1 = max(0.0, 11.0 - float(n_now.get(team, 0.0)))
                r = min(max(k1 / k0, 0.25), 1.0)
                o["others_on_pitch"] = k0 * r
                o["others_xg"] = float(o.get("others_xg", 0.1)) * r
                o["others_xa"] = float(o.get("others_xa", 0.1)) * r
            out[team] = o
        return out

    def simulate(self, md: int) -> SimResult:
        if md not in self._sims:
            self._sims[md] = simulate_matchday(self.fixture_table(md), self.players_for(md), self.others_for(md),
                                               n_sims=self.n_sims, seed=(self.seed or self.cfg["simulation"]["seed"]) + md)
        return self._sims[md]

    def projections(self, md: int) -> pd.DataFrame:
        s = summarise_players(self.simulate(md), self.players_for(md))
        s["value"] = s.xpts / s.price
        return s.sort_values("xpts", ascending=False).reset_index(drop=True)

    def ev_matrix(self, mds: list[int]) -> pd.DataFrame:
        cols = {}
        for md in mds:
            p = self.projections(md).set_index("id").xpts
            cols[md] = p
        return pd.DataFrame(cols).reindex(self.players.id).fillna(0.0)

    # ---------------------------------------------------------------- tournament
    def league_table_projection(self, n_sims: int = 20000) -> pd.DataFrame:
        f = self.fixtures[self.fixtures.md <= 8]
        lam = {(r.home, r.away): self.team_model.lambdas(r.home, r.away) for r in f.itertuples()}
        noise = {t: self.team_model.uncertainty(t) * 0.5 for t in team_lookup()}
        return simulate_league_phase(f, lam, self.team_model.rho, n_sims=n_sims, rating_noise=noise)

    def save_team_model(self) -> Path:
        p = PROC / "team_model.json"
        self.team_model.to_json(p)
        return p
