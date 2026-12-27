import numpy as np
import pandas as pd
import pytest

from elp import scoreboard


def _matches(edge, n=1200, seed=3):
    rng = np.random.default_rng(seed)
    market = pd.Series(rng.beta(2, 8, n))
    return market + edge + rng.normal(0, 0.05, n), market, pd.Series(np.arange(n) // 45)


def test_a_model_as_good_as_the_market_shows_no_gap():
    model, market, week = _matches(edge=0.0)
    r = scoreboard.line("x", model, market, week)
    assert r["low"] < 0 < r["high"] and r["share"] is None


def test_a_real_gap_is_found_and_the_share_of_the_edge_is_right():
    model, market, week = _matches(edge=0.01)
    r = scoreboard.line("x", model, market, week, base=market + 0.04)
    assert r["low"] > 0
    assert r["share"] == pytest.approx(0.75, abs=0.05)
    assert "75%" in scoreboard.table([{**r, "share": 0.75}])


def test_matches_from_one_week_move_together():
    """One terrible week among twenty must widen the range more than the same misses spread out."""
    week = pd.Series(np.repeat(np.arange(20), 10))
    together = pd.Series(np.where(week == 0, 0.2, 0.0))
    spread = pd.Series(np.tile([0.1] + [0.0] * 9, 20))
    width = lambda g: np.diff(scoreboard.gap_range(g, week))[0]
    assert together.mean() == pytest.approx(spread.mean()) and width(together) > 5 * width(spread)
