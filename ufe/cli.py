"""Command line: `python -m ufe <command>` (or `ufe <command>` after `pip install -e .`).

Weekly rhythm (all times IST; the scheduler does this for you):
  T-72h  ufe sync --all            fixtures, results, feed, odds, Understat, news
  T-48h  ufe predict --md N        projections + pre-deadline snapshot (for honest scoring later)
  T-24h  ufe advise --md N ...     best XI, captain policy, transfer options, chip table
  T-1h   ufe lineup / ufe sync --lineups   confirmed XIs for the first games -> re-run
  after day 1   ufe --as-of <day-2 date> replan --md N --squad s.csv   refit, captain switch + subs, freeze day 2
  after day 1   ufe live --md N --points day1.csv     captain switch + manual sub calls (no refit)
  after MD      ufe grade --md N                      match-by-match grading of every snapshot
  after MD      ufe results --md N --results r.csv --players p.csv   learning loop
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from .config import ROOT, rules, settings

PROC = ROOT / "data" / "processed"


def _engine(args):
    from .compare.registry import picks_engine
    return picks_engine(getattr(args, "as_of", None) or pd.Timestamp.today().date().isoformat(),
                        n_sims=getattr(args, "sims", None))


def _live_md() -> int:
    """The first matchday whose last game day is today or later (stays on through day 2)."""
    from datetime import date
    from .pipeline import load_fixtures
    last = load_fixtures().groupby("md").date.max()
    left = [int(md) for md, d in last.items() if str(d)[:10] >= date.today().isoformat()]
    return min(left) if left else int(last.index.max())


def _mds(spec: str) -> list[int]:
    """"3-8", "4,5" or "live-8" (from the matchday being played or next up)."""
    if "live" in spec:
        spec = spec.replace("live", str(_live_md()))
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), max(int(a), int(b)) + 1))     # "9-8" in the knockouts -> [9]
        else:
            out.append(int(part))
    return out


def _read_squad(path: str, players: pd.DataFrame, n: int = 15) -> list[str]:
    from .names import best_player_match
    df = pd.read_csv(path)
    ids = []
    for r in df.itertuples():
        if hasattr(r, "id") and isinstance(r.id, str) and r.id in set(players.id):
            ids.append(r.id)
            continue
        cands = players if not hasattr(r, "team") else players[players.team == r.team]
        pid = best_player_match(r.name, dict(zip(cands.name, cands.id)), cutoff=75)
        if pid is None:
            sys.exit(f"Could not match '{r.name}'. Use the id column (see `ufe players --search`).")
        ids.append(pid)
    if len(ids) != n:
        sys.exit(f"File {path} has {len(ids)} players; needs {n}.")
    return ids


# ------------------------------------------------------------------------------------ commands
def cmd_probe(args):
    from .ingest import probe
    print(probe.run())


def cmd_sync(args):
    """Each source is fetched on its own: one failing (site down, blocked, format changed) is
    reported and the rest still run, so a scheduled run never stops half-way."""
    from .ingest import fpl, openfootball
    from .pipeline import load_fixtures
    done = []

    def step(label, fn):
        try:
            done.append(fn())
        except Exception as e:  # noqa: BLE001
            done.append(f"{label}: failed ({type(e).__name__}: {str(e)[:120]})")

    if args.all or args.history:
        def _hist():
            openfootball.download(settings()["team_model"]["history_seasons"])
            fpl.download()
            return "history"
        step("history", _hist)
    if args.all or args.history or args.results:
        def _res():
            from .ingest import football_data_uk
            return football_data_uk.sync()
        step("results", _res)
    if args.all or args.fixtures:
        def _fx():
            from .ingest.football_data_org import sync_fixtures
            return "fixtures" if sync_fixtures(load_fixtures()) is not None else "fixtures: skipped (no UFE_FOOTBALL_DATA_KEY or unreachable)"
        step("fixtures", _fx)
    if args.all or args.feed:
        def _feed():
            from .ingest import ucl_fantasy
            from .report.managers import next_md
            p = ucl_fantasy.sync(args.md or next_md())     # gamedayId=1 serves stale prices and flags
            return f"feed -> {p}" if p else "feed: not found (set players_url in config/sources.yaml)"
        step("feed", _feed)
    if args.all or args.understat:
        def _us():
            from .ingest import understat
            return f"understat -> {understat.sync()}"
        step("understat", _us)
    if args.all or args.form:
        def _form():
            from .ingest import fpl_live
            return fpl_live.sync()
        step("form", _form)
    if getattr(args, "apifootball", False):            # only the daily data-sync: the free plan is 100 calls a day
        def _apif():
            from .ingest import api_football
            return api_football.sync()
        step("api-football form", _apif)
    got_lineups = []
    if args.lineups:
        def _lu():
            from .ingest import lineups
            eng = _engine(args)
            p, note = lineups.api_football(args.lineups, eng.players, eng.fixtures)
            got_lineups.append(p)
            return note + (f" -> {p}" if p else "")
        step("lineups", _lu)
    if args.all or args.penalties:
        def _pens():
            from .ingest import setpieces
            return setpieces.sync()
        step("penalties", _pens)
    if args.teamnews:
        def _tn():
            from .ingest import starting11
            md = _live_md() if args.teamnews == "live" else int(args.teamnews)
            eng = _engine(args)
            return starting11.sync(md, eng.fixtures, eng.players)[1]
        step("teamnews", _tn)
    if args.freeodds:
        def _fo():
            from .ingest import rg_odds
            md = _live_md() if args.freeodds == "live" else int(args.freeodds)
            pages = None
            if getattr(args, "odds_urls", None):             # past matchdays: the articles named, not the index pages
                from .ingest.http import get
                pages = {}
                for u in [x.strip() for x in args.odds_urls.split(",") if x.strip()]:
                    r = get(u, headers=rg_odds.UA, retries=1)
                    if r.status_code == 200:
                        pages[u] = r.text
            return rg_odds.sync(md, load_fixtures(), pages=pages)[1]
        step("freeodds", _fo)
    if args.odds:
        def _odds():
            from .ingest import odds
            p = odds.fetch(args.odds, load_fixtures())
            return f"odds -> {p}" if p else "odds: skipped (no UFE_ODDS_API_KEY or no prices yet)"
        step("odds", _odds)
    print("\n".join(done) or "nothing selected (use --all)")
    if args.lineups and not any(got_lineups):
        sys.exit(3)                                        # lets the scheduler retry later


def cmd_tune(args):
    from .evaluate.tune import tune
    from .ingest.openfootball import load_matches
    print(json.dumps(tune(load_matches()), indent=2))


def cmd_backtest(args):
    from .evaluate.backtest import backtest_team_model
    from .ingest.openfootball import load_matches
    from .models.team_ratings import fit_kwargs
    tm = settings()["team_model"]
    df = load_matches()
    for s in args.seasons.split(","):
        _, summ = backtest_team_model(df, s, **fit_kwargs(tm))
        keep = {k: round(v, 4) if isinstance(v, float) else v for k, v in summ.items() if not k.startswith("calibration")}
        print(s, json.dumps(keep, indent=2))


def cmd_predict(args):
    from .report.export import snapshot
    eng = _engine(args)
    md = args.md
    print(f"\nMD{md} fixtures (model {eng.team_model.fitted_through}, {eng.team_model.n_matches} matches)\n")
    for f in eng.match_probabilities(md):
        top = f["top_scores"][0]
        print(f"  day {f['day']}  {f['home']:>3} v {f['away']:<3}  H {f['p_home']:.0%}  D {f['p_draw']:.0%}  A {f['p_away']:.0%}"
              f"   xG {f['xg_home']:.2f}-{f['xg_away']:.2f}   likeliest {top[0]}-{top[1]} ({top[2]:.0%})   {f['kickoff_ist']} IST")
    proj = eng.projections(md)
    cols = ["name", "team", "pos", "price", "xpts", "p90", "p_start_sim", "p_goal", "p_assist", "p_potm", "day"]
    print("\nTop projected players\n", proj[cols].head(args.top).round(2).to_string(index=False))
    p = snapshot(eng, md)
    print(f"\nPre-deadline snapshot saved: {p}")


def cmd_advise(args):
    from .optimize import chips, policy, transfers
    from .optimize.squad import best_xi
    from .rules import free_transfers
    eng = _engine(args)
    md = args.md
    players = eng.players_for(md)
    squad = _read_squad(args.squad, players)
    horizon = [m for m in range(md, md + args.horizon) if m <= 8 or m <= md]
    E = eng.ev_matrix(horizon)
    names = players.set_index("id").name
    form = tuple(int(x) for x in args.formation.split("-")) if args.formation else None
    bx = best_xi(squad, players, E[md], form)
    cap, rep, table = policy.best_captain(eng.simulate(md), players, squad, bx["xi"], bx["bench"], md, E[md])
    print(f"\nBest XI ({bx['formation']}): {', '.join(names[p] for p in bx['xi'])}")
    print(f"Captain: {names[cap]} (chosen by switch-plan value)   Bench: {', '.join(names[p] for p in bx['bench'])}")
    for row in table:
        print(f"    captain {names[row['id']]:<24} set-and-forget {row['ev_passive']:.1f}   with plan {row['ev_policy']:.1f}")
    print(f"Expected: {rep.ev_passive:.1f} passive, {rep.ev_active:.1f} with the in-matchday policy")
    for r in rep.rules:
        print("  -", r["text"])
    ft = args.ft if args.ft is not None else free_transfers(md)[0]
    print("\nTransfer options (this matchday, planned over MD" + ",".join(map(str, horizon)) + ")")
    for o in transfers.options(players, E, squad, args.bank, ft, horizon, max_k=args.max_transfers):
        sell = ", ".join(names[p] for p in o.sell) or "-"
        buy = ", ".join(names[p] for p in o.buy) or "-"
        print(f"  {o.n_transfers} transfer(s), hits {o.hits}: OUT {sell} | IN {buy}   gain vs roll {o.gain_vs_roll:+.2f}")
    if md <= 8:
        tab = chips.chip_table(players, eng.ev_matrix(list(range(md, 9))), squad, list(range(md, 9)))
        print("\nChip values by matchday\n", tab.to_string(index=False))


def cmd_live(args):
    """After a day's games: captain switch and manual subs from realised points."""
    from .names import best_player_match
    from .optimize import policy
    from .optimize.squad import best_xi
    eng = _engine(args)
    md = args.md
    players = eng.players_for(md)
    squad = _read_squad(args.squad, players)
    E = eng.projections(md).set_index("id").xpts
    bx = best_xi(squad, players, E)
    xi = bx["xi"] if not args.xi else _read_squad(args.xi, players, n=11)
    captain = bx["captain"]
    if args.captain:
        captain = best_player_match(args.captain, dict(zip(players.name, players.id)), cutoff=75) or captain
    bench = [p for p in squad if p not in xi]
    pts = pd.read_csv(args.points)
    realised = {}
    for r in pts.itertuples():
        pid = getattr(r, "id", None) or best_player_match(r.name, dict(zip(players.name, players.id)), cutoff=75)
        if pid:
            realised[pid] = float(r.points)
    sent_off = set()
    for nm in (args.sent_off or "").split(","):
        if nm.strip():
            pid = best_player_match(nm.strip(), dict(zip(players.name, players.id)), cutoff=75)
            if pid:
                sent_off.add(pid)
    out = policy.live_decisions(eng.simulate(md), players, squad, xi, captain, bench, md, args.day, realised,
                                lineups_known=args.lineups_known, sent_off=sent_off)
    print(f"\nAfter day {args.day} (auto-sub cover still worth {out['cover']:.2f} pts):")
    for k, v in out.get("plans", {}).items():
        print(f"  plan {k:13s} {v:6.2f}{'  <- best' if k == out.get('choice') else ''}")
    for a in out["actions"]:
        print("  -", a["text"])


