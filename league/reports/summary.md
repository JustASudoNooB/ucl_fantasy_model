# Graded predictions

157 model forecasts graded, last result 2027-01-01.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 147 | 0.503 | 0.211 |     1.014 |   0.607 |      0.585 |      0.571 |       0.068 |
| market   | 157 | 0.51  | 0.206 |     1.003 |   0.599 |    nan     |    nan     |     nan     |
| model    | 157 | 0.516 | 0.206 |     1.002 |   0.598 |      0.573 |      0.586 |       0.102 |
| trees    | 147 | 0.51  | 0.213 |     1.018 |   0.61  |      0.619 |      0.599 |       0.095 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.525 | 0.181 |     0.978 |   0.584 |      0.475 |      0.541 |       0.115 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        81 |
| close     |        17 |
| miss      |        46 |
| upset     |        13 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-14 Juventus FC 1-2 AC Monza: result rated 10%
- 2026-12-05 SSC Napoli 0-1 US Lecce: result rated 10%
- 2026-12-05 Racing Club de Lens 0-1 Le Havre AC: result rated 12%
- 2026-12-05 AC Monza 2-0 Como 1907: result rated 13%
- 2026-12-13 TSG 1899 Hoffenheim 3-1 FC Bayern München: result rated 14%
- 2026-12-13 FC Internazionale Milano 3-3 Torino FC: result rated 15%
- 2026-12-05 RB Leipzig 1-3 1. FSV Mainz 05: result rated 16%
- 2026-12-12 Real Betis Balompié 1-1 Real Racing Club de Santander: result rated 17%
- 2026-12-12 Stade Brestois 29 0-1 ES Troyes AC: result rated 18%
- 2026-12-19 AFC Bournemouth 1-1 Coventry City FC: result rated 19%

## Goalscorer forecasts

1873 player forecasts in 106 matches: 184 scored against 215.8 expected. Brier 0.0823 (season-rate baseline 0.0844).

| band    |    n |   predicted |   observed |
|:--------|-----:|------------:|-----------:|
| 0-10%   | 1074 |       0.052 |      0.042 |
| 10-20%  |  485 |       0.146 |      0.132 |
| 20-30%  |  224 |       0.242 |      0.179 |
| 30-40%  |   61 |       0.347 |      0.361 |
| 40-50%  |   23 |       0.443 |      0.348 |
| 50-100% |    6 |       0.589 |      0.833 |
