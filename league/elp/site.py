"""The league predictor's web page: league/site/index.html, rebuilt after every run.

One self-contained file (the data is embedded as JSON, no build step, no server): the final-table
forecasts, the next matches with the forecasts saved before kick-off, graded results, the scorer races,
the Golden Shoe and the track record. Kick-off times are shown in each viewer's own time zone.

    python -m elp site
"""
from __future__ import annotations

import json
import math
import re
from datetime import timezone
from pathlib import Path

import pandas as pd

from . import __version__, grade, ledger, predict, season
from .config import LEAGUES, REPORTS, ROOT
from .data import kickoff_utc, load

OUT = ROOT / "site" / "index.html"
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


def _iso(dt) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def collect() -> dict:
    df = load()
    seas = _json(REPORTS / "season.json")
    rows = ledger.read()
    by: dict[str, dict] = {}
    for r in rows:
        by.setdefault(r["id"], {})[r["source"]] = r
    g = grade.grades()
    graded = set(g.id) if not g.empty else set()
    now = ledger.now()

    def model_part(m):
        if m is None:
            return None
        return dict(p=[_num(m["p_home"]), _num(m["p_draw"]), _num(m["p_away"])],
                    xg=[_num(m["xg_home"], 2), _num(m["xg_away"], 2)], over=_num(m["p_over25"]),
                    btts=_num(m["p_btts"]), score=m.get("top_score") or None, made=m.get("made_at"))

    # matches with a saved forecast and no result yet, plus the next eight days of fixtures
    fixtures, seen = [], set()
    for mid, rec in by.items():
        m = rec.get("model")
        if m is None or mid in graded:
            continue
        ko = kickoff_utc(m["league"], m["date"], m["time"])
        fixtures.append(dict(id=mid, league=m["league"], ko=_iso(ko), home=m["home"], away=m["away"],
                             model=model_part(m), market=None if "market" not in rec else
                             [_num(rec["market"][k]) for k in ("p_home", "p_draw", "p_away")],
                             zero=(rec.get("zero") or {}).get("pick"), started=ko <= now))
        seen.add(mid)
    up = predict.upcoming(df, 8 * 24)
    for r in up.itertuples():
        if r.id not in seen:
            fixtures.append(dict(id=r.id, league=r.league, ko=_iso(r.ko), home=r.home, away=r.away,
                                 model=None, market=None, zero=None, started=False))
    fixtures.sort(key=lambda f: f["ko"])

    results = []
    if not g.empty:
        gm = g[g.source == "model"].copy()
        gm["ko"] = [kickoff_utc(r.league, r.date, by[r.id]["model"]["time"]) for r in gm.itertuples()]
        for r in gm.sort_values("ko", ascending=False).head(80).itertuples():
            rec = by.get(r.id, {})
            m, k, z = rec.get("model", {}), rec.get("market"), g[(g.id == r.id) & (g.source == "zero")]
            key = {"H": "p_home", "D": "p_draw", "A": "p_away"}[r.outcome]
            results.append(dict(id=r.id, league=r.league, ko=_iso(r.ko), home=r.home, away=r.away, result=r.result,
                                outcome=r.outcome, p=[_num(m.get("p_home")), _num(m.get("p_draw")), _num(m.get("p_away"))],
                                p_result=_num(r.p_result), verdict=r.verdict,
                                market=None if k is None else _num(k[key]),
                                zero=None if z.empty else dict(pick=z.iloc[0].pick, hit=bool(z.iloc[0].hit))))

    record = []
    if not g.empty:
        for src in ("model", "market", "zero"):
            d = g[g.source == src]
            if d.empty:
                continue
            record.append(dict(source=src, n=int(len(d)), hit=_num(d.hit.mean()),
                               rps=_num(d.rps.mean()) if "rps" in d and d.rps.notna().any() else None,
                               score_hit=_num(d.score_hit.mean()) if "score_hit" in d and d.score_hit.notna().any() else None))

    bt, sb = _json(REPORTS / "backtest.json"), _json(REPORTS / "season_backtest.json")
    backtest = {}
    if bt.get("vs_market"):
        gl = bt.get("goals", {})
        backtest = dict(n=bt["vs_market"]["n"], rps=bt["vs_market"]["rps_model"], rps_market=bt["vs_market"]["rps_market"],
                        seasons=[r["season"] for r in bt.get("by_season", [])],
                        over=gl.get("over25", {}).get("model", {}).get("brier"),
                        over_market=gl.get("over25", {}).get("vs_market", {}).get("market", {}).get("brier"),
                        over_base=gl.get("over25", {}).get("base_rate", {}).get("brier"),
                        btts=gl.get("btts", {}).get("model", {}).get("brier"), btts_base=gl.get("btts", {}).get("base_rate", {}).get("brier"),
                        score=gl.get("scoreline", {}).get("model_logloss"), score_base=gl.get("scoreline", {}).get("base_logloss"),
                        score_hit=gl.get("scoreline", {}).get("top_score_hit"))
    want = f"model sigma {season.SIGMA}"
    summ = {r["variant"]: r for r in sb.get("summary", [])}
    if want in summ and "no-skill" in summ:
        backtest["tables"] = dict(model=summ[want], base=summ["no-skill"], seasons=sb.get("seasons"))

    leagues = []
    for lg in seas.get("leagues", []):
        code = lg["league"]
        teams = [dict(name=t["team"], short=short(t["team"]), played=t["played"], points=t["points"], gd=t["gd"],
                      exp=t["exp_points"], title=t["title"], ucl=t["ucl"], down=t["relegated"], playoff=t.get("playoff", 0),
                      pos=t["positions"]) for t in lg["teams"]]
        scorers = [dict(player=s["player"], club=short(s["team"]), goals=s["goals"], exp=s["exp_goals"], win=s["top_scorer"])
                   for s in lg.get("scorers", [])[:12]]
        leagues.append(dict(code=code, name=LONG.get(code, lg["name"]), played=lg["played"], left=lg["left"],
                            ucl_places=lg["ucl_places"], down_places=lg["relegation_places"],
                            playoff_places=lg.get("playoff_places", 0), teams=teams, scorers=scorers))
    shoe = [dict(player=s["player"], club=short(s["team"]), league=s["league"], exp=s["exp_goals"], win=s["win"])
            for s in seas.get("golden_shoe", [])[:12]]
    names = {c: LONG.get(c, v[0]) for c, v in LEAGUES.items()}
    for f in fixtures + results:
        f["home_s"], f["away_s"] = short(f["home"]), short(f["away"])
    return dict(version=__version__, made_at=seas.get("made_at"), built_at=_iso(now), sims=seas.get("sims"),
                leagues=leagues, names=names, fixtures=fixtures, results=results, record=record,
                backtest=backtest, golden_shoe=shoe)


