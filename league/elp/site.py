"""Zero xG, the web app: built into league/site/ after every run and published by pages.yml.

    site/index.html    the app (leagues, matches, scorers, track record, clubs); reads data.json
    site/home.html     the landing page (copied to the site root)
    site/trivia.html   the daily trivia page (copied to /trivia/; the game itself runs on Supabase)
    site/data.json     everything the pages show, rebuilt from the ledger and reports
    site/sw.js, manifest.webmanifest, icons/   so it installs as an app and works offline

Forecasts already saved in the ledger are shown as saved; matches further ahead get provisional
numbers from today's model, marked as such, until their forecast is saved the day before. Kick-off
times are shown in each viewer's own time zone. The site is public, so Zero's own picks stay off it.

    python -m elp site
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__, ensemble, grade, history, learn, ledger, matchup, model, players, predict, scorers, season
from .colors import colors
from .config import LEAGUES, REPORTS, ROOT, SEASON
from .data import kickoff_utc, load, same_fixture

SITE = ROOT / "site"
WEB = Path(__file__).parent / "web"
OUT = SITE / "index.html"
SHORT = {"FC Internazionale Milano": "Inter", "Paris Saint-Germain FC": "PSG", "Paris FC": "Paris FC",
         "Club Atlético de Madrid": "Atlético Madrid", "Wolverhampton Wanderers FC": "Wolves",
         "Brighton & Hove Albion FC": "Brighton", "Tottenham Hotspur FC": "Tottenham",
         "Borussia Mönchengladbach": "Gladbach", "Bayer 04 Leverkusen": "Leverkusen",
         "Olympique de Marseille": "Marseille", "Olympique Lyonnais": "Lyon", "Manchester United FC": "Man United",
         "Manchester City FC": "Man City", "Newcastle United FC": "Newcastle", "Nottingham Forest FC": "Nottm Forest",
         "West Ham United FC": "West Ham", "AFC Bournemouth": "Bournemouth", "Leeds United FC": "Leeds",
         "Real Sociedad de Fútbol": "Real Sociedad", "Rayo Vallecano de Madrid": "Rayo Vallecano",
         "Real Betis Balompié": "Real Betis", "Real Racing Club de Santander": "Racing Santander",
         "Racing Club de Lens": "Lens", "RCD Espanyol de Barcelona": "Espanyol", "Deportivo Alavés": "Alavés",
         "RC Strasbourg Alsace": "Strasbourg", "Stade Brestois 29": "Brest", "Stade Rennais FC 1901": "Rennes",
         "Hamburger SV": "Hamburg", "FC Bayern München": "Bayern", "Borussia Dortmund": "Dortmund"}
AFFIX = {"FC", "CF", "AFC", "SSC", "AS", "AC", "SS", "US", "OGC", "RC", "RCD", "CA", "SC", "SV", "VfB", "VfL", "TSG",
         "UD", "SD", "CD", "AJ", "OSC", "SCO", "1.", "ACF", "BC", "FK", "SL", "CFC", "Calcio", "ES", "FSV"}
LONG = {"en.1": "Premier League", "es.1": "La Liga", "de.1": "Bundesliga", "it.1": "Serie A", "fr.1": "Ligue 1"}


def short(name: str) -> str:
    if name in SHORT:
        return SHORT[name]
    toks = name.split()
    while len(toks) > 1 and (toks[0] in AFFIX or re.fullmatch(r"\d{2,4}", toks[0])):
        toks = toks[1:]
    while len(toks) > 1 and (toks[-1] in AFFIX or re.fullmatch(r"\d{2,4}", toks[-1])):
        toks = toks[:-1]
    return " ".join(toks)


def _num(x, d: int = 4):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else round(v, d)




def _int(x):
    v = _num(x, 0)
    return None if v is None else int(v)


def _time(t) -> bool:
    return isinstance(t, str) and bool(re.fullmatch(r"\d{1,2}:\d{2}", t.strip()))


def _iso(dt) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", short(name).lower()).strip("-")


def _r(x, d=3):
    return None if x is None else round(float(x), d)


def _form(df: pd.DataFrame, team: str, n: int = 5) -> list[dict]:
    s = df[(df.season == SEASON) & df.hg.notna() & ((df.home == team) | (df.away == team))]
    s = s.sort_values(["date", "time"]).tail(n)
    out = []
    for r in s.itertuples():
        home = r.home == team
        gf, ga = (int(r.hg), int(r.ag)) if home else (int(r.ag), int(r.hg))
        out.append(dict(date=r.date, opp=r.away if home else r.home, home=home, gf=gf, ga=ga,
                        res="W" if gf > ga else ("D" if gf == ga else "L")))
    return out


def collect() -> dict:
    df = load()
    now = ledger.now()
    asof = str(now.date())
    seas = _json(REPORTS / "season.json")
    hist = _json(REPORTS / "history.json")
    rows = ledger.read()
    by: dict[str, dict] = {}
    for r in rows:
        by.setdefault(r["id"], {})[r["source"]] = r
    details = predict.read_details()
    frozen_sc: dict[str, list[dict]] = {}
    for r in players.read():
        frozen_sc.setdefault(r["id"], []).append(r)
    g = grade.grades()
    sg = players.grade()
    mk = predict.market_now()
    fits = {lg: model.fit(lg, df, asof, model.promoted_clubs(df, lg, SEASON)) for lg in LEAGUES}
    fc = ensemble.Forecaster(df, fits, mk)
    lists = {lg: scorers.load(lg).dropna(subset=["team"]) for lg in LEAGUES}
    stats = {lg: players.club_stats(df, lg, now) for lg in LEAGUES}
    nums = {lg: matchup.numbers(lg) for lg in LEAGUES}
    season_sc: dict[tuple, dict] = {}
    for lg, sc in lists.items():
        for x in sc.itertuples():
            season_sc[(x.team, x.player)] = dict(g=int(x.goals), a=_int(getattr(x, "assists", None)),
                                                pen=_int(getattr(x, "penalties", None)), gp=_int(getattr(x, "played", None)))

    # clubs: name, colours, code, form, ratings now
    clubs: dict[str, dict] = {}
    tla = {}
    for lg, sc in lists.items():
        if "tla" in sc:
            tla.update({t: c for t, c in zip(sc.team, sc.tla) if isinstance(c, str)})
    for lg in LEAGUES:
        s = df[(df.league == lg) & (df.season == SEASON)]
        for team in sorted(set(s.home) | set(s.away)):
            a, d = fits[lg]._ad(team)
            c1, c2 = colors(team)
            code = tla.get(team) or re.sub(r"[^A-Za-z]", "", short(team)).upper()[:3]
            clubs[team] = dict(name=team, short=short(team), slug=slug(team), league=lg, c=[c1, c2], tla=code,
                               attack=_r(math.exp(a)), concede=_r(math.exp(-d)), strength=history.strength(fits[lg], team),
                               form=_form(df, team))

    def scorer_list(rs, side_home, side_away):
        out = []
        for x in rs:
            side = "h" if x["team"] == side_home else "a"
            ss = season_sc.get((x["team"], x["player"]))
            if ss is None and x.get("goals_before") not in (None, ""):
                ss = dict(g=_int(x.get("goals_before")), a=None, pen=None, gp=_int(x.get("played_before")))
            out.append(dict(side=side, player=x["player"], p=_r(x["p_score"]), xg=_r(x["xg"]), play=_r(x["p_play"], 2),
                            season=ss, flag=x.get("flag") or None))
        return sorted(out, key=lambda x: -x["xg"])


    SRC = {"model": "stat", "trees": "trees", "combined": "combined", "market": "market"}

    def msum(g, row=None, live=False):
        """One model's numbers for the app: frozen ledger values when there are any, else from the grid."""
        g = np.asarray(g, float)
        g = g / g.sum()
        out = ensemble.summary(g)
        if row is not None and row.get("p_home"):
            out["p"] = [_num(row["p_home"]), _num(row["p_draw"]), _num(row["p_away"])]
            if row.get("xg_home"):
                out["xg"] = [_r(row["xg_home"], 2), _r(row["xg_away"], 2)]
                out["over"], out["btts"] = _num(row["p_over25"]), _num(row["p_btts"])
                out["top"] = row.get("top_score") or out["top"]
        if live:
            out["live"] = True
        return out

    def models_of(mid, lg, home, away, rec=None, det=None):
        """Every model's forecast for one match: frozen if saved before kick-off, else today's."""
        rec, live = rec or {}, fc.grids(lg, mid, home, away)
        frozen = (det or {}).get("models", {})
        st = np.asarray(det["grid"], float) if det and "grid" in det else live["stat"]
        out = {"stat": msum(st, rec.get("model"))}
        for k in ("trees", "combined"):
            if k in rec and k in frozen:
                out[k] = msum(frozen[k], rec[k])
            elif live.get(k) is not None:
                out[k] = msum(live[k], live=bool(rec))
        q = None
        if "market" in rec and rec["market"].get("p_home"):
            q = [float(rec["market"][x]) for x in ("p_home", "p_draw", "p_away")]
        elif mk.get(mid):
            q = list(mk[mid])
        if q is not None:
            out["market"] = msum(ensemble.reweight(st / st.sum(), q))
            out["market"]["p"] = [round(x, 4) for x in q]
        return out

    fixtures, seen = [], set()
    graded_ids = set(g.id) if not g.empty else set()
    cur = df[(df.season == SEASON) & df.hg.isna()]
    cur_ids = {(r.league, r.home, r.away): r for r in cur.itertuples()}
    moved = {}
    for mid, rec in by.items():
        c = cur_ids.get(tuple(mid.split("|", 3)[i] for i in (0, 2, 3)))
        if c is not None and c.id != mid and same_fixture(c.id, mid):
            moved[mid] = (c.date, c.time if isinstance(c.time, str) else "")
    for mid, rec in by.items():
        m = rec.get("model")
        if m is None or mid in graded_ids:
            continue
        now_fx = moved.get(mid)                         # the fixture list moved this match since it was frozen
        ko = kickoff_utc(m["league"], now_fx[0], now_fx[1]) if now_fx else kickoff_utc(m["league"], m["date"], m["time"])
        det = details.get(mid) or predict.detail(fits[m["league"]], m["home"], m["away"])
        fixtures.append(dict(id=mid, league=m["league"], ko=_iso(ko), home=m["home"], away=m["away"],
                             status="started" if ko <= now else "saved", saved_at=m["made_at"],
                             p=[_num(m["p_home"]), _num(m["p_draw"]), _num(m["p_away"])],
                             xg=[_r(m["xg_home"], 2), _r(m["xg_away"], 2)], over=_num(m["p_over25"]), btts=_num(m["p_btts"]),
                             score=m.get("top_score"),
                             market=[_num(rec["market"][k]) for k in ("p_home", "p_draw", "p_away")] if "market" in rec else None,
                             grid=det["grid"], home_adv=det.get("home_adv"),
                             scorers=scorer_list(frozen_sc.get(mid, []), m["home"], m["away"]),
                             tbc=not _time(m.get("time")), pre=matchup.preview(m["league"], m["home"], m["away"], nums[m["league"]]),
                             m=models_of(mid, m["league"], m["home"], m["away"], rec, det)))
        seen.add(mid)
    for r in predict.upcoming(df, 8 * 24).itertuples():
        if r.id in seen or any(same_fixture(r.id, x) for x in seen):
            continue
        fit = fits[r.league]
        s = model.summarise(fit.scores(r.home, r.away))
        det = predict.detail(fit, r.home, r.away)
        sc = players.forecast(r.league, r.home, r.away, s["xg_home"], s["xg_away"], lists[r.league], stats[r.league], r.date)
        q = mk.get(r.id)
        fixtures.append(dict(id=r.id, league=r.league, ko=_iso(r.ko), home=r.home, away=r.away, status="provisional",
                             p=[_r(s["p_home"], 4), _r(s["p_draw"], 4), _r(s["p_away"], 4)],
                             xg=[_r(s["xg_home"], 2), _r(s["xg_away"], 2)], over=_r(s["p_over25"], 4), btts=_r(s["p_btts"], 4),
                             score=s["top_score"], market=[_r(x, 4) for x in q] if q else None,
                             grid=det["grid"], home_adv=det["home_adv"],
                             scorers=scorer_list(sc, r.home, r.away),
                             tbc=not _time(r.time), pre=matchup.preview(r.league, r.home, r.away, nums[r.league]),
                             m=models_of(r.id, r.league, r.home, r.away)))
    fixtures.sort(key=lambda f: f["ko"])
    for f in fixtures:
        f["pick"] = model.pick_score(f["grid"])

    # graded results, with the scorers who scored among those forecast
    results = []
    sg_by = {k: d for k, d in sg.groupby("id")} if not sg.empty else {}
    if not g.empty:
        gsrc = {(x.id, x.source): x for x in g.itertuples()}
        gm = g[g.source == "model"].copy()
        gm["ko"] = [kickoff_utc(r.league, r.date, by[r.id]["model"]["time"]) for r in gm.itertuples()]
        for r in gm.sort_values("ko", ascending=False).itertuples():
            rec = by.get(r.id, {})
            m, k = rec.get("model", {}), rec.get("market")
            key = {"H": "p_home", "D": "p_draw", "A": "p_away"}[r.outcome]
            scd = sg_by.get(r.id)
            scored = [] if scd is None else [dict(player=x.player, side="h" if x.team == r.home else "a", goals=int(x.goals),
                                                  p=_r(x.p_score)) for x in scd[scd.goals > 0].itertuples()]
            ms = {}
            for src, key2 in SRC.items():
                gr = gsrc.get((r.id, src))
                if gr is not None:
                    row = rec.get(src, {})
                    ms[key2] = dict(p=[_num(row.get("p_home")), _num(row.get("p_draw")), _num(row.get("p_away"))],
                                    pr=_num(gr.p_result), rps=_num(getattr(gr, "rps", None)), v=getattr(gr, "verdict", None))
            results.append(dict(id=r.id, league=r.league, ko=_iso(r.ko), home=r.home, away=r.away, result=r.result, ms=ms,
                                outcome=r.outcome, p=[_num(m.get("p_home")), _num(m.get("p_draw")), _num(m.get("p_away"))],
                                p_result=_num(r.p_result), verdict=r.verdict, rps=_num(getattr(r, "rps", None)),
                                market=None if k is None else _num(k[key]), scorers=scored,
                                scorer_graded=scd is not None))

    # weekly scorer picks: frozen and provisional forecasts, goals once graded
    weeks: dict[str, dict] = {}
    goals = {} if sg.empty else {(x.id, x.player): int(x.goals) for x in sg.itertuples()}

    def add_week(mid, league, ko, home, away, rs, score=None, tbc=False):
        w = players.week_of(ko)
        for x in rs:
            team = home if x["side"] == "h" else away
            key = (league, x["player"], team)
            e = weeks.setdefault(w, {}).setdefault(key, dict(player=x["player"], club=team, league=league, xg=0.0,
                                                               matches=0, goals=0, graded=0, fx=[],
                                                               season=x.get("season")))
            e["xg"] += x["xg"]
            e["matches"] += 1
            g = goals.get((mid, x["player"]))
            if g is not None:
                e["goals"] += g
                e["graded"] += 1
            e["fx"].append(dict(id=mid, opp=away if x["side"] == "h" else home, h=x["side"] == "h", ko=_iso(ko), tbc=tbc,
                                p=x["p"], xg=x["xg"], score=score, g=g))

    for f in fixtures:
        add_week(f["id"], f["league"], datetime.fromisoformat(f["ko"].replace("Z", "+00:00")), f["home"], f["away"], f["scorers"],
                 f["pick"][0], f["tbc"])
    for mid, rs in frozen_sc.items():
        if any(f["id"] == mid for f in fixtures):
            continue
        r0 = rs[0]
        ko = kickoff_utc(r0["league"], r0["date"], r0["time"])
        add_week(mid, r0["league"], ko, r0["home"], r0["away"], scorer_list(rs, r0["home"], r0["away"]),
                 model.pick_score(details[mid]["grid"])[0] if mid in details else by.get(mid, {}).get("model", {}).get("top_score"))
    cur = players.week_of(now)
    week_out = []
    for w in sorted(weeks, reverse=True)[:6]:
        ps = sorted(weeks[w].values(), key=lambda e: -e["xg"])[:60]
        for e in ps:
            e["xg"] = round(e["xg"], 3)
            e["fx"].sort(key=lambda x: x["ko"])
            e["p"] = round(1 - math.exp(-e["xg"]), 3)
        start = datetime.fromisoformat(w)
        week_out.append(dict(start=w, end=(start + timedelta(days=6)).date().isoformat(), current=w == cur, players=ps))

    # track record
    record = {}
    if not g.empty:
        both = g[g.source.isin(list(SRC))].pivot_table(index=["id", "date"], columns="source", values="rps")
        both = both.dropna(subset=["model", "market"]).reset_index().sort_values("date") if {"model", "market"} <= set(both.columns) else pd.DataFrame()
        timeline = []
        if not both.empty:
            run = {SRC[c]: both[c].expanding().mean() for c in SRC if c in both}
            for i, d in enumerate(both.date):
                if i + 1 == len(both) or both.date.iloc[i + 1] != d:
                    t = dict(date=d, n=i + 1, model=round(float(run["stat"].iloc[i]), 4), market=round(float(run["market"].iloc[i]), 4))
                    for k, v in run.items():
                        t[k] = None if pd.isna(v.iloc[i]) else round(float(v.iloc[i]), 4)
                    timeline.append(t)
        srcs = []
        for src in ("model", "market", "trees", "combined"):
            d = g[g.source == src]
            if len(d):
                srcs.append(dict(source=src, key=SRC[src], n=int(len(d)), hit=_num(d.hit.mean()), rps=_num(d.rps.mean())))
        m = g[(g.source == "model") & g.verdict.notna()] if "verdict" in g else g.iloc[0:0]
        verdicts = m.verdict.value_counts().to_dict() if len(m) else {}
        record = dict(sources=srcs, timeline=timeline, verdicts={k: int(v) for k, v in verdicts.items()})
    bt, sb = _json(REPORTS / "backtest.json"), _json(REPORTS / "season_backtest.json")
    backtest = {}
    if bt.get("vs_market"):
        gl = bt.get("goals", {})
        backtest = dict(n=bt["vs_market"]["n"], rps=bt["vs_market"]["rps_model"], rps_market=bt["vs_market"]["rps_market"],
                        seasons=[r["season"] for r in bt.get("by_season", [])], calibration=bt.get("calibration", []),
                        over=gl.get("over25", {}).get("model", {}).get("brier"),
                        over_market=gl.get("over25", {}).get("vs_market", {}).get("market", {}).get("brier"),
                        over_base=gl.get("over25", {}).get("base_rate", {}).get("brier"),
                        score=gl.get("scoreline", {}).get("model_logloss"), score_base=gl.get("scoreline", {}).get("base_logloss"),
                        score_hit=gl.get("scoreline", {}).get("top_score_hit"),
                        pick_hit=gl.get("scoreline", {}).get("pick_hit"), pick_points=gl.get("scoreline", {}).get("pick_points"),
                        top_points=gl.get("scoreline", {}).get("top_points"))
    want = f"model sigma {season.SIGMA}"
    summ = {r["variant"]: r for r in sb.get("summary", [])}
    if want in summ and "no-skill" in summ:
        backtest["tables"] = dict(model=summ[want], base=summ["no-skill"], seasons=sb.get("seasons"))

    bt_m = ensemble.record()
    live_m = {x["key"]: x for x in record.get("sources", [])}
    tm = learn.meta()
    ABOUT = {"combined": "A blend of the other three, weighted by how well each has forecast matches it had not seen. "
                         "Refitted after every matchday.",
             "stat": "Team strengths from goals and shots on target (Dixon-Coles), refitted after every result.",
             "trees": "Gradient-boosted trees trained on every season since 2012-13, both divisions: Elo, form, shots, corners, rest. "
                      "Retrained after every matchday.",
             "market": "The bookmakers' average odds with their margin removed. They price in team news, so they "
                       "know about injuries and line-ups that the free data doesn't."}
    order = ["combined", "stat", "trees", "market"]
    best = min((k for k in order if bt_m.get(k, {}).get("all")), key=lambda k: bt_m[k]["all"]["rps"], default="combined")
    fb = learn.MODELS / "fpl_backtest.json"
    models = dict(order=order, recommended=best, weights=ensemble.weights(), trained=tm.get("matches"),
                  scorers=json.loads(fb.read_text()) if fb.exists() else None,
                  info={k: dict(name=ensemble.NAMES[k], about=ABOUT[k], backtest=bt_m.get(k, {}), live=live_m.get(k)) for k in order})

    leagues = []
    for lg in seas.get("leagues", []):
        code = lg["league"]
        teams = [dict(name=t["team"], played=t["played"], points=t["points"], gd=t["gd"], exp=t["exp_points"],
                      title=t["title"], ucl=t["ucl"], down=t["relegated"], playoff=t.get("playoff", 0), pos=t["positions"])
                 for t in lg["teams"]]
        fx = []
        for r in df[(df.league == code) & (df.season == SEASON) & df.hg.isna()].itertuples():
            m = fits[code].scores(r.home, r.away)
            s = model.summarise(m)
            fx.append([r.date, r.home, r.away, round(s["p_home"], 2), round(s["p_draw"], 2), round(s["p_away"], 2)])
        h = hist.get(code, {})
        leagues.append(dict(code=code, name=LONG.get(code, lg["name"]), played=lg["played"], left=lg["left"],
                            ucl_places=lg["ucl_places"], down_places=lg["relegation_places"],
                            playoff_places=lg.get("playoff_places", 0), teams=teams,
                            scorers=[dict(player=s["player"], club=s["team"], goals=s["goals"], exp=s["exp_goals"],
                                          win=s["top_scorer"]) for s in lg.get("scorers", [])[:12]],
                            remaining=fx, history=h))
    shoe = [dict(player=s["player"], club=s["team"], league=s["league"], exp=s["exp_goals"], win=s["win"])
            for s in seas.get("golden_shoe", [])[:15]]
    return dict(version=__version__, made_at=seas.get("made_at"), built_at=_iso(now), sims=seas.get("sims"),
                names={c: LONG[c] for c in LEAGUES}, clubs=clubs, leagues=leagues, fixtures=fixtures, results=results[:300],
                weeks=week_out, record=record, models=models, scorer_record=players.summary(sg), backtest=backtest, golden_shoe=shoe,
                avg={lg: nums[lg].get("avg", {}) for lg in LEAGUES}, clubs_n={lg: nums[lg].get("clubs") for lg in LEAGUES},
                h2h_since=matchup.since())


