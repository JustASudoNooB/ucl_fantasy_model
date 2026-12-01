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
