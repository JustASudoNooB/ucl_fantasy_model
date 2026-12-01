"""Post-matchday review for a manager: what the model expected before the deadline against what
happened, player by player, with a cause for every big miss, the value of the transfers, the subs and
the captain, and how well the model's start and points forecasts did across the whole game.

Inputs are all files the scheduled runs already keep:
- data/runs/md{N}/snapshot.json: the last forecast frozen before the deadline (expected points,
  start probability per player);
- data/processed/feed_md_points.csv: the game's points per player per matchday;
- data/processed/feed_pre_md{N}.csv and feed_pre_md{N+1}.csv: season minutes before and after the
  matchday, so minutes played in it can be worked out;
- data/managers/{manager}.yaml, its md{N} record: the XI and captain confirmed at the deadline, the
  subs made between days, the transfers and the hit.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import yaml

from ..config import ROOT
from ..names import best_player_match

RUNS = ROOT / "data" / "runs"
PROC = ROOT / "data" / "processed"
MANAGERS = ROOT / "data" / "managers"


def _snapshot(md: int) -> pd.DataFrame:
    s = json.loads((RUNS / f"md{md}" / "snapshot.json").read_text(encoding="utf-8"))
    p = pd.DataFrame(s["players"])
    p.attrs["created_at"] = s.get("created_at")
    p.attrs["model_version"] = s.get("model_version")
    return p


def actuals(md: int, snap: pd.DataFrame) -> pd.DataFrame:
    """Points and minutes in matchday `md`, keyed by the snapshot's player ids."""
    pts = pd.read_csv(PROC / "feed_md_points.csv")
    pts = pts[pts.md == md][["feed_id", "points"]]
    post = PROC / f"feed_pre_md{md + 1}.csv"
    pre = PROC / f"feed_pre_md{md}.csv"
    names = pd.read_csv(post if post.exists() else PROC / "players_feed.csv")
    f = pts.merge(names[["feed_id", "name", "team"] + (["mins"] if "mins" in names else [])], on="feed_id", how="left")
    if pre.exists() and "mins" in f:
        p0 = pd.read_csv(pre)
        if "mins" in p0:
            f = f.merge(p0[["feed_id", "mins"]].rename(columns={"mins": "mins_before"}), on="feed_id", how="left")
            f["mins_md"] = (f.mins - f.mins_before).clip(lower=0)
    ids = []
    by_team = {t: dict(zip(g.name, g.id)) for t, g in snap.groupby("team")}
    for r in f.itertuples():
        ids.append(best_player_match(str(r.name), by_team.get(r.team, {}), cutoff=80) if isinstance(r.name, str) else None)
    f["id"] = ids
    keep = ["id", "points"] + (["mins_md"] if "mins_md" in f else [])
    return f.dropna(subset=["id"]).drop_duplicates("id")[keep].set_index("id")


def _ids(names, snap: pd.DataFrame) -> list[str]:
    pool = dict(zip(snap.name, snap.id))
    out = []
    for n in names or []:
        pid = best_player_match(str(n), pool, cutoff=75)
        if pid is None:
            raise ValueError(f"could not match '{n}' to a player in the MD snapshot")
        out.append(pid)
    return out


def cause(p_start: float, mins, actual: float, expected: float) -> str:
    """One label per player, from minutes first (did he play?), then points against expectation."""
    if mins is not None and not np.isnan(mins):
        if mins == 0:
            return "expected to start, did not play" if p_start >= 0.5 else "did not play"
        if mins < 60 and p_start >= 0.5:
            return "came on or went off early"
    elif actual == 0:
        return "did not play (no minutes data)"
    d = actual - expected
    if d >= 4:
        return "big return"
    if d <= -3:
        return "played, low return"
    return "about as expected"