def build(path: Path = OUT) -> str:
    data = json.dumps(collect(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.replace("__DATA__", data), encoding="utf-8")
    return f"site -> {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)"


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Euro League Predictor</title>
<meta name="description" content="Forecasts for every Premier League, La Liga, Bundesliga, Serie A and Ligue 1 match and season race, saved before kick-off and graded after.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700&family=Inter:wght@400;500;600&display=swap">
<style>
:root {
  --paper: #f2f4f7; --surface: #ffffff; --ink: #142033; --muted: #5a6880; --line: #d9dfe8; --soft: #e9edf3;
  --cobalt: #2f5bd3; --heat: #2f5bd3; --gold: #a8740a; --red: #c23440; --amber: #c27a12; --green: #2f8a57;
  --draw: #aab4c3; --away: #7a4fc4;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #0d1420; --surface: #131c2b; --ink: #e6ecf5; --muted: #93a0b5; --line: #253247; --soft: #1a2536;
    --cobalt: #7c9cff; --heat: #6d8ff5; --gold: #e0b341; --red: #f06a74; --amber: #e8a043; --green: #57c38a;
    --draw: #556378; --away: #b391f0;
    color-scheme: dark;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; background: var(--paper); color: var(--ink);
  font: 15px/1.5 Inter, "Segoe UI", system-ui, -apple-system, sans-serif;
  font-variant-numeric: tabular-nums;
}
a { color: var(--cobalt); }
.wrap {
  max-width: 1120px; margin: 0 auto;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px));
}
header.top { padding-block: 28px 8px; }
.brand { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 20px; }
h1, h2, .tab, .club, .big {
  font-family: "Barlow Condensed", "Arial Narrow", sans-serif; font-weight: 700; letter-spacing: .01em;
}
h1 { font-size: clamp(34px, 6vw, 52px); line-height: 1; margin: 0; }
.brand a { font-weight: 500; text-decoration: none; }
.brand a:hover { text-decoration: underline; }
.lede { max-width: 62ch; color: var(--muted); margin: 10px 0 0; }
.stamp { color: var(--muted); font-size: 13px; margin: 6px 0 0; }
nav.tabs {
  position: sticky; top: 0; z-index: 5; background: var(--paper);
  border-bottom: 1px solid var(--line); margin-top: 18px;
}
nav.tabs .row { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; }
nav.tabs .row::-webkit-scrollbar { display: none; }
.tab {
  appearance: none; border: 0; background: none; color: var(--muted); cursor: pointer;
  font-size: 21px; padding: 10px 12px 8px; border-bottom: 3px solid transparent; white-space: nowrap;
}
.tab[aria-pressed="true"] { color: var(--ink); border-bottom-color: var(--cobalt); }
.tab:focus-visible, button:focus-visible, a:focus-visible { outline: 2px solid var(--cobalt); outline-offset: 2px; }
section { padding-block: 26px 4px; }
h2 { font-size: 28px; line-height: 1.1; margin: 0 0 4px; text-wrap: balance; }
.sub { color: var(--muted); margin: 0 0 14px; max-width: 70ch; }
.scroll { overflow-x: auto; -webkit-overflow-scrolling: touch; border: 1px solid var(--line); border-radius: 10px; background: var(--surface); }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px 10px; text-align: right; white-space: nowrap; border-bottom: 1px solid var(--soft); }
th { font-weight: 600; color: var(--muted); font-size: 12.5px; background: var(--surface); }
tbody tr:last-child td { border-bottom: 0; }
td.l, th.l { text-align: left; }
td.club { font-size: 18px; font-weight: 600; text-align: left; position: sticky; left: 0; background: var(--surface); }
th.club-h { position: sticky; left: 0; z-index: 1; }
td.rank { color: var(--muted); width: 2.5em; }
.pct-title { color: var(--gold); font-weight: 600; }
.pct-ucl { color: var(--cobalt); font-weight: 600; }
.pct-down { color: var(--red); font-weight: 600; }
.zero { color: var(--muted); font-weight: 400; }
td.heat { padding: 6px 10px 6px 14px; }
.strip { display: grid; grid-auto-flow: column; grid-auto-columns: 15px; gap: 2px; }
.strip i { display: block; height: 18px; border-radius: 2px; }
.strip.head i { height: auto; font-style: normal; font-size: 10.5px; color: var(--muted); text-align: center; border-top: 3px solid transparent; padding-top: 2px; }
.strip.head i.z-ucl { border-top-color: var(--cobalt); }
.strip.head i.z-down { border-top-color: var(--red); }
.strip.head i.z-po { border-top-color: var(--amber); }
.key { display: flex; flex-wrap: wrap; gap: 6px 18px; color: var(--muted); font-size: 13px; margin: 10px 2px 0; }
.key b { display: inline-block; width: 18px; height: 3px; vertical-align: middle; margin-right: 6px; }
.matches { display: grid; gap: 10px; }
.match {
  display: grid; grid-template-columns: 112px minmax(0, 1fr) minmax(0, 1.3fr); gap: 6px 18px; align-items: center;
  background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px;
}
.when { color: var(--muted); font-size: 13px; line-height: 1.3; }
.when b { display: block; color: var(--ink); font-weight: 600; font-size: 14px; }
.teams { font-family: "Barlow Condensed", "Arial Narrow", sans-serif; font-weight: 700; font-size: 21px; line-height: 1.15; }
.teams .v { color: var(--muted); font-weight: 600; font-size: 16px; padding: 0 4px; }
.lg { display: block; font-family: Inter, sans-serif; font-weight: 500; font-size: 12px; color: var(--muted); }
.bar { display: flex; height: 10px; border-radius: 5px; overflow: hidden; background: var(--soft); }
.bar span { display: block; height: 100%; }
.bar .h { background: var(--cobalt); } .bar .d { background: var(--draw); } .bar .a { background: var(--away); }
.probs { display: flex; justify-content: space-between; gap: 8px; font-size: 13px; margin-top: 5px; }
.probs .pa { text-align: right; }
.probs strong { font-weight: 600; }
.meta { color: var(--muted); font-size: 12.5px; margin-top: 4px; }
.wait { color: var(--muted); font-size: 13.5px; }
.res { display: grid; grid-template-columns: 112px minmax(0, 1fr) auto; gap: 4px 18px; align-items: center;
  background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 10px 14px; }
