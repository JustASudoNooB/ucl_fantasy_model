# Graded predictions

98 model forecasts graded, last result 2026-12-14.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  88 | 0.409 | 0.23  |     1.087 |   0.657 |      0.614 |      0.58  |       0.08  |
| market   |  98 | 0.429 | 0.222 |     1.068 |   0.645 |    nan     |    nan     |     nan     |
| model    |  98 | 0.429 | 0.219 |     1.062 |   0.638 |      0.602 |      0.592 |       0.122 |
| trees    |  88 | 0.432 | 0.234 |     1.1   |   0.667 |      0.648 |      0.602 |       0.102 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.471 | 0.232 |     0.966 |   0.572 |      0.765 |      0.882 |       0.059 |
| Premier League | 0.414 | 0.177 |     1.022 |   0.613 |      0.552 |      0.517 |       0.172 |
| La Liga        | 0.412 | 0.182 |     1.041 |   0.633 |      0.588 |      0.647 |       0.176 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.333 | 0.273 |     1.244 |   0.752 |      0.722 |      0.611 |       0.111 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        42 |
| close     |        13 |
| miss      |        31 |
| upset     |        12 |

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
- 2026-12-05 AFC Bournemouth 0-2 Hull City AFC: result rated 19%

## Goalscorer forecasts

840 player forecasts in 69 matches: 102 scored against 124.6 expected. Brier 0.1009 (season-rate baseline 0.1042).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 323 |       0.06  |      0.053 |
| 10-20%  | 303 |       0.148 |      0.119 |
| 20-30%  | 151 |       0.242 |      0.166 |
| 30-40%  |  47 |       0.35  |      0.362 |
| 40-50%  |  13 |       0.443 |      0.308 |
| 50-100% |   3 |       0.569 |      1     |