def _icons(out: Path) -> None:
    """App icons: '0xG' in white on the app's ink colour (drawn here, no external assets)."""
    from PIL import Image, ImageDraw, ImageFont
    out.mkdir(parents=True, exist_ok=True)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
    for size, name, pad in ((192, "icon-192.png", 0.0), (512, "icon-512.png", 0.0), (512, "icon-maskable-512.png", 0.12),
                            (180, "apple-touch-icon.png", 0.0)):
        im = Image.new("RGB", (size, size), "#142033")
        d = ImageDraw.Draw(im)
        try:
            f = ImageFont.truetype(font_path, int(size * (0.36 - pad)))
        except OSError:
            f = ImageFont.load_default()
        text = "0xG"
        w, h = d.textbbox((0, 0), text, font=f)[2:]
        d.text(((size - w) / 2, (size - h) / 2 - size * 0.04), text, font=f, fill="#ffffff")
        r = size * (0.06 - pad / 3)
        cx, cy = size * 0.5, size * (0.78 - pad / 2)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#7c9cff")
        im.save(out / name)


# Home page layouts, in the order the layout picker shows them; DEFAULT_LAYOUT is what the site root shows to a
# visitor who hasn't picked one.
LAYOUTS = ("floodlights", "programme", "album", "tactics", "terrace", "classic")
DEFAULT_LAYOUT = "floodlights"


