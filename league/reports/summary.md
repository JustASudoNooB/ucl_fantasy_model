# Graded predictions

134 model forecasts graded, last result 2026-12-20.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 124 | 0.476 | 0.216 |     1.025 |   0.614 |      0.621 |      0.597 |       0.073 |
| market   | 134 | 0.485 | 0.21  |     1.013 |   0.606 |    nan     |    nan     |     nan     |
| model    | 134 | 0.5   | 0.208 |     1.008 |   0.602 |      0.612 |      0.604 |       0.104 |
| trees    | 124 | 0.5   | 0.217 |     1.03  |   0.617 |      0.661 |      0.629 |       0.097 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.538 | 0.212 |     0.939 |   0.555 |      0.731 |      0.846 |       0.038 |
| Premier League | 0.487 | 0.174 |     0.977 |   0.583 |      0.564 |      0.59  |       0.128 |
| La Liga        | 0.577 | 0.172 |     0.912 |   0.539 |      0.654 |      0.538 |       0.154 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.385 | 0.259 |     1.189 |   0.718 |      0.654 |      0.615 |       0.115 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        67 |
| close     |        16 |
| miss      |        38 |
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

1142 player forecasts in 82 matches: 131 scored against 155.4 expected. Brier 0.0941 (season-rate baseline 0.0966).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 523 |       0.057 |      0.042 |
| 10-20%  | 363 |       0.147 |      0.132 |
| 20-30%  | 183 |       0.242 |      0.175 |
| 30-40%  |  52 |       0.349 |      0.365 |
| 40-50%  |  17 |       0.442 |      0.353 |
| 50-100% |   4 |       0.578 |      1     |
