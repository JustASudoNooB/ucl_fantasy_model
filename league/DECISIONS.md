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

**2026-12-01 · v0.5.0: goal totals pulled toward the league average; backtest of the final tables.**
Zero asked for a backtest of everything before more changes. The match backtest now also grades the goal
markets (over/under 2.5, both teams to score, exact score) against base rates and the closing over/under prices.
Over 2.5 forecasts were too spread out: in the 30-40% band 47% of matches went over, in the 70-80% band 67%.
Change: each match's expected total goals is pulled toward the league average, total' = average^(1-k) x total^k;
who is favoured does not change. k = 1.0 / 0.8 / 0.6 / 0.4 on the tuning seasons (2025-26 and 2026-27), then the
held-out 2024-25:
- over 2.5 Brier: 0.2440 / 0.2428 / 0.2424 / 0.2428; held out 0.2427 / 0.2417 / 0.2415 / 0.2424
- both teams score Brier: 0.2464 / 0.2456 / 0.2453 / 0.2454; held out 0.2488 / 0.2482 / 0.2482 / 0.2487
- exact-score log loss: 2.936 / 2.932 / 2.931 / 2.933; held out 2.925 / 2.920 / 2.918 / 2.919
- result RPS, 2025-26 / 2026-27: 0.2019/0.1997, 0.2019/0.1998, 0.2020/0.1999, 0.2020/0.2001; held out 0.2002,
  0.2003, 0.2003, 0.2005
k = 0.6 adopted: best on all three goal markets in every season, for a result RPS 0.0001-0.0002 worse (noise).
The closing over/under prices still score 0.2375 (0.2359 held out).
Fixed: the Dixon-Coles low-score correction could turn negative in a very lopsided match; it is now clipped at
0 (it showed only in season simulations with extra strength noise).
Final tables (`python -m elp season-backtest`, elp/evaluate.py): from 1 Nov, 1 Jan and 1 Mar of 2024-25 and
2025-26, the rest of the season simulated from what was known on the date and scored on the final table. Brier
summed over the clubs, averaged over 30 league-dates; no-skill rates every club the same: title 0.311 (no-skill
0.387), Champions League places 0.977 (1.156), relegation 0.825 (1.158), final points error per club 4.9 (7.4).
Strength spread per simulated season, sigma 0 / 0.1 / 0.2: title 0.311 / 0.313 / 0.321, CL places 0.977 / 0.968
/ 0.978, relegation 0.825 / 0.846 / 0.896. No setting is better in both seasons; sigma stays 0.
Faster time decay for the simulations, 0.0019 / 0.0030 / 0.0045: title 0.311 / 0.298 / 0.282, CL places 0.977 /
0.958 / 0.936, relegation 0.825 / 0.823 / 0.829, points error 4.86 / 4.84 / 4.84. Better on average, but title,
CL places and relegation each improve in one season and get worse in the other (most of the gain is Serie A
2024-25), so it fails change control. Kept 0.0019; retest when 2026-27's final tables add a third season.
Title misses: Serie A 2024-25 (Inter 73%, 79%, 69% on the three dates; Napoli won), La Liga 2024-25 on 1 Jan
(Real Madrid 64%, Barcelona 14%), Premier League 2024-25 on 1 Nov (Manchester City 62%, Liverpool 20%), La Liga
2025-26 on 1 Nov (Real Madrid 67%, Barcelona 29%). Each time the model backed the club with the stronger record
over the two previous seasons.

**2026-12-02 · v0.6.0: goalscorer forecasts; the Zero xG app.**
Zero asked for weekly scorer predictions per match, per league round and across the five leagues, graded
like the match forecasts, and named the project Zero xG.
- Scorer model (elp/players.py): expected goals = P(plays) x share of club goals while he plays x the club's
  expected goals from the frozen match forecast; P(scores) = 1 - exp(-xG). Share is pulled toward a position
  prior (forwards 0.20, midfielders 0.08, defenders 0.035) with the weight of 10 club goals; P(plays) =
  appearances / club matches, capped at 0.95. Listed players take at most 95% of a club's expected goals.
  Starting values, not tuned: no past seasons of scorer lists exist on the free plan, so there is no
  backtest. Graded live from the first saved forecasts (2 December, Premier League) against a season-rate
  baseline (1 - exp(-goals / club matches)).