.score { font-family: "Barlow Condensed", "Arial Narrow", sans-serif; font-weight: 700; font-size: 21px; }
.score .s { padding: 0 6px; }
.verdict { font-size: 12.5px; font-weight: 600; border-radius: 999px; padding: 3px 10px; border: 1.5px solid currentColor; white-space: nowrap; }
.v-hit { color: var(--green); } .v-close { color: var(--muted); } .v-miss { color: var(--amber); } .v-upset { color: var(--red); }
.empty { background: var(--surface); border: 1px dashed var(--line); border-radius: 10px; padding: 16px; color: var(--muted); }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 26px; }
.big { font-size: 40px; line-height: 1; }
.facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 10px; margin-bottom: 14px; }
.fact { background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 12px 14px; }
.fact p { margin: 6px 0 0; color: var(--muted); font-size: 13.5px; }
footer { color: var(--muted); font-size: 13px; padding-block: 36px 44px; }
footer p { margin: 4px 0; max-width: 90ch; }
.two > div { min-width: 0; }
@media (max-width: 760px) {
  .two { grid-template-columns: 1fr; }
  .match { grid-template-columns: minmax(0, 1fr); }
  .res { grid-template-columns: minmax(0, 1fr) auto; }
  .match .when, .res .when { grid-column: 1 / -1; display: flex; gap: 8px; }
  .match .when b, .res .when b { display: inline; }
  .match .pick, .match .wait { grid-column: 1 / -1; }
  .res .verdict { justify-self: end; }
  nav.tabs .row { flex-wrap: wrap; column-gap: 2px; }
  .tab { font-size: 19px; padding: 8px 8px 6px; }
  .strip { grid-auto-columns: 12px; }
}
</style>
</head>
<body>
<header class="top wrap">
  <div class="brand">
    <h1>Euro League Predictor</h1>
    <a href="../">UCL Fantasy Engine</a>
  </div>
  <p class="lede">Forecasts for every Premier League, La Liga, Bundesliga, Serie A and Ligue 1 match, saved before kick-off and graded after the final whistle, plus the title, Champions League and relegation races and the scorer races.</p>
  <p class="stamp" id="stamp"></p>
