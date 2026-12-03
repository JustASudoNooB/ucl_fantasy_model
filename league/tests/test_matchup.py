"""Match previews (head to head, season numbers) and the predicted score."""
import numpy as np

from elp import matchup, model


def test_h2h_is_seen_from_the_home_side():
    a = matchup.h2h("Tottenham Hotspur FC", "Fulham FC")
    b = matchup.h2h("Fulham FC", "Tottenham Hotspur FC")
    assert a["n"] == b["n"] > 0
    assert (a["w"], a["d"], a["l"]) == (b["l"], b["d"], b["w"])
    assert (a["gf"], a["ga"]) == (b["ga"], b["gf"])
    assert a["w"] + a["d"] + a["l"] == a["n"]
    assert sum(a["venue"]) + sum(b["venue"]) == a["n"]           # every meeting was at one of the two grounds
    assert len(a["last"]) <= matchup.N_LAST
    assert [m[0] for m in a["last"]] == sorted((m[0] for m in a["last"]), reverse=True)


def test_h2h_names_from_both_sources_meet():
    # openfootball history spells clubs differently from the current files; both must count
    inter = matchup.h2h("FC Internazionale Milano", "AC Milan")
    assert inter["n"] >= 25 and min(m[0] for m in inter["last"]) >= "2023"
    assert matchup.h2h("Racing Club de Lens", "RC Strasbourg Alsace")["n"] >= 10
    # second-division meetings since 2023-24 count too
    assert any(m[1] == "en.2" for m in matchup.h2h("Coventry City FC", "Ipswich Town FC")["last"])


def test_h2h_cutoff_excludes_later_games():
    a = matchup.h2h("Athletic Club", "Real Madrid CF", before="2020-01-01")
    assert a["n"] > 0 and all(m[0] < "2020-01-01" for m in a["last"])


def test_season_numbers_add_up():
    n = matchup.numbers("en.1")
    t = n["teams"]
    assert len(t) == n["clubs"] == 20
    games = sum(v["all"]["n"] for v in t.values())
    assert games == n["avg"]["n"] and games % 2 == 0
    goals_for = sum(v["all"]["gf"] * v["all"]["n"] for v in t.values())
    goals_against = sum(v["all"]["ga"] * v["all"]["n"] for v in t.values())
    assert abs(goals_for - goals_against) < 0.5 + 0.01 * games  # rounding only
    assert sorted(v["cards_rank"] for v in t.values()) == list(range(1, 21))
    for v in t.values():
        assert v["home"]["n"] + v["away"]["n"] == v["all"]["n"]


def test_pick_agrees_with_the_likeliest_result():
    # home favourite whose single likeliest cell is 1-1 (independent Poisson, 1.6 v 1.05 goals)
    from math import exp, factorial
    po = lambda lam, k: exp(-lam) * lam ** k / factorial(k)
    m = np.array([[po(1.6, i) * po(1.05, j) for j in range(8)] for i in range(8)])
    m /= m.sum()
    assert np.unravel_index(m.argmax(), m.shape) == (1, 1)
    s = model.summarise(m)
    pick, p = model.pick_score(m.tolist())
    h, a = map(int, pick.split("-"))
    best = max(("H", s["p_home"]), ("D", s["p_draw"]), ("A", s["p_away"]), key=lambda x: x[1])[0]
    assert ("H" if h > a else "D" if h == a else "A") == best
    assert abs(p - m[h, a]) < 1e-4


def test_moved_fixture_finds_its_result():
    """A forecast frozen under one date grades against the result recorded under another (the match
    moved, or the fixture list had the wrong day), and only within a few days."""
    import pandas as pd
    from elp.data import played_by_fixture, result_id, same_fixture
    df = pd.DataFrame(dict(id=["en.1|2026-12-01|Coventry City FC|Ipswich Town FC",
                               "en.1|2027-04-10|Ipswich Town FC|Coventry City FC"], hg=[2, pd.NA]))
    fx = played_by_fixture(df)
    assert result_id("en.1|2026-12-02|Coventry City FC|Ipswich Town FC", fx) == df.id[0]
    assert result_id("en.1|2026-12-01|Coventry City FC|Ipswich Town FC", fx) == df.id[0]
    assert result_id("en.1|2026-12-09|Coventry City FC|Ipswich Town FC", fx) is None
    assert result_id("en.1|2027-04-10|Ipswich Town FC|Coventry City FC", fx) is None     # not played yet
    assert same_fixture("en.1|2026-12-02|A|B", "en.1|2026-12-03|A|B")
    assert not same_fixture("en.1|2026-12-02|A|B", "en.1|2026-12-02|B|A")
