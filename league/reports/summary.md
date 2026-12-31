# Graded predictions

156 model forecasts graded, last result 2026-12-30.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 146 | 0.5   | 0.212 |     1.016 |   0.609 |      0.589 |      0.575 |       0.068 |
| market   | 156 | 0.506 | 0.206 |     1.006 |   0.601 |    nan     |    nan     |     nan     |
| model    | 156 | 0.513 | 0.206 |     1.004 |   0.6   |      0.577 |      0.583 |       0.103 |
| trees    | 146 | 0.507 | 0.213 |     1.021 |   0.612 |      0.623 |      0.603 |       0.096 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.517 | 0.181 |     0.982 |   0.588 |      0.483 |      0.533 |       0.117 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        80 |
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

1860 player forecasts in 104 matches: 181 scored against 213.3 expected. Brier 0.0815 (season-rate baseline 0.0838).

| band    |    n |   predicted |   observed |
|:--------|-----:|------------:|-----------:|
| 0-10%   | 1069 |       0.052 |      0.042 |
| 10-20%  |  481 |       0.146 |      0.129 |
| 20-30%  |  224 |       0.242 |      0.179 |
| 30-40%  |   58 |       0.346 |      0.362 |
| 40-50%  |   22 |       0.441 |      0.364 |
| 50-100% |    6 |       0.589 |      0.833 |
