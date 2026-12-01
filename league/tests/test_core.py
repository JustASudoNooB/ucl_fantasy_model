import numpy as np
import pandas as pd

from elp import ledger, model, scoring


def _toy():
    rows = []
    rng = np.random.default_rng(0)
    teams = ["Strong", "Mid", "Weak", "Mid2"]
    rate = {"Strong": 2.2, "Mid": 1.3, "Mid2": 1.3, "Weak": 0.7}
    d = pd.Timestamp("2025-08-01")
    for k in range(40):
        for h in teams:
            for a in teams:
                if h != a:
                    rows.append(dict(league="en.1", season="2025-26", date=str((d + pd.Timedelta(days=k)).date()),
                                     home=h, away=a, hg=rng.poisson(rate[h] * 1.1), ag=rng.poisson(rate[a] * 0.9)))
    df = pd.DataFrame(rows)
    df["hg"] = df.hg.astype("Int64"); df["ag"] = df.ag.astype("Int64")
    return df


def test_model_orders_teams_and_probabilities_sum_to_one():
    f = model.fit("en.1", _toy(), "2025-12-31")
    s = model.summarise(f.scores("Strong", "Weak"))
    assert abs(s["p_home"] + s["p_draw"] + s["p_away"] - 1) < 1e-9
    assert s["p_home"] > 0.6 and s["xg_home"] > s["xg_away"]
    assert f.home > 0


def test_scores():
    assert scoring.rps((1, 0, 0), "H") == 0
    assert scoring.rps((0, 0, 1), "H") == 1
    assert scoring.verdict((0.5, 0.3, 0.2), "A") == "miss" and scoring.verdict((0.7, 0.2, 0.1), "A") == "upset"


def test_ledger_is_append_only(tmp_path, monkeypatch):
    monkeypatch.setattr(ledger, "LEDGER", tmp_path / "p.csv")
    r = dict(id="x", source="model", p_home=0.5)
    assert ledger.append([r]) == 1
    assert ledger.append([dict(r, p_home=0.9)]) == 0          # a second forecast for the same match is refused
    assert ledger.read()[0]["p_home"] == "0.5000"


def test_table_counts_points_and_goals():
    from elp.season import table
    played = pd.DataFrame([dict(home="A", away="B", hg=2, ag=0), dict(home="B", away="C", hg=1, ag=1), dict(home="C", away="A", hg=0, ag=1)])
    t = table(played, ["A", "B", "C"])
    assert t.loc["A", "pts"] == 6 and t.loc["B", "pts"] == 1 and t.loc["C", "pts"] == 1
    assert t.loc["A", "gf"] == 3 and t.loc["B", "ga"] == 3


def test_lopsided_match_has_no_negative_probabilities():
    from dataclasses import replace
    f = model.fit("en.1", _toy(), "2025-12-31")
    i = f.index["Strong"]
    att = f.attack.copy(); att[i] += 2.5                     # an extreme scoring rate, as strength noise can give
    m = replace(f, attack=att, rho=-0.3).scores("Strong", "Weak")
    assert (m >= 0).all() and abs(m.sum() - 1) < 1e-9


def test_total_goals_pulled_toward_league_average(monkeypatch):
    f = model.fit("en.1", _toy(), "2025-12-31")
    monkeypatch.setattr(model, "TOTAL_K", 1.0)
    lh1, la1 = f.rates("Strong", "Weak")
    monkeypatch.setattr(model, "TOTAL_K", 0.5)
    lh2, la2 = f.rates("Strong", "Weak")
    assert abs(lh2 / la2 - lh1 / la1) < 1e-9                 # the split between the clubs is kept
    assert abs(lh2 + la2 - f.avg_total) < abs(lh1 + la1 - f.avg_total)


def test_season_backtest_scores_a_perfect_forecast_as_zero():
    from elp import evaluate
    final = pd.DataFrame(dict(pts=[80, 60, 40, 20]), index=["A", "B", "C", "D"]).assign(pos=[0, 1, 2, 3])
    sim = dict(league="fr.1", teams=[dict(team=t, title=float(t == "A"), ucl=float(t in ("A", "B", "C")),
                                         relegated=float(t in ("C", "D")), exp_points=float(p))
                                    for t, p in zip("ABCD", (80, 60, 40, 20))])
    s = evaluate.score(sim, final)
    assert s["title"] == 0 and s["points_mae"] == 0 and s["champion"] == "A" and s["p_champion"] == 1.0


def test_short_club_names_and_page_template():
    from elp import site
    assert site.short("FC Internazionale Milano") == "Inter"
    assert site.short("US Sassuolo Calcio") == "Sassuolo"
    assert site.short("1. FSV Mainz 05") == "Mainz"
    assert site.short("Aston Villa FC") == "Aston Villa"
    for f in ("app.html", "home.html"):
        page = (site.WEB / f).read_text(encoding="utf-8")
        assert page.count("/*BASE_CSS*/") == 1 and page.count("/*COMMON_JS*/") == 1
    assert site.slug("FC Internazionale Milano") == "inter"
    assert set(site.colors("Arsenal FC")) == {"#ef0107", "#ffffff"}


def test_scorer_forecast_respects_club_total():
    from elp import players
    sc = pd.DataFrame(dict(player=["A", "B", "C"], team=["Strong"] * 3, position=["Offence", "Midfield", "Defence"],
                           goals=[12, 5, 2], played=[12, 12, 10]))
    f = players.forecast("en.1", "Strong", "Weak", 2.2, 0.8, sc, {"Strong": (12, 26), "Weak": (12, 10)})
    assert f and all(0 < x["p_score"] < 1 for x in f)
    assert sum(x["xg"] for x in f) <= 0.95 * 2.2 + 1e-9
    assert f[0]["player"] == "A"


def test_football_week_runs_tuesday_to_monday():
    from datetime import datetime, timezone
    from elp import players
    assert players.week_of(datetime(2026, 12, 7, 20, tzinfo=timezone.utc)) == "2026-12-01"   # Monday night
    assert players.week_of(datetime(2026, 12, 8, 19, tzinfo=timezone.utc)) == "2026-12-08"   # Tuesday


def test_scorer_history_keeps_only_changes(tmp_path, monkeypatch):
    from elp import players
    monkeypatch.setattr(players, "HISTORY", tmp_path)
    d = pd.DataFrame(dict(player=["A", "B"], team=["X", "X"], goals=[3, 1], assists=[0, 0], penalties=[0, 0], played=[5, 5]))
    assert players.history_append("en.1", d, "2026-12-01T05:00:00+00:00") == 2
    assert players.history_append("en.1", d, "2026-12-01T15:00:00+00:00") == 0
    d.loc[0, ["goals", "played"]] = [4, 6]
    assert players.history_append("en.1", d, "2026-12-02T05:00:00+00:00") == 1
    assert len(pd.read_csv(tmp_path / "reads.csv")) == 3
