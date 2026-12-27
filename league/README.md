# Zero xG: top-5 leagues

Forecasts for every Premier League, La Liga, Bundesliga, Serie A and Ligue 1 match and its likeliest
scorers, saved before kick-off and graded after the final whistle, plus the title, Champions League and
relegation races. Published as the Zero xG app: https://justasudonoob.github.io/ucl_fantasy_model/ It lives in `league/` of the ucl_fantasy_model repository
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
   `python -m elp scoreboard` compares the model with the bookmakers (`reports/scoreboard.md`).
   `python -m elp season` simulates the rest of each season 10,000 times: each club's chance of the title,
   the Champions League places and relegation, each scorer's chance of the league's top-scorer prize and
   a Golden Shoe race across the five leagues (`reports/season.json`; a frozen copy every Monday).
4. With each saved match forecast, `predict` also saves the score grid and ratings (`ledger/details.jsonl`)
   and every likely scorer's chance to score (`ledger/scorers.csv`, append-only; see `elp/players.py`).
   Scorer forecasts are graded from the changes in the scorer lists, which every sync records
   (`data/scorers/history/`).
5. `python -m elp history` records each Monday's title, Champions League and relegation chances and club
   strength (`reports/history.json`); Mondays before the frozen weekly copies began are reconstructed.
6. `python -m elp site` builds the Zero xG app in `site/`: home page, league view, match pages (score grid,
   reasons, scorers, share image), Europe's top scorers of the week, track record and club pages, with
   `data.json`, an offline service worker and app icons. Published by the repository's `pages.yml`.
7. The repository's `.github/workflows/league.yml` runs all of these at 10:47 and 20:47 IST and commits the results.

## Data sources

| Source | Gives | Terms |
|---|---|---|
| openfootball | Fixtures and results | Public domain |
| football-data.co.uk | Results, shots, bookmakers' odds | Free |
| football-data.org (free plan, key as the `UFE_FOOTBALL_DATA_KEY` secret) | Top 100 scorers per league: goals, assists, penalties, matches | Free; attribution below |

Football data provided by the Football-Data.org API.

The daily trivia also reads openfootball's seasons 2010-11 to 2022-23, kept in `data/history/` (only the trivia
uses them; the model's training data stays in `data/matches/`).

## Daily trivia

Three questions a day at `/trivia/`, the same for every player: easy (1 point, 15 seconds), medium (2, 20) and
hard (3, 25). `python -m elp trivia` builds them from the match data (`elp/trivia.py`): champions, runners-up,
points, goals, draws, away wins, biggest wins and scorelines of past seasons, and this season's results, leaders
and scorers, each dated so it stays true when asked. A past season is used only if every fixture has a result
and its computed champion and runner-up match a hand-checked list. Difficulty comes from the kind of question,
the league and how long ago it was; it will be recalibrated from how often players get each kind right.
The questions and scores live in the Supabase project described in `../supabase/README.md`; the workflow
`trivia.yml` keeps a week of sets ready. `python -m elp trivia --dry-run --show` prints a week locally.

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
average), margin removed, on the same matches. `python -m elp backtest` writes `reports/backtest.json`.

| Season | Matches | Model RPS | Market RPS | Gap | Model log loss | Favourite won | RPS, league base rates |
|---|---|---|---|---|---|---|---|
| 2025-26 | 1,752 (full season) | 0.2024 | 0.1979 | 0.0045 | 0.9926 | 52.1% | 0.2293 |
| 2026-27 | 596 (to 30 Nov) | 0.1999 | 0.1961 | 0.0038 | 0.9689 | 54.0% | 0.2342 |

The current record, with the season held out of tuning and an error range on the gap, is in
[`reports/scoreboard.md`](reports/scoreboard.md) (`python -m elp scoreboard`).

Goal markets over both seasons (lower is better): over 2.5 goals, Brier 0.2424 against 0.2375 for the
closing over/under prices and 0.2470 for the league's base rate; both teams to score, 0.2453 against
0.2478 for the base rate; exact score, log loss 2.931 against 3.105 for the base rate, with the likeliest
score right 12.5% of the time. Held-out check on 2024-25 (not used for tuning): RPS 0.2003, over 2.5 Brier
0.2415, exact-score log loss 2.918.

## Backtest of the final tables

`python -m elp season-backtest` goes back to 1 November, 1 January and 1 March of 2024-25 and 2025-26,
simulates the rest of each season from what was known on that date, and scores the forecasts against
the final tables (`reports/season_backtest.json`). The no-skill comparison rates every club the same for
the rest of the season, so only the table so far counts.

| Averages over 5 leagues and 6 dates (lower is better) | Model | No-skill |
|---|---|---|
| Title, Brier summed over the clubs | 0.311 | 0.387 |
| Champions League places | 0.977 | 1.156 |
| Relegation | 0.825 | 1.158 |
| Final points, mean error per club | 4.9 | 7.4 |

Points error by date: 6.3 on 1 November, 4.9 on 1 January, 3.4 on 1 March (no-skill 9.9, 7.6, 4.9).
Title misses: Serie A 2024-25 (Inter 73%, 79% and 69% on the three dates; Napoli won), La Liga 2024-25 on
1 January (Real Madrid 64%, Barcelona 14%), Premier League 2024-25 on 1 November (Manchester City 62%,
Liverpool 20%) and La Liga 2025-26 on 1 November (Real Madrid 67%, Barcelona 29%). Each time the model
backed the club with the stronger record over the two previous seasons. The scorer race cannot be
backtested: the free data has no past seasons' scorer lists.

## Planned

Goalscorer and assist probabilities per match, lineups and injuries, the matchday top scorer across the
five leagues. See `ROADMAP.md`.