def cmd_ml(args):
    """Neural-network challenger: training data, training, and the UCL comparison."""
    from .ml import data as mld
    from .ml import train as mlt
    if args.action in ("data", "all"):
        got = mld.download()
        df = mld.build()
        print(f"ml data: {len(got)} files, {len(df):,} player-matches -> {mld.save(df)}")
    if args.action in ("train", "all"):
        out = mlt.run()
        for name in ("network", "linear"):
            t = out["results"][name]["test"]
            print(f"{name:8s} 2026/27 test: start log loss {t['start_ll']:.4f}, goals {t['goal_poisson_ll']:.4f}, "
                  f"assists {t['assist_poisson_ll']:.4f} (epochs {out['results'][name]['best_epoch']})")
        print(f"saved {mlt.MODEL}")
    if args.action in ("eval", "all-eval"):
        from .ml import evaluate
        evaluate.run(n_sims=getattr(args, "sims", None) or 6000)


def cmd_models(args):
    """Several models side by side: train the trees, grade every model, save deadline forecasts."""
    if args.action in ("train", "all"):
        from .ml import trees
        out = trees.run()
        for name in ("trees", "network", "linear"):
            if name in out["results"]:
                t = out["results"][name]["test"]
                print(f"{name:8s} 2026/27 test: start log loss {t['start_ll']:.4f}, goals {t['goal_poisson_ll']:.4f}, "
                      f"assists {t['assist_poisson_ll']:.4f}")
        print(f"saved {trees.MODEL}")
    if args.action in ("eval", "all"):
        from .compare import leaderboard
        mds = [int(x) for x in args.mds.split(",")] if args.mds else None
        out = leaderboard.run(mds=mds, n_sims=args.sims or 6000)
        print(f"leaderboard -> {leaderboard.OUT}: best by score {out['summary']['best']}, wins {out['summary']['wins']}")
    if args.action == "forecast":
        from .compare import forecast
        md = args.md if args.md else None
        w = forecast.run(md=md, managers=[args.manager] if args.manager else None, force=args.force,
                         n_sims=args.sims or 10000, window_hours=args.window)
        print("forecasts: " + (", ".join(w) if w else "nothing to write (deadline passed, or outside the window)"))