def review(md: int, manager: str = "zero") -> dict:
    snap = _snapshot(md)
    by = snap.set_index("id")
    act = actuals(md, snap)
    cfg = yaml.safe_load((MANAGERS / f"{manager}.yaml").read_text(encoding="utf-8"))
    rec = cfg.get(f"md{md}") or {}
    if not rec.get("xi"):
        raise ValueError(f"data/managers/{manager}.yaml has no md{md} record with the deadline XI")
    xi, bench = _ids(rec["xi"], snap), _ids(rec.get("bench"), snap)
    s_out, s_in = _ids(rec.get("subs_out"), snap), _ids(rec.get("subs_in"), snap)
    cap = _ids([rec["captain"]], snap)[0]
    final = [p for p in xi if p not in s_out] + s_in
    pts = lambda p: float(act.points.get(p, 0.0))  # noqa: E731
    mins = lambda p: float(act.mins_md.get(p, np.nan)) if "mins_md" in act else np.nan  # noqa: E731
    exp = lambda p: float(by.xpts.get(p, 0.0))  # noqa: E731

    rows = []
    for p in xi + bench:
        role = ("subbed out" if p in s_out else "XI") if p in xi else ("subbed in" if p in s_in else "bench")
        e, a = exp(p), pts(p)
        rows.append(dict(id=p, name=by.name[p], pos=by.pos[p], role=role, captain=p == cap,
                         p_start=round(float(by.p_start_sim[p]), 2), expected=round(e, 1), minutes=mins(p),
                         points=a, diff=round(a - e, 1), cause=cause(float(by.p_start_sim[p]), mins(p), a, e)))
    tab = pd.DataFrame(rows)

    capm = 2
    total = sum(pts(p) for p in final) + (capm - 1) * pts(cap)
    deadline_total = sum(pts(p) for p in xi) + (capm - 1) * pts(cap)
    expected_xi = sum(exp(p) for p in xi) + (capm - 1) * exp(cap)
    best_cap = max(final, key=pts)
    tr = rec.get("transfers") or {}
    t_out, t_in = _ids(tr.get("out"), snap), _ids(tr.get("in"), snap)
    hit = abs(int(rec.get("hits", 0) or 0))          # points deducted, recorded as -4, -8, ...

    # the whole game: how good were the forecasts?
    g = snap.set_index("id")[["name", "team", "pos", "xpts", "p_start_sim"]].join(act, how="inner")
    played = g[g.points != 0]
    start = None
    if "mins_md" in g:
        edges = [0, .1, .3, .5, .7, .8, .9, 1.0]
        labels = [f"{round(100 * a)}-{round(100 * b)}%" for a, b in zip(edges, edges[1:])]
        g = g.assign(started=g.mins_md >= 60, band=pd.cut(g.p_start_sim, edges, labels=labels, include_lowest=True))
        start = (g.groupby("band", observed=True)
                 .agg(players=("name", "size"), predicted=("p_start_sim", "mean"), played_60=("started", "mean"))
                 .round(3).reset_index().assign(band=lambda d: d.band.astype(str)).to_dict("records"))
    out = dict(
        md=md, manager=cfg.get("name", manager), team_name=cfg.get("team_name"),
        forecast_made=snap.attrs.get("created_at"), model_version=snap.attrs.get("model_version"),
        points=total, reported_points=rec.get("reported_points"), hits=-hit,
        expected_deadline_xi=round(expected_xi, 1), deadline_xi_points=deadline_total,
        subs=dict(out=[by.name[p] for p in s_out], into=[by.name[p] for p in s_in],
                  gain=sum(pts(p) for p in s_in) - sum(pts(p) for p in s_out)),
        captain=dict(name=by.name[cap], points=pts(cap) * capm, best_in_final_xi=by.name[best_cap],
                     best_points=pts(best_cap) * capm),
        transfers=dict(out=[by.name[p] for p in t_out], into=[by.name[p] for p in t_in],
                       points_in=sum(pts(p) for p in t_in), points_out=sum(pts(p) for p in t_out),
                       expected_gain=round(sum(exp(p) for p in t_in) - sum(exp(p) for p in t_out), 1),
                       net=sum(pts(p) for p in t_in) - sum(pts(p) for p in t_out) - hit),
        bench_points_left=sum(pts(p) for p in (set(bench) - set(s_in)) | set(s_out)),
        players=tab.to_dict("records"),
        game=dict(players_with_points=int(len(played)),
                  mae_expected_points=round(float((played.points - played.xpts).abs().mean()), 2),
                  correlation=round(float(np.corrcoef(played.xpts, played.points)[0, 1]), 3),
                  start_calibration=start),
    )
    return out


def markdown(r: dict) -> str:
    t = pd.DataFrame(r["players"])
    t["minutes"] = t.minutes.map(lambda m: "" if pd.isna(m) else int(m))
    t["name"] = [n + (" (C)" if c else "") for n, c in zip(t.name, t.captain)]
    tr, sb, cp = r["transfers"], r["subs"], r["captain"]
    lines = [f"# MD{r['md']} review: {r['team_name'] or r['manager']}", "",
             f"{r['points']:.0f} points" + (f" (the app showed {r['reported_points']})" if r.get("reported_points") else "")
             + f"; the deadline XI was expected to score {r['expected_deadline_xi']}. Hit: {r['hits']} (off the overall total).", "",
             "## Decisions", "",
             f"- Transfers: {', '.join(tr['out']) or 'none'} out, {', '.join(tr['into']) or 'none'} in. "
             f"They scored {tr['points_in']:.0f} against {tr['points_out']:.0f} for the players sold; net {tr['net']:+.0f} after the hit "
             f"(expected {tr['expected_gain']:+.1f} before the hit).",
             f"- Subs between days: {', '.join(sb['out']) or 'none'} out, {', '.join(sb['into']) or 'none'} in: {sb['gain']:+.0f} points.",
             f"- Captain: {cp['name']}, {cp['points']:.0f} points. Best captain in hindsight: {cp['best_in_final_xi']} ({cp['best_points']:.0f}).",
             f"- Points left on the bench: {r['bench_points_left']:.0f}.", "",
             "## Players", "",
             t[["name", "pos", "role", "p_start", "minutes", "expected", "points", "diff", "cause"]].to_markdown(index=False), ""]
    g = r["game"]
    lines += ["## The model across the whole game", "",
              f"{g['players_with_points']} players scored or lost points. Expected points were off by {g['mae_expected_points']} "
              f"on average (correlation {g['correlation']}).", ""]
    if g.get("start_calibration"):
        lines += ["Start forecasts against players who played 60 minutes or more:", "",
                  pd.DataFrame(g["start_calibration"]).to_markdown(index=False), ""]
    return "\n".join(lines) + "\n"


def write(md: int, manager: str = "zero") -> str:
    r = review(md, manager)
    d = RUNS / f"md{md}"
    (d / f"review_{manager}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    (d / f"review_{manager}.md").write_text(markdown(r), encoding="utf-8")
    return str(d / f"review_{manager}.md")
