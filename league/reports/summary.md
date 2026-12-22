# Graded predictions

136 model forecasts graded, last result 2026-12-21.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 126 | 0.476 | 0.217 |     1.024 |   0.613 |      0.619 |      0.595 |       0.071 |
| market   | 136 | 0.485 | 0.211 |     1.013 |   0.606 |    nan     |    nan     |     nan     |
| model    | 136 | 0.5   | 0.209 |     1.008 |   0.602 |      0.61  |      0.603 |       0.103 |
| trees    | 126 | 0.5   | 0.218 |     1.029 |   0.617 |      0.659 |      0.627 |       0.095 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.475 | 0.179 |     0.984 |   0.588 |      0.55  |      0.575 |       0.125 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        68 |
| close     |        16 |
| miss      |        39 |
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

1343 player forecasts in 84 matches: 143 scored against 168.8 expected. Brier 0.0887 (season-rate baseline 0.0912).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 687 |       0.054 |      0.045 |
| 10-20%  | 395 |       0.147 |      0.129 |
| 20-30%  | 188 |       0.242 |      0.17  |
| 30-40%  |  52 |       0.349 |      0.365 |
| 40-50%  |  17 |       0.442 |      0.353 |
| 50-100% |   4 |       0.578 |      1     |
