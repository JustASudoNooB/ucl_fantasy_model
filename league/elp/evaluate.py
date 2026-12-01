"""Season-table backtest: for past seasons, simulate the rest of the season from a past date using
only what was known then, and score the forecasts against how the season ended.

Scored per club: the title, a Champions League place, relegation (Brier score summed over the
clubs of a league, lower is better), and expected final points against actual final points (mean
absolute error). The no-skill baseline rates every club the same for the rest of the season (only
the table so far counts). Dates: 1 November, 1 January and 1 March of each past season.

`run()` writes reports/season_backtest.json. The scorer race cannot be backtested: the free data
has no past seasons' scorer lists.
"""
from __future__ import annotations

import json

import pandas as pd

from . import model, season as S
from .config import LEAGUES, REPORTS
from .data import load

DATES = ("11-01", "01-01", "03-01")        # 1 November, 1 January, 1 March
SEASONS = ("2024-25", "2025-26")


def _final(df: pd.DataFrame, league: str, season_id: str) -> pd.DataFrame:
    s = df[(df.league == league) & (df.season == season_id) & df.hg.notna()]
    teams = sorted(set(s.home) | set(s.away))
    t = S.table(s, teams)
    t["key"] = t.pts * 1e6 + (t.gf - t.ga + 500) * 1e3 + t.gf
    t["pos"] = t.key.rank(ascending=False, method="first").astype(int) - 1
    return t


def _date(season_id: str, md: str) -> str:
    y = int(season_id[:4])
    return f"{y if md >= '07-01' else y + 1}-{md}"


def score(sim: dict, final: pd.DataFrame) -> dict:
    k = len(final)
    rules = S.PLACES[sim["league"]]
    rows = []
    for t in sim["teams"]:
        pos = int(final.loc[t["team"], "pos"])
        rows.append(dict(title=(t["title"] - (pos == 0)) ** 2, ucl=(t["ucl"] - (pos < rules["ucl"])) ** 2,
                         down=(t["relegated"] - (pos >= k - rules["down"])) ** 2,
                         pts_err=abs(t["exp_points"] - float(final.loc[t["team"], "pts"]))))
    r = pd.DataFrame(rows)
    fav = max(sim["teams"], key=lambda t: t["title"])
    champ = final.index[final.pos == 0][0]
    p_champ = next(t["title"] for t in sim["teams"] if t["team"] == champ)
    return dict(title=r.title.sum(), ucl=r.ucl.sum(), down=r.down.sum(), points_mae=r.pts_err.mean(),
                favourite=fav["team"], p_favourite=fav["title"], champion=champ, p_champion=p_champ)


def run(sigmas=(0.0, 0.1, 0.2), n: int = 3000, quiet: bool = False) -> dict:
    df = load()
    rows = []
    for season_id in SEASONS:
        for lg in LEAGUES:
            final = _final(df, lg, season_id)
            if final.empty:
                continue
            for md in DATES:
                asof = _date(season_id, md)
                fit = model.fit(lg, df, asof, model.promoted_clubs(df, lg, season_id))
                kw = dict(n=n, season_id=season_id, with_scorers=False, fitted=fit)
                base = score(S.simulate(lg, df, asof, sigma=0.0, equal=True, **kw), final)
                rows.append(dict(season=season_id, league=lg, date=asof, variant="no-skill", **base))
                for sg in sigmas:
                    sim = S.simulate(lg, df, asof, sigma=sg, **kw)
                    rows.append(dict(season=season_id, league=lg, date=asof, variant=f"model sigma {sg}", **score(sim, final)))
    res = pd.DataFrame(rows)
    # Brier sums per league table, averaged over leagues and dates (per season and overall)
    res = res.round(4)
    summ = res.groupby("variant")[["title", "ucl", "down", "points_mae"]].mean().round(4)
    by_date = res.groupby(["variant", "date"])[["title", "ucl", "down", "points_mae"]].mean().round(4)
    out = dict(n_sims=n, dates=list(DATES), seasons=list(SEASONS),
               summary=summ.reset_index().to_dict("records"),
               by_season=res.groupby(["variant", "season"])[["title", "ucl", "down", "points_mae"]].mean().round(4).reset_index().to_dict("records"),
               by_date=by_date.reset_index().to_dict("records"),
               rows=res.to_dict("records"))
    if not quiet:
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / "season_backtest.json").write_text(json.dumps(out, indent=1))
    return out