</header>
<nav class="tabs" aria-label="League"><div class="wrap row" id="tabs"></div></nav>
<main class="wrap">
  <section id="table-sec">
    <h2 id="table-h"></h2>
    <p class="sub" id="table-sub"></p>
    <div class="scroll"><table id="table"></table></div>
    <div class="key" id="key"></div>
  </section>
  <section>
    <h2>Next matches</h2>
    <p class="sub">Each forecast is saved about a day before kick-off and never changed afterwards. Times are in your time zone.</p>
    <div class="matches" id="next"></div>
  </section>
  <section>
    <h2>Results against the forecast</h2>
    <p class="sub">The chance the model gave to what actually happened. Close: the result had 30% or more. Miss: 20-30%. Upset: under 20%.</p>
    <div class="matches" id="results"></div>
  </section>
  <section class="two">
    <div>
      <h2 id="scorers-h">Top scorer race</h2>
      <p class="sub">Goals so far, the expected total by the end of the season, and the chance of finishing top.</p>
      <div class="scroll"><table id="scorers"></table></div>
    </div>
    <div>
      <h2>Golden Shoe</h2>
      <p class="sub">Across the five leagues, where every goal counts the same.</p>
      <div class="scroll"><table id="shoe"></table></div>
    </div>
  </section>
  <section>
    <h2>How accurate is it</h2>
    <p class="sub" id="acc-sub"></p>
    <div id="record"></div>
    <div class="facts" id="facts"></div>
  </section>
