"""Daily trivia generator: data integrity, question shapes, and the selection rules."""
from datetime import date, datetime, timedelta, timezone

import pytest

from elp import trivia

SEED = b"test-seed"
TODAY = date(2026, 12, 2)
NOW = datetime(2026, 12, 2, 6, 0, tzinfo=timezone.utc)


def test_every_finished_season_matches_the_verified_champions():
    done = [s for s in trivia.seasons() if s.complete and s.season != trivia.SEASON]
    assert len(done) >= 60
    assert all(s.verified for s in done), [(s.league, s.season) for s in done if not s.verified]
    # Ligue 1 2019-20 stopped early and must stay out
    assert not any(s.league == "fr.1" and s.season == "2019-20" and s.complete for s in trivia.seasons())


@pytest.mark.parametrize("season,league,day,home,away,score", [
    ("2011-12", "en.1", "2011-10-23", "manchester united", "manchester city", (1, 6)),
    ("2015-16", "es.1", "2015-11-21", "real madrid", "barcelona", (0, 4)),
    ("2012-13", "de.1", "2013-03-30", "bayern munchen", "hamburger", (9, 2)),
    ("2017-18", "it.1", "2018-04-22", "juventus", "napoli", (0, 1)),
    ("2017-18", "fr.1", "2018-01-17", "paris saint germain", "dijon fco", (8, 0)),
])
def test_famous_results(season, league, day, home, away, score):
    s = next(x for x in trivia.seasons() if x.season == season and x.league == league)
    m = next(m for m in s.matches if m.date == day and trivia.club_key(m.home) == home and trivia.club_key(m.away) == away)
    assert (m.hg, m.ag) == score


def test_famous_points():
    pts = {(s.league, s.season): s.table[0]["pts"] for s in trivia.seasons() if s.complete}
    assert pts[("en.1", "2017-18")] == 100 and pts[("it.1", "2013-14")] == 102 and pts[("en.1", "2015-16")] == 81


def test_question_shapes():
    qs = trivia.pool(SEED, TODAY, NOW)
    assert len(qs) > 1000
    assert len({q.key for q in qs}) == len(qs)
    for q in qs:
        assert q.prompt and q.note and q.source
        assert 2 <= len(q.options) <= 4 and len(set(q.options)) == len(q.options), q.key
        assert 0 <= q.answer < len(q.options)
        assert q.tier in (1, 2, 3)
        if q.ordered and all(o.isdigit() for o in q.options):
            assert q.options == sorted(q.options, key=int), q.key
        if q.kind == "tf_champion":
            assert q.options == ["True", "False"]
    tiers = {t: sum(q.tier == t for q in qs) for t in (1, 2, 3)}
    assert min(tiers.values()) >= 50, tiers


def test_numbers_are_spread_and_contain_the_answer():
    for n in (50, 81, 102):
        xs = trivia._numbers(SEED, f"k{n}", n, lo=50)
        assert n in xs and len(xs) == 4 and xs == sorted(xs) and min(xs) >= 50
        assert all(b - a >= 2 for a, b in zip(xs, xs[1:]))


def test_plan_is_deterministic_and_never_repeats():
    a = trivia.plan(SEED, TODAY, [], 7, NOW)
    b = trivia.plan(SEED, TODAY, [], 7, NOW)
    assert a == b
    assert len(a) == 24 and len({r["key"] for r in a}) == 24
    for i in range(8):
        day = [r for r in a if r["day"] == (TODAY + timedelta(days=i)).isoformat()]
        assert sorted(r["tier"] for r in day) == [1, 2, 3]
        assert len({r["kind"] for r in day}) == 3          # three different kinds of question a day
    assert trivia.plan(b"other-seed", TODAY, [], 7, NOW) != a   # the secret seed decides the picks


def test_plan_keeps_todays_questions_and_skips_used_keys():
    first = trivia.plan(SEED, TODAY, [], 7, NOW)
    live = [dict(day=r["day"], tier=r["tier"], key=r["key"]) for r in first if r["day"] == TODAY.isoformat()]
    past = [dict(day=(TODAY - timedelta(days=1)).isoformat(), tier=t, key=k)
            for t, k in zip((1, 2, 3), [r["key"] for r in first[3:6]])]
    nxt = trivia.plan(SEED, TODAY, live + past, 7, NOW)
    assert all(r["day"] != TODAY.isoformat() for r in nxt)          # today's set is never rewritten
    used = {r["key"] for r in live + past}
    assert not used & {r["key"] for r in nxt}
    assert len(nxt) == 21


def test_partial_today_is_completed():
    first = trivia.plan(SEED, TODAY, [], 0, NOW)
    have = [dict(day=TODAY.isoformat(), tier=1, key=first[0]["key"])]
    rows = trivia.plan(SEED, TODAY, have, 0, NOW)
    assert sorted(r["tier"] for r in rows) == [2, 3]


def test_show_refuses_in_ci(monkeypatch):
    monkeypatch.setenv("CI", "true")
    with pytest.raises(SystemExit):
        trivia.run(days=1, dry=True, show=True)


def test_upload_needs_credentials(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SECRET_KEY", raising=False)
    with pytest.raises(SystemExit):
        trivia._api("trivia_keys", {})
