# Zero xG

Football forecasts saved before kick-off and graded after the final whistle: every match in Europe's
top five leagues, and a decision engine for UEFA Champions League Fantasy 2026/27.

[Open the site](https://justasudonoob.github.io/ucl_fantasy_model/) (works on a phone, nothing to install)

## How good is it

| Forecasts | Matches | Zero xG | Bookmakers | Base rates |
|---|---|---|---|---|
| Top five leagues, 2024-25, never used for tuning | 1,752 | 0.200 | 0.193 | 0.233 |
| Top five leagues, Aug 2025 to 21 Dec 2026, used for tuning | 2,496 | 0.202 | 0.198 | 0.230 |
| Top five leagues, live, 2 to 26 Dec 2026 | 141 | 0.210 | 0.212 | |
| Champions League, 2024/25, used for tuning | 189 | 0.198 | | 0.240 |
| Champions League, 2025/26, used for tuning | 189 | 0.194 | | 0.235 |

The score is RPS (ranked probability score) on win, draw and loss chances. Lower is better.

The bookmakers are ahead. On the season the model was never tuned on, their closing prices beat it by 0.0068
(95% range 0.0042 to 0.0093), and it gets 83% of the way from base rates to them. The live record is level with them so
far, but 141 matches cannot tell the two apart (range -0.0078 to 0.0070).

Every past match is forecast by a model that has seen only earlier ones. Every live forecast is written to
[`league/ledger/predictions.csv`](league/ledger/predictions.csv) before kick-off, and the git history shows when.
`cd league && python -m elp scoreboard` rebuilds the first three rows, and [the current version](league/reports/scoreboard.md)
is refreshed twice a day.

## What is in here

| Part | What it does |
|---|---|
| [Top five leagues](https://justasudonoob.github.io/ucl_fantasy_model/league/), in `league/` | Results, goals and scorers for every match, plus the title, Champions League and relegation races |
| [Champions League Fantasy](https://justasudonoob.github.io/ucl_fantasy_model/ucl/), in `ufe/` | Points forecasts for every player, turned into a squad, line-up, captain, transfers and chips |
| [Daily trivia](https://justasudonoob.github.io/ucl_fantasy_model/trivia/) | Three questions a day built from the match data |

117 tests: `python -m pytest` for the Fantasy engine (79) and `cd league && python -m pytest` for the leagues (38).
The rest of this page is about the Fantasy engine. The leagues have [their own README](league/README.md).

## The Fantasy engine

It predicts every match, every player's points distribution, line-ups, scorers and Player of the Match, then
turns those predictions into decisions: squad, starting XI, captain, transfers, chips, and
what to change after each day of a matchday. It runs on a laptop CPU, uses only free data,
and improves after every matchday from the results you feed back.

Open `data/runs/dashboard.html` in a browser for the Matchday Command Center.

---

## Website

[Zero xG](https://justasudonoob.github.io/ucl_fantasy_model/), free on GitHub Pages: the home page, the
[top-5 leagues app](https://justasudonoob.github.io/ucl_fantasy_model/league/) and
[this engine's public page](https://justasudonoob.github.io/ucl_fantasy_model/ucl/) and the
[daily trivia](https://justasudonoob.github.io/ucl_fantasy_model/trivia/) (scores kept in a free Supabase project, set
up as in `supabase/README.md`). `.github/workflows/pages.yml`
redeploys after every matchday and league run. No page holds a saved team: a visitor's own squad is kept in that
visitor's browser only. It installs as an app (Add to Home Screen) and keeps the last data for offline use.

## Quick start

```bash
# Python 3.11+ (Windows, macOS or Linux)
python -m venv .venv
.venv\Scripts\activate            # Windows      (macOS/Linux: source .venv/bin/activate)
pip install -e .                   # or: pip install -r requirements.txt

python -m ufe probe                # which free sources work from your network
python -m ufe sync --all           # results history, Premier League events, game feed, Understat
python -m ufe tune                 # optional: re-tune the team model (≈4 min)
python -m ufe dashboard --mds 3-8  # projections + Command Center -> data/runs/dashboard.html
```

Free keys that switch on extra layers (set as environment variables, all optional):

| Variable | Get it at | Adds |
|---|---|---|
| `UFE_FOOTBALL_DATA_KEY` | football-data.org (free tier includes the UCL) | kick-off times, results |
| `UFE_ODDS_API_KEY` | the-odds-api.com (free tier) | bookmaker prices, blended into match probabilities |
| `UFE_TELEGRAM_TOKEN`, `UFE_TELEGRAM_CHAT` | @BotFather on Telegram | deadline and line-up alerts on your phone |

## Your weekly rhythm (times in IST)

| When | Command | What you get |
|---|---|---|
| Any time | `python -m ufe schedule` | leaves a loop running that does everything below and pings Telegram |
| T-72h | `python -m ufe sync --all` | fresh fixtures, results, prices, xG, news |
| T-48h | `python -m ufe predict --md N` | projections + a frozen pre-deadline snapshot (used to grade the model honestly) |
| Any time | `python -m ufe sync --teamnews live --freeodds live --penalties` | no keys needed: predicted XIs with confidence labels, injuries and bans (starting11.com), 1X2 and goal-line prices for every game (rg.org), this season's penalty takers (starting11.com league tables). GitHub Actions runs it before every dashboard build |
| T-30h | optional: save UEFA.com's predicted line-ups as `data/seed/news/mdN_uefa.txt`, then `python -m ufe teamnews --md N --file data/seed/news/mdN_uefa.txt` | a second line-up source (a file in data/processed/ takes precedence) |
| T-24h | `python -m ufe advise --md N --squad data/my/squad.csv --bank 0.5 --ft 2` | best XI, captain plan, transfer options with gains net of hits, chip table |
| T-6h | `python -m ufe sync --odds N` then `predict` again | market-blended probabilities |
| T-1h | `python -m ufe lineup --md N --team BAY --start "Neuer, Kim, ..."` | confirmed XIs replace predicted ones; re-run `predict` |
| After day 1 | add the evening's events to `data/seed/results/mdN_events.csv`, then `python -m ufe --as-of <day-2 date> replan --md N --squad data/my/squad.csv --xi data/my/xi.csv --captain Olise` | refit on day 1, refreshed day-2 forecast (frozen for grading), your day-1 points, the captain switch and manual subs (`--points app.csv` overrides the event estimate; `--lineups-known` once XIs are out) |
| After day 1 (quick) | `python -m ufe live --md N --day 1 --squad data/my/squad.csv --captain Olise --points day1.csv` | the same call without the refit |
| After day 1 (automatic) | `python -m ufe livecall --manager zero` (GitHub Actions: every run between the days) | captain switch and subs for each file in `data/managers/`, with day-1 points from the game feed (season total minus the copy saved before the deadline), the chance the new captain beats the old one's score, Telegram when the call changes |
| Weekly (automatic) | `python -m ufe ml all` then `python -m ufe ml eval` (GitHub Actions, Mondays) | the neural-network challenger retrained on Premier League player-matches and compared with the model on every UCL matchday; its expected points appear as "Net xPts" |
| Before each deadline | fill `league_points:` in every manager file (yours has `me: true`) | mini-league mode: P(top after the matchday) and P(top after MD8) for your captain and transfer options, differentials against each rival |
| After each day | `python -m ufe grade --md N` | every match graded (result, scoreline, scorers, assisters, POTM, XIs), day 1 and day 2 separately |
| After the MD | `python -m ufe results --md N --results results.csv --players players.csv` | scores the snapshot, updates calibration, logs a model version |

`data/templates/` has a CSV template for every file above.

## The dashboard

One self-contained page (`data/runs/dashboard.html`), in eight tabs:

| Tab | What it shows |
|---|---|
| Matchday | the engine's best XI on a pitch, captain options, coach's notes for between-day switches |
| Players | every player's projection, sortable, with ownership and points so far |
| Matches | win/draw/loss, expected goals, scoreline grid, likely scorers and predicted line-ups per match |
| Clubs | club power map (attack v defence rating), fixture ticker, goals against the forecast, league-phase table race, league form |
| My team | enter your 15 (kept in your browser): best XI, captain, transfers, chips |
| Lab | scatter plot of any two numbers (value, differentials, floor v ceiling ...), head to head, reliability charts, model leaderboard |
| League | saved teams and the mini-league (private edition only) |
| Guide | how the model works, a glossary, its limits, the model report card, the calendar |

Five templates, chosen in the Template menu at the top right (each viewer's choice stays in their browser;
the default is `dashboard.skin` in config/settings.yaml):

| Template | Matchday hero |
|---|---|
| Collector cards (default) | your XI as collectible cards graded by expected points (foil 7+, gold, silver, bronze), each with the player's shirt drawn in his club's colours (config/kits.yaml); the captain's card is foil and tilts toward the pointer. The Players tab becomes a card grid and profiles show the card |
| Night match | the XI on a floodlit 3D pitch, the top projections on an LED perimeter board |
| Matchday poster | the expected points fill the screen on cobalt blue; the XI set as names sized by expected points |
| Market terminal | players quoted like stocks: a ticker against the last forecast, positions with buy and sell signals, most bought and most sold |
| Tactics board | the original whiteboard with magnets |

Cards carry shirts in club colours, not photos: the page holds no pictures of real people.

A player's name anywhere opens his profile: chance of each score, where his points come from, his season
so far against what the model said before each deadline, percentile ranks in his position and the next
matchdays. The search box in the tab bar finds any player.

```bash
python -m ufe dashboard --mds live-8 --public   # also writes data/runs/dashboard_public.html
python -m ufe dashboard --rerender --public     # the page again from the saved data, no simulation (seconds)
```

The public edition is the same page without saved teams, the mini-league, live calls and deadline
forecasts for saved teams (`ufe/report/render.py: PRIVATE`). It is the one to share.
The page is built from `ufe/report/command_center.html` plus the files in `ufe/report/parts/`
(styles, sections, script) placed at its markers.

## What is inside

```
config/         rules (every scoring, transfer, chip and club-cap rule), settings, sources, teams
data/seed/      bundled 2026/27 fixtures and results, the full price list (953 players, official_squads_2026_27.csv),
                article prices with URLs, FBref history, team news and actual line-ups
data/raw/       cached downloads (results, FPL archive)          data/processed/  model outputs, params, logs
data/runs/      dashboards and per-matchday snapshots            data/templates/  CSV templates
ufe/ingest/     openfootball, FPL archive, official game feed, football-data.org, ClubElo, odds,
                Understat, news (RSS + optional local LLM), line-ups, source probe
ufe/models/     team_ratings (hierarchical Dixon–Coles), scoreline, player_rates, simulate, tournament
ufe/optimize/   milp (HiGHS via SciPy), squad, transfers (multi-matchday), policy (in-matchday), chips
ufe/evaluate/   metrics, backtest, tune, feedback (the learning loop)
ufe/ml/         learned challengers: training data (FPL archive), neural network (NumPy), decision trees (LightGBM)
ufe/compare/    four models side by side: registry, bookmaker engine, leaderboard, deadline forecasts
ufe/report/     export (snapshots, dashboard data), analytics (profiles, reliability), render, command_center.html, parts/
ufe/alerts/     Telegram                                          ufe/scheduler.py  the self-running loop
tests/          pytest suite                                      schedule/  cron, Windows, GitHub Actions
```

## How the model works

1. **Team model.** Each club has an attack and defence rating on one cross-league scale,
   fitted on ~11,000 results from 13 leagues plus three seasons of UEFA competitions, with
   time decay. Clubs shrink toward their league's mean and leagues toward zero, so a club with
   almost no data (Viking, Sabah) still gets a sensible rating. Dixon–Coles corrects low
   scores. Match probabilities average over the uncertainty in each rating (a club with little
   data gets wider score distributions). Bookmaker odds, when present, are converted to goal
   rates and blended in.
2. **Line-ups and minutes.** Start probability from each club's "slots" by position, shared
   by price and history (start rate per match the player was fit for). Published predicted
   line-ups update it with a logistic model calibrated on real XIs (scripts/calibrate_lineups.py:
   on MD2 Tuesday a named player started 74% of the time, not 93%); injured and suspended players
   go to zero, the previous XI and older news count at half strength, and a confirmed XI sets it
   to 1 or 0. A side's goal rate moves with the attacking share missing from its expected XI.
   Minutes, substitution times and 60-minute thresholds follow Premier League distributions.
3. **Player events.** Each player's share of his club's xG and xA: Opta history from FBref (big
   five leagues) and FPL (Premier League) blended with a price prior by sample size; goals and
   assists per 90 for players outside the big five; price alone otherwise. Recoveries
   (role-adjusted, converted to UEFA's definition), cards, penalties (designated takers), own
   goals, saves.
4. **Joint simulation.** 12,000 runs per match: scoreline, every goal's minute and type, scorer
   and assister among players on the pitch at that minute, goals conceded while each defender
   was on, Player of the Match as the best performance score. Points follow the rules file
   exactly. Team-mates' outcomes stay correlated.
5. **Decisions.** Integer programming picks squads, XIs and multi-matchday transfer plans (with
   free-transfer rollover and hits). The in-matchday policy decides captain switches and manual
   subs after each day and prices the auto-sub cover you give up. The chip planner scores
   Limitless and Wildcard on every eligible matchday.
6. **Learning loop.** After each matchday the frozen pre-deadline snapshot is graded (log loss,
   RPS, Brier, calibration, points error), the recovery conversion is updated, every player's
   UCL results feed back into his rates, and a registry entry records the change.

## Comparing models

Five models predict every matchday: **statistical**, **neural network**, **bookmaker**
(match goal rates from prices only), **decision trees** (LightGBM) and **combined**. They share the simulation and
optimiser, so they differ only in their inputs. The dashboard's Models section has one page per model
(its player and match predictions, its pick for your squad, its accuracy) and a leaderboard.

```
python -m ufe models train      # decision trees on the Premier League rows (seconds)
python -m ufe models eval       # leaderboard: every model rebuilt as of each played matchday
python -m ufe models forecast   # every model's forecast for each saved team (before the deadline)
python -m ufe calibrate         # refit recovery ratios and the assist split on UEFA's season numbers
```
A fifth model, **combined**, averages the statistical, network and trees player predictions.
`engine.model` in config/settings.yaml names the model behind the picks: combined since 11 Nov 2026
(it predicted starts better than the statistical model on each of MD1-4), statistical as the fallback.

## What the model learns from each matchday

UEFA's game feed carries every player's season minutes, goals, assists, clean sheets, ball
recoveries, awards, availability flag and points per matchday. Each sync keeps them
(data/processed/players_feed.csv, feed_md_points.csv, and a copy saved before every deadline), and:
- availability comes from UEFA's flags (injured, doubtful, suspended, not in the squad, unlikely to
  start), refreshed daily, instead of a hand-kept status column;
- an absence in a third-party predicted line-up file counts in full only when UEFA's feed flags the
  player too; otherwise it cuts his start chance to 40% of what it was (settings: news.out_unconfirmed);
- each player's own UCL minutes, goals, assists and recoveries move his rates a little
  (settings: ucl_obs), more as the matches add up;
- `ufe calibrate` (weekly workflow) refits the constants that were measurably wrong, bounded to 15%
  a run; the report is data/processed/calibration.json and shows on the dashboard;
- the leaderboard grades every model's expected points against UEFA's own points for each player.
The weekly ML workflow runs the first two; the matchday workflow saves forecasts in the three hours
before each deadline and never after it.

## How accurate is it

Walk-forward backtests (the model only sees matches before each round):

| Season | Matches | RPS (lower is better) | Base-rate RPS | Log loss (base) | Result picked right | Exact score |
|---|---|---|---|---|---|---|
| 2024/25 UCL | 189 | 0.198 | 0.240 | 0.888 (1.006) | 58.2% | 7.4% |
| 2025/26 UCL | 189 | 0.194 | 0.235 | 0.908 (1.024) | 58.7% | 8.5% |

Clean-sheet probabilities are calibrated to within 2–3 percentage points on average. The team
model's three settings were tuned on these same seasons; the score surface is flat (RPS moved
under 2% across 45 combinations), so the optimism from tuning is small.

Line-ups (MD2 Tuesday, 144 players from six clubs, leave-one-club-out): log loss 0.567 for the
calibrated logistic update vs 0.678 for the Bayes rule it replaced.

First live results (MD2 Tuesday, frozen pre-deadline forecast, model 0.10): 5 of 9 results right,
log loss 1.09 against 0.95 for base rates (Brugge's win at Inter and Viking's draw with Bayern
were given 12% and 11%); no exact scores (the actual score was on average the 11th likeliest);
10 of 32 goals scored by a player in the forecast's top 3 for his match; Player of the Match in
the top 3 in 5 of 9; 158 of 198 actual starters inside the predicted XIs. Player-level skill vs
a flat rate (Brier): P(goal) +13%, P(assist) +4%, P(start) +37%. Nine matches say almost nothing;
`ufe grade` accumulates every matchday, day by day.

Team form and player form (adopted 14 Oct) were tested walk-forward before going in; club home/away
effects were tested and rejected. Numbers in DECISIONS.md.

`python scripts/verify_lineup.py` checks the pick against the tipsters and the most-owned team
and re-solves it under 3 seeds and 10 parameter redraws (results on the dashboard's Check panel).

Run `python -m ufe backtest` to reproduce. Bookmakers sit near the ceiling for match results;
matching them is the realistic target. The compounding edge in Fantasy comes from decisions
(captain switching, manual subs, transfer timing, chips), which the engine prices explicitly.

## Known limits

- Prices come from a third-party mirror of the game's club pages (uclfantasy.com, read 14 Oct):
  953 players, matching 375 of 377 prices published in articles. A few squad players were cut
  from those pages; they stay in the simulation but are never bought. Slovan Bratislava's prices
  are not published yet. On your machine `python -m ufe sync --feed` loads the game's own feed.
  If discovery fails, copy the feed URL from your browser's DevTools (Network tab, filter
  "players") into `config/sources.yaml` → `ucl_fantasy_feed.players_url`.
- The line-up model is calibrated on one matchday (six clubs, just after an international
  break). Refit it after each matchday with `python scripts/calibrate_lineups.py --md N` once
  the actual XIs are in `data/seed/lineups/mdN_actual_xis.txt`.
- No bookmaker odds unless an odds file or key is present; the team model alone can disagree
  with the market (for MD3 it makes Arsenal favourites in Munich).
- Domestic results in the open data end on 20 Sep 2026 and FBref history early in 2025/26.
  This season's league numbers per player are bundled for 8 clubs (StatMuse, 14 Oct); the other
  clubs use earlier seasons until `data/processed/domestic_form.csv` is filled on your machine.
- Day-1 fantasy points for the half-time call are rebuilt from match reports plus estimated ball
  recoveries; pass the app's numbers with `--points` when they differ.
- Adapters for the game feed, football-data.org, odds, Understat, FotMob and RSS were written to
  their documented or observed formats but could not be reached from the build machine. Run
  `python -m ufe probe` first; anything that fails says why.
- Ball recoveries: UEFA counts more than Opta. The conversion factor is provisional and is
  re-estimated from your uploaded results.
- Unknown rule details are listed in `config/rules_2026_27.yaml` → `unknowns`, with the default
  the engine assumes for each.

## Licence

The code is under the [MIT licence](LICENSE). Data and fonts made by others keep their own terms.
