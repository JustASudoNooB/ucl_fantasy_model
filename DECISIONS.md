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

**2026-12-01 · Closing-odds benchmark and calibration table; strength stretch rejected.**
The backtest now compares the model with the bookmakers' closing prices (Pinnacle where the file has it,
else the market average, else Bet365) on the same matches, and prints a calibration table.
Calibration showed strong favourites winning more often than forecast (60-70% band: 68% won; 80-90%:
91%, n=35). Tested multiplying the strength gaps by 1.1 to 1.4: RPS 2026-27 improved (0.1984 to 0.1974 at
1.2) but 2025-26 got worse (0.2035 to 0.2045). It fails change control (must improve both seasons), so
STRETCH stays 1.0. The top bands hold few matches; recheck once the season has more.
