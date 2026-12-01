"""python -m elp sync [--history] | predict [--hours 30] | grade | backtest | season-backtest [--sims] | season [--freeze] | history | site | daily"""
from __future__ import annotations

import argparse

from . import backtest, evaluate, grade, history, predict, season, site, sync


def main() -> None:
    ap = argparse.ArgumentParser(prog="elp")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync"); s.add_argument("--history", action="store_true")
    p = sub.add_parser("predict"); p.add_argument("--hours", type=int, default=30)
    sub.add_parser("grade")
    sub.add_parser("backtest")
    sb = sub.add_parser("season-backtest"); sb.add_argument("--sims", type=int, default=2000)
    se = sub.add_parser("season"); se.add_argument("--freeze", action="store_true"); se.add_argument("--sims", type=int, default=season.N)
    sub.add_parser("site")
    sub.add_parser("history")
    d = sub.add_parser("daily"); d.add_argument("--no-sync", action="store_true")
    a = ap.parse_args()
    if a.cmd == "sync":
        print(sync.run(history=a.history))
    elif a.cmd == "predict":
        print(predict.run(hours=a.hours))
    elif a.cmd == "grade":
        print(grade.run())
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
    elif a.cmd == "daily":
        if not a.no_sync:
            print(sync.run())
        print(grade.run())
        print(predict.run())


if __name__ == "__main__":
    main()