- Grading: each sync keeps the scorer-list rows whose goals or appearances changed and logs the read; goals
  in a match = goals after - goals before, taken from the first read after the match in which the club's
  appearance counts moved. Two matches between reads, or a correction, leave the row ungraded.
- Weeks run Tuesday to Monday, so a weekend round and its Monday game stay together and a midweek round
  joins the weekend after it.
- The app shows matches more than a day ahead as provisional (today's model) and marks saved forecasts;
  only saved ones are graded. Zero's own picks stay off the public site.
- Title-race history: Mondays from the start of 2026-27 to 30 November reconstructed with the current model
  and the results known on each date (marked dashed on the charts); frozen weekly copies from December on.

**2026-12-02 · v0.7.0: daily trivia.**
Zero asked for three daily questions (easy, medium, hard), scores stored permanently with no reset, and a way to
compare with friends, with the same questions for everyone so the comparison is fair.
- Same set for every player, new at midnight India time. Against sharing answers: the text is sent only when a
  player starts the clock (15/20/25 seconds, the database's clock, 3 seconds' grace), one try, options in a
  different order per player, answers checked by the database and revealed only after answering. Friends can
  still pass on an answer they saw earlier; the timer limits looking it up.
- Questions are computed from match data, not written from memory: a wrong answer would need wrong data. Past
  seasons (openfootball 2010-11 to 2022-23 plus data/matches) enter only when complete and when the computed
  champion and runner-up match a hand-checked list (all 70 complete seasons pass; Ligue 1 2019-20, stopped
  early, is out). Spot checks: 22 well-known results and champions' points totals match.
- Table positions other than first and second are not asked: points deductions (Juventus 2022-23, Everton
  and Nottingham Forest 2023-24) make computed tables wrong lower down. Goal and draw leaders need a clear margin
  (4 goals, 3 conceded, 2 draws or away wins) so an awarded result can't flip them.
- Accounts: Google sign-in through Supabase (free), so a score survives a cleared browser or a new phone;
  anonymous accounts would vanish with the browser's storage. Other players see only a chosen name.
- Database: supabase/schema.sql, tested on Postgres 16 with Supabase-style roles (51 scripted checks: timer,
  grace, one try, late answers, leaderboards, groups, archive, access), then every function again through
  PostgREST 12 with supabase-js 2.117.3, and a real upload from `python -m elp trivia`.
  Players can't read tables or call the question functions; a no-answer counts the full time.
- The generator's seed derives from the secret key, so the public code can't predict the picks; CI prints counts
  only. Difficulty: base by kind, plus age and league. Starting values; recalibrate from answer rates.

**2026-12-02 · Home page layouts.**
Zero asked for artistic, football-themed layouts to choose from (after looking at TopBinz and Krillion), with a
default and a picker people can change at any time. Five layouts, each built on one piece of the game's own world,
plus the original as Classic:
- Floodlights (default): a night match. Floodlights switch on over a pitch drawn in perspective, the featured
  match sits in a broadcast score bug, and every fixture scrolls along dot-matrix LED pitch-side boards.
- Matchday programme: two spot colours on newsprint, a halftone cover, the fixtures as a pools coupon with the
  model's pick circled, ticket stubs as the doors.
- Sticker album: fixtures as stickers in numbered slots painted in both clubs' shirt patterns (stripes, halves,
  sash, band), title favourites as holographic foils, scorers as player cards; no player likenesses.
- Tactics board: the featured match drawn in chalk with both sides as magnets, notes as the team talk, the rest
  of the week on pinned paper and sticky notes.
- Terrace: a card-display tifo of a title favourite (switchable by league), every fixture as a knitted
  half-and-half scarf, the title races as bunting.
Each layout lives at /templates/<name>/; the site root shows the default (site.py DEFAULT_LAYOUT) and sends a
visitor to the layout they picked. Club-colour text checks contrast and falls back to black or white.