def cmd_calibrate(args):
    """Refit the model's constants on the game feed's season numbers (compare/calibrate.py)."""
    from .compare import calibrate
    rep = calibrate.run(apply=not args.dry_run)
    for pos, r in (rep.get("recoveries") or {}).items():
        print(f"recoveries {pos}: {r['recoveries']} in {r['minutes']:,} min; ratio fitted {r['fitted']}, in use {r['current']}"
              + (f" -> {r['new']}" if r.get("new") not in (None, r["current"]) else ""))
    for pos, r in (rep.get("assists") or {}).items():
        print(f"assists {pos}: {r['actual']} against {r['expected']} expected (x{r['ratio']}); multiplier in use {r['current']}"
              + (f" -> {r['new']}" if r.get("new") not in (None, r["current"]) else ""))
    if rep.get("slots"):
        print(f"starters per club over {rep['slots']['lineups']} line-ups: {rep['slots']['per_club']}")
    for r in rep.get("availability", []):
        print(f"MD{r['md']} flag {r['flag']}: {r['started']} of {r['players']} started")
    print(("applied: " + json.dumps(rep["changes"])) if rep.get("applied") else
          ("changes not applied (dry run): " + json.dumps(rep["changes"]) if rep.get("changes") else "no constant changed"))


def cmd_livecall(args):
    """Captain switch and manual subs for manager files, from the game feed's live points."""
    from .alerts.telegram import send
    from .report import livecall
    eng = _engine(args)
    if args.auto:
        for line in livecall.auto(eng, send=send):
            print(line)
        return
    files = sorted(livecall.MANAGERS.glob("*.yaml")) if args.all else [livecall.MANAGERS / f"{args.manager}.yaml"]
    for f in files:
        res = livecall.run(eng, f, md=args.md, after_day=args.after_day)
        print(res.get("message") or f"{f.stem}: {res.get('status')}")
        if args.send and res.get("message"):
            send(res["message"])


