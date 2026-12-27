"""python -m elp sync [--history] | learn [--force|--rebuild] | predict [--hours 30] | grade | scoreboard | backtest | season-backtest [--sims] | season [--freeze] | history | site | daily
                | trivia [--days 7] [--dry-run] [--show]"""
from __future__ import annotations

import argparse

from . import backtest, ensemble, evaluate, grade, history, predict, scoreboard, season, site, sync, trivia


def main() -> None:
    ap = argparse.ArgumentParser(prog="elp")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync"); s.add_argument("--history", action="store_true")
    p = sub.add_parser("predict"); p.add_argument("--hours", type=int, default=30)
    sub.add_parser("grade")
    sub.add_parser("scoreboard", help="the model against the bookmakers, with an error range")
    sub.add_parser("fpl-sync", help="Premier League player data: FPL archive and live API (GitHub Actions)")
    le = sub.add_parser("learn", help="after new results: extend the out-of-sample record, refit weights, retrain trees")
    le.add_argument("--force", action="store_true"); le.add_argument("--rebuild", action="store_true")
    sub.add_parser("backtest")
    sb = sub.add_parser("season-backtest"); sb.add_argument("--sims", type=int, default=2000)
    se = sub.add_parser("season"); se.add_argument("--freeze", action="store_true"); se.add_argument("--sims", type=int, default=season.N)
    sub.add_parser("site")
    sub.add_parser("history")
    d = sub.add_parser("daily"); d.add_argument("--no-sync", action="store_true")
    t = sub.add_parser("trivia", help="build the next days' trivia questions and upload them to the game database")
    t.add_argument("--days", type=int, default=trivia.DAYS_AHEAD)
    t.add_argument("--dry-run", action="store_true", help="build without uploading")
    t.add_argument("--show", action="store_true", help="print the questions (local runs only)")
    a = ap.parse_args()
    if a.cmd == "sync":
        print(sync.run(history=a.history))
    elif a.cmd == "predict":
        print(predict.run(hours=a.hours))
    elif a.cmd == "fpl-sync":
        from . import fpl
        print(fpl.sync())
    elif a.cmd == "learn":
        if a.rebuild:
            ensemble.OOS.unlink(missing_ok=True)
        print(ensemble.learn_run(force=a.force or a.rebuild))
    elif a.cmd == "grade":
        print(grade.run())
    elif a.cmd == "scoreboard":
        print(scoreboard.run())
    elif a.cmd == "season":
        print(season.run(n=a.sims, freeze=True if a.freeze else None))
    elif a.cmd == "backtest":
        o = backtest.run()
        for r in o["by_season"]:
            print(r)
    elif a.cmd == "season-backtest":
        o = evaluate.run(sigmas=(season.SIGMA,), n=a.sims)
        for r in o["summary"]:
            print(r)
    elif a.cmd == "site":
        print(site.build())
    elif a.cmd == "history":
        print(history.run())
    elif a.cmd == "trivia":
        trivia.run(days=a.days, dry=a.dry_run, show=a.show)
    elif a.cmd == "daily":
        if not a.no_sync:
            print(sync.run())
        print(grade.run())
        print(predict.run())


if __name__ == "__main__":
    main()
