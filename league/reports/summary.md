# Graded predictions

10 model forecasts graded, last result 2026-12-03.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| market   |  10 |   0.6 | 0.15  |     0.931 |   0.551 |      nan   |      nan   |       nan   |
| model    |  10 |   0.6 | 0.141 |     0.911 |   0.53  |        0.5 |        0.6 |         0.3 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Premier League |   0.6 | 0.141 |     0.911 |    0.53 |        0.5 |        0.6 |         0.3 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |         6 |
| close     |         0 |
| miss      |         4 |
| upset     |         0 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-02 Brentford FC 1-1 Arsenal FC: result rated 26%
- 2026-12-02 AFC Bournemouth 0-0 Brighton & Hove Albion FC: result rated 26%
- 2026-12-03 Tottenham Hotspur FC 1-1 Fulham FC: result rated 27%
- 2026-12-02 Hull City AFC 1-1 Nottingham Forest FC: result rated 28%
- 2026-12-02 Newcastle United FC 2-1 Manchester United FC: result rated 43%
- 2026-12-02 Aston Villa FC 2-1 Everton FC: result rated 47%
- 2026-12-01 Coventry City FC 2-0 Ipswich Town FC: result rated 47%
- 2026-12-02 Chelsea FC 2-1 Crystal Palace FC: result rated 57%
- 2026-12-02 Manchester City FC 2-0 Leeds United FC: result rated 60%
- 2026-12-02 Liverpool FC 2-1 Sunderland AFC: result rated 65%

## Goalscorer forecasts

98 player forecasts in 10 matches: 7 scored against 16.3 expected. Brier 0.0715 (season-rate baseline 0.0796).

| band   |   n |   predicted |   observed |
|:-------|----:|------------:|-----------:|
| 0-10%  |  24 |       0.069 |      0     |
| 10-20% |  47 |       0.152 |      0.064 |
| 20-30% |  20 |       0.245 |      0.1   |
| 30-40% |   5 |       0.33  |      0.2   |
| 40-50% |   2 |       0.466 |      0.5   |