def cmd_replan(args):
    """Half-matchday re-plan: after day D, refresh the remaining games and decide captain/subs."""
    from .names import best_player_match
    from .optimize.squad import best_xi
    from .report import replan
    eng = _engine(args)
    md = args.md
    players = eng.players_for(md)
    squad = _read_squad(args.squad, players)
    E = eng.projections(md).set_index("id").xpts
    bx = best_xi(squad, players, E)
    xi = bx["xi"] if not args.xi else _read_squad(args.xi, players, n=11)
    captain = bx["captain"]
    if args.captain:
        captain = best_player_match(args.captain, dict(zip(players.name, players.id)), cutoff=75) or captain
    override = None
    if args.points:
        override = {}
        for r in pd.read_csv(args.points).itertuples():
            pid = getattr(r, "id", None) or best_player_match(r.name, dict(zip(players.name, players.id)), cutoff=75)
            if pid:
                override[pid] = float(r.points)
    out = replan.run(eng, md, args.after_day, squad, xi, captain, points_override=override,
                     lineups_known=args.lineups_known, freeze=not args.no_freeze, label=args.label)
    names = players.set_index("id").name
    print(f"\nMD{md} after day {args.after_day}: your XI scored {out['day_points']} on day {args.after_day} "
          f"(model refit through {eng.team_model.fitted_through})")
    for r in out["squad"]:
        tag = "C " if r["captain"] else ("  " if r["in_xi"] else "b ")
        val = f"{r['realised']:>3} pts" if r["realised"] is not None else f"exp {r['expected']:.1f} (start {r['p_start']:.0%})"
        print(f"  {tag}{r['name']:<24} {r['team']} {r['pos']} day {r['day']}  {val}{'  SENT OFF' if r['sent_off'] else ''}")
    d = out["decisions"]
    print(f"\nPlans (auto-sub cover worth {d['cover']:.2f}):")
    for k, v in d.get("plans", {}).items():
        print(f"  {k:13s} {v:6.2f}{'  <- best' if k == d.get('choice') else ''}")
    for a in d["actions"]:
        print("  -", a["text"])
    if out.get("snapshot"):
        print(f"\nDay-{args.after_day + 1} predictions frozen: data/runs/md{md}/{out['snapshot']}")