**2026-12-02 · v0.8.0 · Match previews and a predicted score that agrees with the result.**
Zero asked for each player's opponents this week, head to head, team numbers and discipline next to the
percentages, and pointed at the score prediction.
- Predicted score: the single likeliest scoreline was 1-1 in 40 of 58 coming fixtures, even for clear favourites
  (Man City v Leeds, 60% home win). The site now shows the score worth the most in a predictor game (3 points for
  the exact score, 1 for the result), which always sits inside the likeliest result. Backtest, 2,348 matches of
  2025-26 and 2026-27: 0.75 points a game against 0.66 for the likeliest cell; exact hits 11.1% against 12.5%.
  The ledger still records the likeliest cell, so the graded numbers don't change.
- Scorers: each player's matches this week (day, opponent, predicted score from his club's side, his chance in
  that game) and his league goals this season (football-data.org top-scorer list).
- Match page: league head to head (openfootball top flights since 2010-11, 2012-13 for La Liga, 2013-14 for
  Serie A, 2014-15 for Ligue 1; both top divisions since 2023-24) and this season's per-game numbers, overall and
  at the venue, with league averages: goals, expected goals, shots, shots on target, corners, clean sheets,
  yellow and red cards, fouls, and a most-booked rank (football-data.co.uk match statistics).
- Not shown because no free source we use has them: a player's record against a given club, suspensions,
  injuries and line-ups. The pages say so.
- Fixtures whose kick-off time the league hasn't set show "time TBC" instead of the 12:00 placeholder.

**2026-12-03 · v0.8.1 · Moved fixtures still get graded.**
- A forecast's id carries the fixture date. Two of the first ten frozen forecasts had dates the real
  fixtures didn't keep: Coventry v Ipswich was played a day earlier than the fixture list said, and
  Spurs v Fulham moved to the next day. Results arrive under the real date, so grading by exact id
  would never have found them.
- Forecasts now match results on league and clubs with dates at most four days apart (a club pair meets
  once per league season). Match and scorer grading both use the date the match was played.
- A fixture that moves after freezing isn't frozen a second time, the app shows the new kick-off, and a
  moved match isn't listed twice.

**2026-12-03 · v0.9.0 · Four models to choose from, retrained after every matchday.**
Zero asked for the UCL engine's approach (several models, combined, retrained) on Zero xG, with viewers able to
pick the model they see.
- Trees (elp/learn.py): LightGBM, Poisson objective, one row per side: Elo (newcomers inherit the leavers'
  average), exponentially weighted goals, shots, shots on target, corners and points (half-life 6 matches),
  venue form, rest days, matches this season, promoted flag, the opponent's same, league. Trained on both
  divisions since 2012-13 (football-data.co.uk archive, data/archive/, fetched once by `sync --history`): 55,947
  matches. 800 rounds (250: 0.1987 / 0.2009 / 0.2010; 450: 0.1982 / 0.2004 / 0.2006; 800: 0.1978 / 0.2002 / 0.2006).
- Out-of-sample record (models/oos.csv, 4,100 top-flight matches since 2024-25): statistical refitted each
  Monday, trees retrained monthly on earlier matches, bookmakers' pre-match odds (not closing). RPS by season
  2024-25 / 2025-26 / 2026-27: statistical 0.2003 / 0.2020 / 0.1999; trees 0.1978 / 0.2002 / 0.2006;
  bookmakers 0.1940 / 0.1978 / 0.1970.
- Combined: log-linear pool, weights by log loss on that record. With odds: statistical 0, trees 0,
  bookmakers 1.09 (a slight sharpening of the odds). Without odds: statistical 0.12, trees 0.92. Weights fitted
  on 2024-26 only gave 0.1966 on 2026-27 (odds alone 0.1970). The models add nothing the odds don't already
  carry; the odds price team news the free data lacks. Weights will move if a model improves.
- A draw boost was tested and rejected (RPS 0.1999 -> 0.2001-0.2004 on held-out matches).
- `elp learn` runs on every workflow run: when any league has new results it extends the record (tree
  forecasts from a booster trained before the new matches), refits the weights and retrains the trees.
  The booster itself is not committed (1.4 MB; retrained in seconds).
- Trees and Combined are frozen in the ledger beside the statistical and market rows and graded the same
  way. Score grids for Bookmakers and Combined reshape the statistical grid to their home/draw/away chances.