</main>
<footer class="wrap">
  <p>Probabilities, not promises, and not betting advice. The model is a Dixon-Coles team model per league that learns from goals and shots on target; each season is simulated <span id="sims"></span> times.</p>
  <p>Data: fixtures and results from <a href="https://github.com/openfootball" target="_blank" rel="noopener">openfootball</a> and <a href="https://www.football-data.co.uk" target="_blank" rel="noopener">football-data.co.uk</a>, which also supplies shots and bookmakers' odds. Top scorers: football data provided by the <a href="https://www.football-data.org" target="_blank" rel="noopener">Football-Data.org</a> API.</p>
</footer>
<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  const D = JSON.parse(document.getElementById("data").textContent);
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (p) => p == null ? "" : (p >= 0.995 ? ">99%" : p > 0 && p < 0.005 ? "<1%" : Math.round(p * 100) + "%");
  const cls = (p, c) => (p == null || p < 0.005) ? "zero" : c;
  const day = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short" });
  const hm = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
  const store = {
    get(k) { try { return localStorage.getItem("elp:" + k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem("elp:" + k, v); } catch (e) { /* storage unavailable */ } }
  };
  const codes = D.leagues.map((l) => l.code);
  const short = { "en.1": "en", "es.1": "es", "de.1": "de", "it.1": "it", "fr.1": "fr" };
  const fromHash = () => codes.find((c) => short[c] === location.hash.slice(1));
  let cur = fromHash() || (codes.includes(store.get("league")) ? store.get("league") : codes[0]);

  if (D.made_at) {
    const t = new Date(D.made_at);
    $("#stamp").textContent = "Updated " + day.format(t) + ", " + hm.format(t) + " (your time). Model v" + D.version + ".";
  }
  $("#sims").textContent = (D.sims || 10000).toLocaleString();

  function tabs() {
    $("#tabs").innerHTML = D.leagues.map((l) =>
      `<button class="tab" type="button" data-c="${l.code}" aria-pressed="${l.code === cur}">${esc(l.name)}</button>`).join("");
    document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => {
      cur = b.dataset.c; store.set("league", cur);
      history.replaceState(null, "", "#" + short[cur]);
      render();
    }));
  }

  function table(L) {
    const k = L.teams.length, n = L.teams.reduce((s, t) => s + t.pos.reduce((a, b) => a + b, 0), 0) / k;
    const fav = L.teams.slice().sort((a, b) => b.title - a.title)[0];
    $("#table-h").textContent = L.name + ": who finishes where";
    $("#table-sub").textContent = fav ? `${fav.short} are ${pct(fav.title)} to win the title. ${L.left} of ${L.played + L.left} matches left; clubs sorted by expected final points.` : "";
    const zone = (i) => i < L.ucl_places ? "z-ucl" : i >= k - L.down_places ? "z-down" : (i >= k - L.down_places - L.playoff_places ? "z-po" : "");
    const head = Array.from({ length: k }, (_, i) => `<i class="${zone(i)}">${i + 1}</i>`).join("");
    let h = `<thead><tr><th></th><th class="l club-h">Club</th><th>Title</th><th>Top ${L.ucl_places}</th><th>Relegated</th><th>Exp. points</th><th>Now</th><th class="l heat" aria-label="Chance of each finishing position"><span class="strip head">${head}</span></th></tr></thead><tbody>`;
    L.teams.forEach((t, r) => {
      const cells = t.pos.map((c, i) => {
        const p = c / n;
        const a = p < 0.005 ? 0 : Math.round(12 + 88 * Math.sqrt(p));
        return `<i title="${esc(t.short)}, ${i + 1}: ${pct(p)}" style="background:${a ? `color-mix(in oklab, var(--heat) ${a}%, var(--surface))` : "var(--soft)"}"></i>`;
      }).join("");
      h += `<tr><td class="rank">${r + 1}</td><td class="club" title="${esc(t.name)}">${esc(t.short)}</td>
        <td class="${cls(t.title, "pct-title")}">${pct(t.title) || "0%"}</td><td class="${cls(t.ucl, "pct-ucl")}">${pct(t.ucl) || "0%"}</td>
        <td class="${cls(t.down, "pct-down")}">${pct(t.down) || "0%"}</td><td>${t.exp.toFixed(0)}</td>
        <td class="zero">${t.points} pts in ${t.played}</td><td class="heat"><span class="strip">${cells}</span></td></tr>`;
    });
    $("#table").innerHTML = h + "</tbody>";
    const po = L.playoff_places ? `<span><b style="background:var(--amber)"></b>Relegation play-off</span>` : "";
    $("#key").innerHTML = `<span><b style="background:var(--cobalt)"></b>Champions League places</span>${po}<span><b style="background:var(--red)"></b>Relegation</span><span>Numbered squares: the chance of each finishing position; darker is likelier.</span>`;
  }

  const when = (iso) => { const t = new Date(iso); return `<div class="when"><b>${day.format(t)}</b>${hm.format(t)}</div>`; };
  const teams = (f, lg) => `<div class="teams">${esc(f.home_s)}<span class="v">v</span>${esc(f.away_s)}${lg ? `<span class="lg">${esc(D.names[f.league])}</span>` : ""}</div>`;

  function nextMatches(L) {
    const list = D.fixtures.filter((f) => f.league === L.code).slice(0, 14);
    if (!list.length) { $("#next").innerHTML = `<div class="empty">No ${esc(L.name)} fixtures in the next eight days.</div>`; return; }
    $("#next").innerHTML = list.map((f) => {
      if (!f.model) return `<div class="match">${when(f.ko)}${teams(f)}<div class="wait">Forecast saved about a day before kick-off.</div></div>`;
      const [h, d, a] = f.model.p, m = f.market;
      const mk = m ? `Bookmakers: ${pct(m[0])}, ${pct(m[1])}, ${pct(m[2])}.` : "";
      const live = f.started ? " Kicked off; graded once the result is in." : "";
      return `<div class="match">${when(f.ko)}${teams(f)}<div class="pick">
        <div class="bar" role="img" aria-label="Home ${pct(h)}, draw ${pct(d)}, away ${pct(a)}"><span class="h" style="width:${h * 100}%"></span><span class="d" style="width:${d * 100}%"></span><span class="a" style="width:${a * 100}%"></span></div>
        <div class="probs"><span><strong>${pct(h)}</strong> ${esc(f.home_s)}</span><span><strong>${pct(d)}</strong> draw</span><span class="pa"><strong>${pct(a)}</strong> ${esc(f.away_s)}</span></div>
        <div class="meta">Expected goals ${f.model.xg[0].toFixed(1)}-${f.model.xg[1].toFixed(1)}. Likeliest score ${esc(f.model.score)}. Over 2.5 goals ${pct(f.model.over)}. ${mk}${live}</div>
      </div></div>`;
    }).join("");
  }

  function results(L) {
    const list = D.results.filter((r) => r.league === L.code).slice(0, 12);
    if (!list.length) { $("#results").innerHTML = `<div class="empty">Nothing graded yet. The record starts with the first ${esc(L.name)} match forecast after 1 December 2026.</div>`; return; }
    $("#results").innerHTML = list.map((r) => {
      const [hg, ag] = r.result.split("-");
      const vd = r.verdict || "hit";
      const zp = r.zero ? ({ H: r.home_s, D: "a draw", A: r.away_s }[r.zero.pick] || r.zero.pick) : "";
      const z = r.zero ? ` Zero picked ${esc(zp)}: ${r.zero.hit ? "right" : "wrong"}.` : "";
      const mk = r.market != null ? ` Bookmakers: ${pct(r.market)}.` : "";
      return `<div class="res">${when(r.ko)}<div><div class="score">${esc(r.home_s)}<span class="s">${hg}-${ag}</span>${esc(r.away_s)}</div>
        <div class="meta">Model gave this result ${pct(r.p_result)}.${mk}${z}</div></div><span class="verdict v-${vd}">${vd}</span></div>`;
    }).join("");
  }

  function scorers(L) {
    $("#scorers-h").textContent = L.name + " top scorer race";
    $("#scorers").innerHTML = `<thead><tr><th class="l">Player</th><th class="l">Club</th><th>Goals</th><th>By May</th><th>Top scorer</th></tr></thead><tbody>` +
      (L.scorers.length ? L.scorers.map((s) => `<tr><td class="l">${esc(s.player)}</td><td class="l zero">${esc(s.club)}</td><td>${s.goals}</td><td>${s.exp.toFixed(1)}</td><td class="${cls(s.win, "pct-title")}">${pct(s.win) || "0%"}</td></tr>`).join("")
        : `<tr><td class="l zero" colspan="5">No scorer data yet.</td></tr>`) + "</tbody>";
  }

  function shoe() {
    $("#shoe").innerHTML = `<thead><tr><th class="l">Player</th><th class="l">Club</th><th>By May</th><th>Chance</th></tr></thead><tbody>` +
      D.golden_shoe.map((s) => `<tr><td class="l">${esc(s.player)}</td><td class="l zero">${esc(s.club)}, ${esc(s.league)}</td><td>${s.exp.toFixed(1)}</td><td class="${cls(s.win, "pct-title")}">${pct(s.win) || "0%"}</td></tr>`).join("") + "</tbody>";
  }

  function accuracy() {
    const B = D.backtest || {};
    const rec = D.record || [];
    const label = { model: "Model", market: "Bookmakers", zero: "Zero's picks" };
    if (rec.length) {
      $("#acc-sub").textContent = "Every graded forecast this season, then the backtest on past seasons. Lower is better for RPS (ranked probability score).";
      $("#record").innerHTML = `<div class="scroll" style="margin-bottom:14px"><table><thead><tr><th class="l">Forecaster</th><th>Matches</th><th>Favourite or pick right</th><th>RPS</th><th>Exact score right</th></tr></thead><tbody>` +
        rec.map((r) => `<tr><td class="l">${label[r.source] || esc(r.source)}</td><td>${r.n}</td><td>${pct(r.hit)}</td><td>${r.rps == null ? "" : r.rps.toFixed(4)}</td><td>${r.score_hit == null ? "" : pct(r.score_hit)}</td></tr>`).join("") + "</tbody></table></div>";
    } else {
      $("#acc-sub").textContent = "No match graded yet this season, so these are backtest results: past matches forecast with only what was known before each one. Lower is better.";
    }
    const f = [];
    if (B.rps != null) f.push(`<div class="fact"><div class="big">${B.rps.toFixed(4)}</div><p>Match result RPS over ${B.n.toLocaleString()} matches (${(B.seasons || []).join(" and ")}). The bookmakers' closing odds scored ${B.rps_market.toFixed(4)}.</p></div>`);
    if (B.over != null) f.push(`<div class="fact"><div class="big">${B.over.toFixed(4)}</div><p>Over 2.5 goals, Brier score. Closing over/under odds ${B.over_market.toFixed(4)}; league base rate ${B.over_base.toFixed(4)}.</p></div>`);
    if (B.score != null) f.push(`<div class="fact"><div class="big">${pct(B.score_hit)}</div><p>Likeliest score was the actual score. Exact-score log loss ${B.score.toFixed(3)} against ${B.score_base.toFixed(3)} for base rates.</p></div>`);
    if (B.tables) f.push(`<div class="fact"><div class="big">${B.tables.model.title.toFixed(3)}</div><p>Title forecasts made on 1 Nov, 1 Jan and 1 Mar of ${(B.tables.seasons || []).join(" and ")}, Brier score. Rating every club the same scored ${B.tables.base.title.toFixed(3)}; final points were off by ${B.tables.model.points_mae.toFixed(1)} per club against ${B.tables.base.points_mae.toFixed(1)}.</p></div>`);
    $("#facts").innerHTML = f.join("");
  }

  function render() {
    const L = D.leagues.find((l) => l.code === cur) || D.leagues[0];
    if (!L) return;
    document.querySelectorAll(".tab").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.c === L.code)));
    table(L); nextMatches(L); results(L); scorers(L);
  }

  window.addEventListener("hashchange", () => { const c = fromHash(); if (c) { cur = c; render(); } });
  tabs(); shoe(); accuracy(); render();
})();
</script>
</body>
</html>
"""
