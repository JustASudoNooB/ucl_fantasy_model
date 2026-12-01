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

**2026-12-01 · v0.2.0: shots on target in the team model, strength stretch 1.15.**
With the bookmakers' files synced (results, odds, shots), the model now learns team strength from a blend
of goals and a goal proxy from shots on target (0.34 goals per shot on target across the five leagues;
off-target shots added nothing). The low-score correction stays on real goals.
Walk-forward RPS, 2025-26 / 2026-27 (gap to closing odds):
- v0.1, goals only: 0.2032 / 0.2021 (0.0057)
- shots weight 0.4: 0.2021 / 0.2016 (0.0048); 0.3 and 0.5 within 0.0002; 0.9: 0.2028 / 0.2029
- shots 0.4 + stretch 1.15: 0.2018 / 0.2003 (0.0042); stretch 1.08: 0.2018 / 0.2008; 1.25: 0.2021 / 0.2000
With shots in, the stretch now improves both seasons (it did not with goals only) and fixes the
calibration of favourites (60-70% band: 64% forecast vs 74% won before; 65% vs 68% after).
Held-out season 2024-25, not used for any tuning: 0.2018 (v0.1), 0.2010 (shots), 0.2005 (shots + stretch).
Time decay rechecked with shots (0.0013 / 0.0019 / 0.0026): no meaningful difference, kept 0.0019.

**2026-12-01 · Moved into league/ of ucl_fantasy_model.**
Zero chose a folder in the existing repository over a new one. History kept (git subtree). The project still
shares no code or data with the UCL engine; its workflow (.github/workflows/league.yml) only commits league/.
API-Football's free plan was tested the same day: it refuses the current season ("try from 2022 to 2024"),
so player-level league data needs another free source with terms that allow use.

**2026-12-01 · Final-table forecasts (v0.3.0).**
`elp season` simulates every unplayed fixture 10,000 times from the match model and adds the results to the
real table. Tie-breaks: points, goal difference, goals scored (La Liga and Serie A use head-to-head first,
so close calls there are approximate). Champions League places counted: 4 (3 in Ligue 1); relegation 3,
or 2 plus a play-off place in the Bundesliga and Ligue 1. Frozen copies every Monday in ledger/season/,
graded by log loss on the final positions when each season ends.

**2026-12-01 · Scorer race and Golden Shoe (v0.4.0).**
football-data.org's free plan (tested: key in the UFE_FOOTBALL_DATA_KEY secret) serves the 100 leading scorers
of each league this season (goals, assists, penalties, matches played) and full squads, but no line-ups or
minutes. In each simulated season every future goal of a club is credited to one of its scorers, in
proportion to his share of the club's goals so far, scaled by matches played / club matches (floor 0.3), with
the shares pulled toward 0.10 with the weight of 12 club goals (hot streaks regress), and at least 5% left to
other players. That weighting is a judgement, not yet validated: the free plan has no past seasons to test on,
so it is graded on this season's outcome. The Golden Shoe here counts the top five leagues only.
