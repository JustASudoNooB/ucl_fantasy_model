# Graded predictions

149 model forecasts graded, last result 2026-12-29.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 139 | 0.482 | 0.216 |     1.032 |   0.62  |      0.59  |      0.583 |       0.072 |
| market   | 149 | 0.49  | 0.209 |     1.018 |   0.61  |    nan     |    nan     |     nan     |
| model    | 149 | 0.497 | 0.209 |     1.014 |   0.607 |      0.577 |      0.591 |       0.107 |
| trees    | 139 | 0.496 | 0.217 |     1.034 |   0.622 |      0.626 |      0.612 |       0.101 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.472 | 0.185 |     1.009 |   0.608 |      0.472 |      0.547 |       0.132 |
| La Liga        | 0.593 | 0.172 |     0.905 |   0.534 |      0.667 |      0.556 |       0.148 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        74 |
| close     |        17 |
| miss      |        45 |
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

1626 player forecasts in 97 matches: 163 scored against 194.7 expected. Brier 0.0845 (season-rate baseline 0.0868).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 890 |       0.053 |      0.045 |
| 10-20%  | 444 |       0.147 |      0.126 |
| 20-30%  | 210 |       0.242 |      0.167 |
| 30-40%  |  56 |       0.347 |      0.357 |
| 40-50%  |  20 |       0.442 |      0.35  |
| 50-100% |   6 |       0.589 |      0.833 |
