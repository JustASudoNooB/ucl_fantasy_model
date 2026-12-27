# Graded predictions

143 model forecasts graded, last result 2026-12-26.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 133 | 0.481 | 0.217 |     1.027 |   0.616 |      0.602 |      0.586 |       0.068 |
| market   | 143 | 0.49  | 0.211 |     1.017 |   0.609 |    nan     |    nan     |     nan     |
| model    | 143 | 0.503 | 0.21  |     1.011 |   0.604 |      0.594 |      0.594 |       0.105 |
| trees    | 133 | 0.496 | 0.218 |     1.031 |   0.619 |      0.639 |      0.609 |       0.098 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.489 | 0.185 |     0.999 |   0.599 |      0.511 |      0.553 |       0.128 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        72 |
| close     |        16 |
| miss      |        42 |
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

1380 player forecasts in 89 matches: 148 scored against 174.1 expected. Brier 0.0898 (season-rate baseline 0.0921).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 703 |       0.054 |      0.047 |
| 10-20%  | 405 |       0.147 |      0.128 |
| 20-30%  | 197 |       0.242 |      0.173 |
| 30-40%  |  52 |       0.349 |      0.365 |
| 40-50%  |  19 |       0.443 |      0.316 |
| 50-100% |   4 |       0.578 |      1     |
