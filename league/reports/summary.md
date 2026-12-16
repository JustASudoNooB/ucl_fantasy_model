# Graded predictions

99 model forecasts graded, last result 2026-12-14.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  89 | 0.404 | 0.233 |     1.093 |   0.661 |      0.618 |      0.573 |       0.079 |
| market   |  99 | 0.424 | 0.224 |     1.073 |   0.648 |    nan     |    nan     |     nan     |
| model    |  99 | 0.434 | 0.219 |     1.06  |   0.638 |      0.606 |      0.586 |       0.121 |
| trees    |  89 | 0.427 | 0.235 |     1.101 |   0.667 |      0.652 |      0.607 |       0.101 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.471 | 0.232 |     0.966 |   0.572 |      0.765 |      0.882 |       0.059 |
| Premier League | 0.433 | 0.179 |     1.019 |   0.611 |      0.567 |      0.5   |       0.167 |
| La Liga        | 0.412 | 0.182 |     1.041 |   0.633 |      0.588 |      0.647 |       0.176 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.333 | 0.273 |     1.244 |   0.752 |      0.722 |      0.611 |       0.111 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        43 |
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

1066 player forecasts in 73 matches: 117 scored against 143.5 expected. Brier 0.091 (season-rate baseline 0.0937).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 491 |       0.056 |      0.043 |
| 10-20%  | 342 |       0.147 |      0.12  |
| 20-30%  | 167 |       0.242 |      0.174 |
| 30-40%  |  49 |       0.349 |      0.367 |
| 40-50%  |  14 |       0.441 |      0.357 |
| 50-100% |   3 |       0.569 |      1     |
