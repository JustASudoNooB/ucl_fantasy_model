# Graded predictions

141 model forecasts graded, last result 2026-12-26.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 131 | 0.481 | 0.218 |     1.026 |   0.615 |      0.603 |      0.58  |       0.069 |
| market   | 141 | 0.489 | 0.212 |     1.015 |   0.607 |    nan     |    nan     |     nan     |
| model    | 141 | 0.504 | 0.21  |     1.011 |   0.604 |      0.596 |      0.589 |       0.099 |
| trees    | 131 | 0.496 | 0.219 |     1.03  |   0.618 |      0.641 |      0.603 |       0.092 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.489 | 0.187 |     0.998 |   0.598 |      0.511 |      0.533 |       0.111 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        71 |
| close     |        16 |
| miss      |        41 |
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

1381 player forecasts in 88 matches: 148 scored against 174.4 expected. Brier 0.0898 (season-rate baseline 0.092).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 704 |       0.054 |      0.047 |
| 10-20%  | 405 |       0.147 |      0.128 |
| 20-30%  | 197 |       0.242 |      0.173 |
| 30-40%  |  52 |       0.349 |      0.365 |
| 40-50%  |  19 |       0.443 |      0.316 |
| 50-100% |   4 |       0.578 |      1     |