def cmd_grade(args):
    """Match-by-match grading of every frozen snapshot of a matchday (and retro re-forecasts)."""
    from .evaluate import grade
    eng = _engine(args)
    out = grade.grade_md(args.md, eng.fixtures)
    for g in out:
        print(f"\n== MD{g['md']} {g['label']} ({g['model_version']}, {g['created_at']})")
        for day, s in g["summary"].items():
            if not s:
                continue
            print(f"  day {day}: {s['correct']}/{s['n']} results, log loss {s['log_loss']} (base {s['log_loss_base']}), "
                  f"RPS {s['rps']} (base {s['rps_base']}), exact scores {s['exact']}, goals {s['goals']} vs xG {s['xg']}")
            print(f"         scorers in model's top 3 of their match: {s['scorer_top3_team']}/{s['scorers']} goals; "
                  f"POTM in top 3: {s['potm_in_top3']}/{s['potm_n']}; XI {s['xi_hits']}/{s['xi_of']}")
            for k in ("p_goal", "p_assist", "p_start"):
                if s.get(k):
                    print(f"         {k}: Brier skill {s[k]['skill']} (n={s[k]['n']}, events {s[k]['events']}, predicted {s[k]['predicted']})")
    (PROC / f"grading_md{args.md}.json").write_text(json.dumps(out, default=str))


def cmd_myteam(args):
    from .report import myteam
    out = myteam.build(_engine(args), args.live_md, args.next_md, args.after_day)
    if out.get("live"):
        d = out["live"]["decisions"]
        print(f"MD{args.live_md} live call: " + " | ".join(a["text"] for a in d["actions"]))
    n = out["next"]
    print(f"MD{n['md']}: {n['formation']}, captain {n['captain']}, {n['ev_policy']} expected with the captain plan")
    for t in n["transfers"]:
        print(f"  {t['n']} transfer(s): OUT {', '.join(t['sell']) or '-'} | IN {', '.join(t['buy']) or '-'}  gain {t['gain']:+}")