- App: a Model button on every page (kept on the device, Combined recommended by lowest out-of-sample RPS);
  match pages compare all four; the Record page compares them by season and live. Scorer chances scale with
  the chosen model's expected goals. Season tables stay on the statistical model.

**2026-12-03 · v0.9.0 · Premier League scorers from FPL data.**
- elp/fpl.py: LightGBM (binary) for "scores at least once", trained on every registered Premier League
  player in every match since 2022-23 (FPL archive, vaastav/Fantasy-Premier-League, MIT; the latest game
  weeks and availability flags from the official FPL API on GitHub Actions, `elp fpl-sync`). Inputs: position,
  start and minutes rates (half-life 5 matches), xG and goals per 90 and share of club xG (half-life 19),
  both clubs' expected goals (training: FPL team xG; live: the statistical model's rates), home, rest, games.
- Tested against the old season-share formula on the same data, retrained monthly (log loss, lower is better):
  2024-25 0.1170 v 0.1189, 2025-26 0.1044 v 0.1073, 2026-27 0.1237 v 0.1309. Scorers expected v scored:
  987 / 1,061 old v 967; 931 / 1,004 v 895; 212 / 256 v 213 (the old formula over-forecast by about a fifth this
  season, as on 2 December). Top pick per club scored 28.0 / 25.4 / 25.6% v 27.3 / 24.1 / 23.9%.
- Live: every registered player, not only the top 100 scorers; injured, suspended or unavailable players left
  out; doubtful ones scaled by FPL's percentage. Names follow football-data.org's spelling when they match.
  Premier League scorer forecasts are graded from FPL's per-match minutes and goals.
- Other leagues keep the season-share formula: no free player-match data with terms that allow it.

**2026-12-06 · v0.9.1 · Same-night results from football-data.org.**
football-data.co.uk publishes results a day or more after the matches, so Saturday's forecasts were still
ungraded on Sunday morning. `sync` now also reads finished top-flight matches of the last ten days from the
football-data.org API (free plan, the key already used for scorers) and fills in scores that are missing.
Scores only; shots and odds still come from football-data.co.uk. Existing scores are never overwritten.
- Scorer grading fix. football-data.org's scorer list adds a player's appearance at kick-off and his goals
  later. Matches with no recorded kick-off time were assumed to start at noon, so a read during Saturday's
  15:30 games counted players as having played without scoring (Bundesliga: 1 scorer in 82 rows). Now, without
  a time, grading waits for 21:00 local plus three hours, and a club is graded only when the list shows it
  exactly one match further on than at kick-off (its most-used player's appearances equal the club's league
  matches from the results, before and after). Otherwise the club stays ungraded. Grades are recomputed on
  every run, so the wrong ones are already gone.

**2026-12-06 · Improvement round after a bad weekend: nothing adopted.**
Saturday's round went 8 of 25 for the statistical model, the combined model and the bookmakers alike (8 draws,
six winners given 10-19%). Live record 14 of 35 against 19.4 expected (sd 2.9); the bookmakers 14 of 35 against
19.9. Since 1 November the statistical favourite won 53.5% of 202 matches against 53.1% expected; draws forecast
24.2%, actual 24.9%. Bad luck, not a broken model. Tested on the out-of-sample record (4,137 matches, including
the weekend), weights or settings fitted on earlier seasons, judged on 2026-27 (RPS):
- Trees, rolling monthly: current 0.2016; + draw rate, short-term form and league context 0.2020; bigger trees
  0.2022; slower learning 0.2016; half-life 4: 0.2019, 8: 0.2015, 10: 0.2015 (2024-26 unchanged within 0.0003).
- Combiner: current pool 0.1971; stacking model (9 log-probabilities plus intercepts, three penalties)
  0.1979-0.1980; recency-weighted pool 0.1971; odds plus a draw adjustment 0.1970.
- Statistical model, xi 0.0013-0.0026 by shrink 1.5-3: within 0.0005 of the current 0.0019 / 2.0, gains in one
  season offset in another.
All within noise or worse. The models already retrain after every matchday; what limits them is information
(team news, line-ups, odds nearer kick-off), not settings.
