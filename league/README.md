# Euro League Predictor

Forecasts for every Premier League, La Liga, Bundesliga, Serie A and Ligue 1 match, saved before
kick-off and graded after the final whistle. It lives in `league/` of the ucl_fantasy_model repository
but shares no code or data with the UCL Fantasy Engine; run every command from this folder. Free to run:
free data sources, no API keys, the free GitHub Actions allowance.

## How it works

1. `python -m elp sync` refreshes fixtures and results (openfootball, football-data.co.uk) and the
   bookmakers' odds for the coming week (football-data.co.uk `fixtures.csv`).
2. `python -m elp predict` fits a Dixon-Coles team model per league (strength learned from goals and
   shots on target) and freezes forecasts for every
   match kicking off in the next 30 hours: home/draw/away probabilities, expected goals, over 2.5,
   both teams to score, most likely score. The market's prices at that moment are recorded beside it.
3. `python -m elp grade` scores every finished match and writes `reports/summary.md`.
   `python -m elp season` simulates the rest of each season 10,000 times: each club's chance of the title,
   the Champions League places and relegation, each scorer's chance of the league's top-scorer prize and
   a Golden Shoe race across the five leagues (`reports/season.json`; a frozen copy every Monday).
4. The repository's `.github/workflows/league.yml` runs all three at 10:47 and 20:47 IST and commits the results.

## Data sources

| Source | Gives | Terms |
|---|---|---|
| openfootball | Fixtures and results | Public domain |
| football-data.co.uk | Results, shots, bookmakers' odds | Free |
| football-data.org (free plan, key as the `UFE_FOOTBALL_DATA_KEY` secret) | Top 100 scorers per league: goals, assists, penalties, matches | Free; attribution below |

Football data provided by the Football-Data.org API.

## The ledger

`ledger/predictions.csv` is append-only. Each match gets one row per source, written before
kick-off and never changed afterwards; the git history shows when each row was committed.

| source | what it is |
|---|---|
| model | this engine |
| market | bookmakers' average odds when the forecast was frozen, margin removed |
| zero | Zero's own picks |

## Adding your picks

`picks/next_matches.csv` lists the next eight days of fixtures with empty columns and no model
numbers. Copy the rows you want into `picks/zero.csv` and fill in:

- `pick`: H, D or A (required)
- `score`: e.g. `2-1` (optional)
- `scorer`: a player you expect to score (optional, graded later)
- `note`: why, in a few words (optional, useful when we review the misses)

A pick counts only if the line was committed to GitHub before kick-off (checked with `git blame`).
Editing the file in the GitHub app or website works.

## Grades

Probability forecasts get the ranked probability score (RPS), log loss and Brier score (lower is
better), plus hit rates. Each model miss gets a verdict from the probability it gave the actual
result: close (30% or more), miss (20-30%) or upset (under 20%).

## Backtest (walk-forward, refitted every week)

Each week the model is refitted on matches before that Monday and forecasts the week, so no forecast sees
its own result. The market is the bookmakers' closing price (Pinnacle where available, else the market
average), margin removed, on the same matches.

| Season | Matches | Model RPS | Market RPS | Gap | Model log loss | Favourite won | RPS, league base rates |
|---|---|---|---|---|---|---|---|
| 2025-26 | full season | 0.2021 | 0.1977 | 0.0044 | 0.9919 | 51.9% | 0.2294 |
| 2026-27 | to 30 Nov | 0.2003 | 0.1965 | 0.0038 | 0.9696 | 54.0% | 0.2341 |

Lower is better for RPS and log loss. Held-out check on 2024-25 (not used for tuning): RPS 0.2018 with
v0.1, 0.2005 with v0.2. The calibration table is in `reports/backtest.json`.

## Planned

Goalscorer and assist probabilities, lineups and injuries, the matchday top scorer across the five
leagues, the Golden Shoe race and final-table simulations. See `ROADMAP.md`.