def build(path: Path = OUT) -> str:
    data = collect()
    SITE.mkdir(parents=True, exist_ok=True)
    (SITE / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    base = (WEB / "base.css").read_text(encoding="utf-8")
    common = (WEB / "common.js").read_text(encoding="utf-8")
    layout = (WEB / "layout.js").read_text(encoding="utf-8")
    stamp = data["built_at"]
    def render(src: Path, root: str = "") -> str:
        html = src.read_text(encoding="utf-8")
        for a, b in (("/*BASE_CSS*/", base), ("/*COMMON_JS*/", common), ("/*PREP_JS*/", prep), ("/*LAYOUT_JS*/", layout),
                     ("__BUILD__", stamp), ("{{ROOT}}", root), ("{{DEFAULT}}", DEFAULT_LAYOUT)):
            html = html.replace(a, b)
        return html

    prep = (WEB / "templates" / "_prep.js").read_text(encoding="utf-8")
    for src, dst in (("app.html", path), ("trivia.html", SITE / "trivia.html")):
        dst.write_text(render(WEB / src), encoding="utf-8")
    # home page layouts: every layout at /templates/<name>/, and the default one also at the site root
    tdir = SITE / "templates"
    tdir.mkdir(exist_ok=True)
    for old in tdir.glob("*.html"):
        if old.stem not in LAYOUTS:
            old.unlink()
    for name in LAYOUTS:
        src = WEB / "home.html" if name == "classic" else WEB / "templates" / f"{name}.html"
        if src.exists():
            (tdir / f"{name}.html").write_text(render(src, "../../"), encoding="utf-8")
    src = WEB / "home.html" if DEFAULT_LAYOUT == "classic" else WEB / "templates" / f"{DEFAULT_LAYOUT}.html"
    root_html = render(src, "./").replace("<head>", "<head>\n" + render(WEB / "templates" / "_root.html", "./"), 1)
    (SITE / "home.html").write_text(root_html, encoding="utf-8")
    (SITE / "sw.js").write_text((WEB / "sw.js").read_text(encoding="utf-8").replace("__BUILD__", stamp), encoding="utf-8")
    (SITE / "manifest.webmanifest").write_text((WEB / "manifest.webmanifest").read_text(encoding="utf-8"), encoding="utf-8")
    if not (SITE / "icons" / "icon-512.png").exists():
        _icons(SITE / "icons")
    kb = (SITE / "data.json").stat().st_size // 1024
    return f"site -> {SITE.relative_to(ROOT)}/ (data.json {kb} KB, {len(data['fixtures'])} fixtures, {len(data['results'])} results)"