def cmd_review(args):
    """Post-matchday review: expected against actual, causes of misses, value of transfers, subs, captain."""
    from .report import review
    path = review.write(args.md, args.manager)
    print(open(path, encoding="utf-8").read())


def cmd_retro(args):
    from .report.export import retro_snapshot
    eng = _engine(args)
    print(retro_snapshot(eng, args.md, args.tag))


def cmd_lineup(args):
    from .ingest import lineups
    eng = _engine(args)
    rows = lineups.from_text(eng.players, args.team, args.start, args.bench or "")
    print(rows.to_string(index=False))
    print("saved:", lineups.write(args.md, rows))


def cmd_news(args):
    from .ingest import news
    eng = _engine(args)
    teams = sorted(set(eng.fixtures[eng.fixtures.md == args.md].home) | set(eng.fixtures[eng.fixtures.md == args.md].away))
    out = news.run(eng.players, teams, write=args.write)
    print(out[["name", "team", "status", "p_available", "confidence", "title"]].to_string(index=False) if len(out) else "no signals")


def cmd_results(args):
    from .evaluate import feedback
    print(json.dumps(feedback.run(args.md, Path(args.results), Path(args.players) if args.players else None), indent=2))


def cmd_dashboard(args):
    from .evaluate.backtest import backtest_team_model
    from .models.team_ratings import fit_kwargs
    from .report.export import dashboard_data, snapshot
    from .report.render import render
    out = Path(args.out) if args.out else ROOT / "data" / "runs" / "dashboard.html"
    if getattr(args, "rerender", False):                # the page again from the saved data: no simulation
        data = json.loads((PROC / "dashboard_data.json").read_text(encoding="utf-8"))
        render(data, out)
        if getattr(args, "public", False):
            print("public edition:", render(data, out.with_name("dashboard_public.html"), public=True))
        print("dashboard (re-rendered):", out)
        return
    eng = _engine(args)
    mds = _mds(args.mds)
    tm = settings()["team_model"]
    bt = {}
    for s in ("2024-25", "2025-26"):
        _, summ = backtest_team_model(eng.matches, s, **fit_kwargs(tm))
        bt[s] = summ
    data = dashboard_data(eng, mds, backtest=bt, standings=eng.league_table_projection())
    for md in mds:
        snapshot(eng, md)
    render(data, out)
    if getattr(args, "public", False):
        print("public edition:", render(data, out.with_name("dashboard_public.html"), public=True))
    (PROC / "dashboard_data.json").write_text(json.dumps(data))
    print("dashboard:", out)


def cmd_teamnews(args):
    """Register a predicted line-ups / injuries file for a matchday and widen the pool from it."""
    import shutil
    from .ingest import team_news
    src = Path(args.file)
    dst = PROC / f"news_md{args.md}.txt"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    news = team_news.parse(dst)
    print(f"MD{args.md}: {news.team.nunique()} clubs, {int((news.status == 'start').sum())} named starters, "
          f"{int((news.status == 'out').sum())} out, {int((news.status == 'doubt').sum())} doubtful, "
          f"{int((news.status == 'susp').sum())} suspended -> {dst}")
    import subprocess, sys
    subprocess.run([sys.executable, str(ROOT / "scripts" / "expand_pool.py"), "--md", str(args.md)], check=False)
    eng = _engine(args)
    n = team_news.load_for(args.md, eng.players)
    eng.players_for(args.md)
    log = eng._news.get(args.md, {}).get("log")
    if log is not None and len(log):
        log = log.assign(d=(log.p_start_after - log.p_start_before).abs()).sort_values("d", ascending=False)
        print(log.drop(columns="d").head(args.top).to_string(index=False))
    miss = n[(n.status == "start") & n.id.isna()]
    if len(miss):
        print(f"{len(miss)} named starters still unmatched:", ", ".join(f"{r.name} ({r.team})" for r in miss.itertuples()))


def cmd_players(args):
    eng = _engine(args)
    df = eng.players
    if args.search:
        df = df[df.name.str.contains(args.search, case=False) | (df.team == args.search.upper())]
    print(df[["id", "name", "team", "pos", "price", "p_start", "rate_source"]].to_string(index=False))


