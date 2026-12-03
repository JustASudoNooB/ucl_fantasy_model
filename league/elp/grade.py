"""Grade every ledger row whose match has finished, and write reports/summary.md.

For probability sources (model, market): ranked probability score, log loss, Brier, favourite hit,
over/under 2.5 and exact score. For Zero's picks: hit rate on the result and the exact score. Each
model miss gets a verdict (close / miss / upset) from the probability it gave the actual result, so
an upset the model rated 10% is told apart from a coin-flip it lost."""
from __future__ import annotations

import json

import pandas as pd

from . import ledger, scoring
from .config import LEAGUES, REPORTS
from .data import load, played_by_fixture, result_id


def grades() -> pd.DataFrame:
    led = pd.DataFrame(ledger.read())
    if led.empty:
        return led
    df = load()
    fx = played_by_fixture(df)
    res = df.set_index("id")
    rows, done = [], set()
    for r in led.itertuples():
        rid = result_id(r.id, fx)                       # the result may carry another date if the match moved
        if rid is None or (rid, r.source) in done:
            continue
        done.add((rid, r.source))
        hg, ag = int(res.loc[rid, "hg"]), int(res.loc[rid, "ag"])
        o = scoring.outcome(hg, ag)
        g = dict(id=r.id, league=r.league, date=rid.split("|", 2)[1], home=r.home, away=r.away, source=r.source,
                 result=f"{hg}-{ag}", outcome=o, pick=r.pick, hit=float(r.pick == o))
        if r.p_home not in ("", None) and not pd.isna(r.p_home):
            p = (float(r.p_home), float(r.p_draw), float(r.p_away))
            g.update(p_result=p["HDA".index(o)], rps=scoring.rps(p, o), logloss=scoring.logloss(p, o),
                     brier=scoring.brier(p, o), verdict=scoring.verdict(p, o))
        if r.p_over25 not in ("", None) and not pd.isna(r.p_over25):
            g["over_hit"] = float((float(r.p_over25) >= .5) == (hg + ag >= 3))
            g["btts_hit"] = float((float(r.p_btts) >= .5) == (hg > 0 and ag > 0))
        sp = r.top_score if r.source in ("model", "trees", "combined") else r.score_pick
        if isinstance(sp, str) and sp.strip():
            g["score_hit"] = float(sp.strip() == f"{hg}-{ag}")
        rows.append(g)
    return pd.DataFrame(rows)


def run() -> str:
    g = grades()
    REPORTS.mkdir(exist_ok=True)
    if g.empty:
        (REPORTS / "summary.md").write_text("# Graded predictions\n\nNothing graded yet: no recorded match has finished.\n")
        return "nothing to grade yet"
    g.to_csv(REPORTS / "grades.csv", index=False)
    cols = [c for c in ["hit", "rps", "logloss", "brier", "over_hit", "btts_hit", "score_hit"] if c in g]
    by_src = g.groupby("source")[cols].mean().round(3)
    by_src.insert(0, "n", g.groupby("source").size())
    by_lg = g[g.source == "model"].groupby("league")[cols].mean().round(3)
    lines = ["# Graded predictions", "",
             f"{g[g.source == 'model'].shape[0]} model forecasts graded, last result {g.date.max()}.",
             "Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).", "",
             "## By source", "", by_src.to_markdown(), ""]
    if not by_lg.empty:
        lines += ["## Model by league", "", by_lg.rename(index=lambda c: LEAGUES[c][0]).to_markdown(), ""]
    m = g[(g.source == "model") & g.verdict.notna()] if "verdict" in g else g.iloc[0:0]
    if not m.empty:
        vc = m.verdict.value_counts().reindex(["hit", "close", "miss", "upset"]).fillna(0).astype(int)
        lines += ["## Model verdicts", "", "hit: the favourite won. close: lost, but the result had 30% or more. "
                  "miss: 20-30%. upset: under 20%.", "", vc.to_frame("matches").to_markdown(), "",
                  "## Biggest upsets (lowest probability given to what happened)", ""]
        up = m.sort_values("p_result").head(10)
        lines += [f"- {r.date} {r.home} {r.result} {r.away}: result rated {r.p_result:.0%}" for r in up.itertuples()]
    from . import players                            # scorer forecasts, graded from the scorer lists
    sg = players.summary()
    if sg:
        lines += ["", "## Goalscorer forecasts", "",
                  f"{sg['n']} player forecasts in {sg['matches']} matches: {sg['scored']} scored against "
                  f"{sg['expected']} expected. Brier {sg['brier']} (season-rate baseline {sg['brier_base']}).", "",
                  pd.DataFrame(sg["calibration"]).to_markdown(index=False)]
    (REPORTS / "summary.md").write_text("\n".join(lines) + "\n")
    (REPORTS / "summary.json").write_text(json.dumps(dict(by_source=by_src.reset_index().to_dict("records")), indent=1))
    return f"graded {len(g)} ledger rows"
