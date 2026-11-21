# Decisions

**2026-11-22 · First version (v0.1.0).**
Separate repository from the UCL Fantasy Engine at Zero's request; the club-name matcher is copied
from it, not imported, so neither project can break the other.
Model: Dixon-Coles per league, three seasons of history, time decay 0.0019/day (a year-old match
counts half). Walk-forward backtest on 2025-26: decay 0.0010 / 0.0019 / 0.0030 gave RPS 0.2037 /
0.2035 / 0.2036; shrinkage toward the prior 0.5 / 2 / 4 gave 0.2042 / 0.2035 / 0.2033. Kept 0.0019 and 2.
Newly promoted clubs start from a weaker prior (attack -0.25, defence -0.20) instead of average.
Forecasts freeze 30 hours before kick-off, so they use the latest results while the twice-daily run
cannot miss a match. Zero's picks are timed by commit, never by when the bot read them.
Not in v0.1: lineups, injuries, xG, player markets. Misses are graded by probability only until
lineup data is added.