def cmd_schedule(args):
    from .scheduler import loop
    loop(once=args.once)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ufe", description="UCL Fantasy Engine")
    ap.add_argument("--as-of", dest="as_of", help="model date (default: today)")
    ap.add_argument("--sims", type=int, help="Monte Carlo draws per fixture")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("probe").set_defaults(fn=cmd_probe)
    s = sub.add_parser("sync")
    for flag in ("all", "history", "fixtures", "feed", "understat", "form", "results", "penalties"):
        s.add_argument(f"--{flag}", action="store_true")
    s.add_argument("--odds", type=int, metavar="MD", help="The Odds API (UFE_ODDS_API_KEY)")
    s.add_argument("--teamnews", metavar="MD|live", help="predicted XIs and absences from starting11.com (no key)")
    s.add_argument("--freeodds", metavar="MD|live", help="1X2 and goals-line prices from rg.org (no key)")
    s.add_argument("--apifootball", action="store_true", help="league form for non-Premier League players (UFE_API_FOOTBALL_KEY)")
    s.add_argument("--odds-urls", dest="odds_urls", help="with --freeodds MD: comma-separated rg.org article URLs (backfill)")
    s.add_argument("--lineups", type=int, metavar="MD", help="confirmed XIs from API-Football (UFE_API_FOOTBALL_KEY)")
    s.add_argument("--md", type=int)
    s.set_defaults(fn=cmd_sync)
    sub.add_parser("tune").set_defaults(fn=cmd_tune)
    b = sub.add_parser("backtest")
    b.add_argument("--seasons", default="2024-25,2025-26")
    b.set_defaults(fn=cmd_backtest)
    p = sub.add_parser("predict")
    p.add_argument("--md", type=int, required=True)
    p.add_argument("--top", type=int, default=25)
    p.set_defaults(fn=cmd_predict)
    a = sub.add_parser("advise")
    a.add_argument("--md", type=int, required=True)
    a.add_argument("--squad", required=True, help="CSV with name[,team] or id per row (15 rows)")
    a.add_argument("--bank", type=float, default=0.0)
    a.add_argument("--ft", type=int)
    a.add_argument("--formation")
    a.add_argument("--horizon", type=int, default=3)
    a.add_argument("--max-transfers", dest="max_transfers", type=int, default=3)
    a.set_defaults(fn=cmd_advise)
    lv = sub.add_parser("live")
    lv.add_argument("--md", type=int, required=True)
    lv.add_argument("--day", type=int, default=1)
    lv.add_argument("--squad", required=True)
    lv.add_argument("--xi")
    lv.add_argument("--captain")
    lv.add_argument("--points", required=True, help="CSV name|id, points for players who have played")
    lv.add_argument("--lineups-known", dest="lineups_known", action="store_true")
    lv.add_argument("--sent-off", dest="sent_off", help="comma-separated names of players sent off (they cannot be subbed)")
    lv.set_defaults(fn=cmd_live)
    ml = sub.add_parser("ml", help="neural-network challenger: data | train | all | eval")
    ml.add_argument("action", choices=["data", "train", "all", "eval"])
    ml.set_defaults(fn=cmd_ml)
    ca = sub.add_parser("calibrate", help="refit recovery ratios and assist split on the game feed's season numbers")
    ca.add_argument("--dry-run", action="store_true", help="report only; do not write params.json")
    ca.set_defaults(fn=cmd_calibrate)
    mo = sub.add_parser("models", help="model comparison: train (trees) | eval (leaderboard) | forecast | all")
    mo.add_argument("action", choices=["train", "eval", "forecast", "all"])
    mo.add_argument("--mds", help="eval: comma-separated matchdays (default: every matchday with actual XIs)")
    mo.add_argument("--md", type=int, help="forecast: matchday (default: the next deadline)")
    mo.add_argument("--manager", help="forecast: one manager file (default: all)")
    mo.add_argument("--force", action="store_true", help="forecast: write even after the deadline (marked as such)")
    mo.add_argument("--window", type=float, help="forecast: only within this many hours before the deadline")
    mo.add_argument("--sims", type=int)
    mo.set_defaults(fn=cmd_models)
    lc = sub.add_parser("livecall", help="manager files: captain switch + subs between matchday days (game-feed points)")
    lc.add_argument("--manager", default="zero")
    lc.add_argument("--all", action="store_true")
    lc.add_argument("--md", type=int)
    lc.add_argument("--after-day", dest="after_day", type=int)
    lc.add_argument("--auto", action="store_true", help="only between days; Telegram once per new call")
    lc.add_argument("--send", action="store_true", help="also send the call to Telegram")
    lc.set_defaults(fn=cmd_livecall)
    rp = sub.add_parser("replan", help="after a matchday's first day: refresh the rest, captain switch + subs")
    rp.add_argument("--md", type=int, required=True)
    rp.add_argument("--after-day", dest="after_day", type=int, default=1)
    rp.add_argument("--squad", required=True)
    rp.add_argument("--xi")
    rp.add_argument("--captain")
    rp.add_argument("--points", help="optional CSV name|id, points (the app's numbers override the event estimate)")
    rp.add_argument("--lineups-known", dest="lineups_known", action="store_true")
    rp.add_argument("--no-freeze", dest="no_freeze", action="store_true")
    rp.add_argument("--label", default="my squad")
    rp.set_defaults(fn=cmd_replan)
    gr = sub.add_parser("grade", help="grade frozen predictions match by match")
    gr.add_argument("--md", type=int, required=True)
    gr.set_defaults(fn=cmd_grade)
    mt = sub.add_parser("myteam", help="your squad (data/my/team.json): live call and next-matchday plan")
    mt.add_argument("--live-md", dest="live_md", type=int)
    mt.add_argument("--next-md", dest="next_md", type=int, required=True)
    mt.add_argument("--after-day", dest="after_day", type=int, default=1)
    mt.set_defaults(fn=cmd_myteam)
    rv = sub.add_parser("review", help="post-matchday review for a manager: expected vs actual, causes, decisions")
    rv.add_argument("--md", type=int, required=True)
    rv.add_argument("--manager", default="zero")
    rv.set_defaults(fn=cmd_review)
    rt = sub.add_parser("retro", help="re-forecast a played matchday with today's code (pre-match inputs only)")
    rt.add_argument("--md", type=int, required=True)
    rt.add_argument("--tag", required=True)
    rt.set_defaults(fn=cmd_retro)
    lu = sub.add_parser("lineup")
    lu.add_argument("--md", type=int, required=True)
    lu.add_argument("--team", required=True)
    lu.add_argument("--start", required=True)
    lu.add_argument("--bench")
    lu.set_defaults(fn=cmd_lineup)
    n = sub.add_parser("news")
    n.add_argument("--md", type=int, required=True)
    n.add_argument("--write", action="store_true")
    n.set_defaults(fn=cmd_news)
    tn = sub.add_parser("teamnews", help="load a predicted line-ups / injuries file (see data/seed/news/)")
    tn.add_argument("--md", type=int, required=True)
    tn.add_argument("--file", required=True, help="TEAM | XI (GK first, lines split by ;) | out | doubtful | suspended")
    tn.add_argument("--top", type=int, default=25)
    tn.set_defaults(fn=cmd_teamnews)
    r = sub.add_parser("results")
    r.add_argument("--md", type=int, required=True)
    r.add_argument("--results", required=True)
    r.add_argument("--players")
    r.set_defaults(fn=cmd_results)
    d = sub.add_parser("dashboard")
    d.add_argument("--mds", default="2-8")
    d.add_argument("--out")
    d.add_argument("--public", action="store_true", help="also write dashboard_public.html (no saved teams or mini-league)")
    d.add_argument("--rerender", action="store_true", help="rebuild the page from data/processed/dashboard_data.json")
    d.set_defaults(fn=cmd_dashboard)
    pl = sub.add_parser("players")
    pl.add_argument("--search")
    pl.set_defaults(fn=cmd_players)
    sc = sub.add_parser("schedule")
    sc.add_argument("--once", action="store_true")
    sc.set_defaults(fn=cmd_schedule)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
