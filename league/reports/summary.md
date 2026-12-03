# Graded predictions

9 model forecasts graded, last result 2026-12-02.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| market   |   9 | 0.667 | 0.147 |     0.879 |   0.511 |    nan     |    nan     |     nan     |
| model    |   9 | 0.667 | 0.142 |     0.867 |   0.499 |      0.556 |      0.556 |       0.222 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Premier League | 0.667 | 0.142 |     0.867 |   0.499 |      0.556 |      0.556 |       0.222 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |         6 |
| close     |         0 |
| miss      |         3 |
| upset     |         0 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-02 Brentford FC 1-1 Arsenal FC: result rated 26%
- 2026-12-02 AFC Bournemouth 0-0 Brighton & Hove Albion FC: result rated 26%
- 2026-12-02 Hull City AFC 1-1 Nottingham Forest FC: result rated 28%
- 2026-12-02 Newcastle United FC 2-1 Manchester United FC: result rated 43%
- 2026-12-02 Aston Villa FC 2-1 Everton FC: result rated 47%
- 2026-12-01 Coventry City FC 2-0 Ipswich Town FC: result rated 47%
- 2026-12-02 Chelsea FC 2-1 Crystal Palace FC: result rated 57%
- 2026-12-02 Manchester City FC 2-0 Leeds United FC: result rated 60%
- 2026-12-02 Liverpool FC 2-1 Sunderland AFC: result rated 65%

## Goalscorer forecasts

84 player forecasts in 8 matches: 6 scored against 14.0 expected. Brier 0.0721 (season-rate baseline 0.0817).

| band   |   n |   predicted |   observed |
|:-------|----:|------------:|-----------:|
| 0-10%  |  23 |       0.068 |      0     |
| 10-20% |  38 |       0.153 |      0.079 |
| 20-30% |  16 |       0.253 |      0.062 |
| 30-40% |   5 |       0.33  |      0.2   |
| 40-50% |   2 |       0.466 |      0.5   |
