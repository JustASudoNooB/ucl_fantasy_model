# Graded predictions

117 model forecasts graded, last result 2026-12-19.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 107 | 0.439 | 0.223 |     1.056 |   0.636 |      0.617 |      0.579 |       0.084 |
| market   | 117 | 0.453 | 0.216 |     1.042 |   0.627 |    nan     |    nan     |     nan     |
| model    | 117 | 0.462 | 0.212 |     1.034 |   0.62  |      0.607 |      0.598 |       0.12  |
| trees    | 107 | 0.458 | 0.224 |     1.064 |   0.642 |      0.654 |      0.626 |       0.112 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.522 | 0.207 |     0.937 |   0.553 |      0.696 |      0.826 |       0.043 |
| Premier League | 0.457 | 0.182 |     1.01  |   0.607 |      0.571 |      0.543 |       0.143 |
| La Liga        | 0.476 | 0.179 |     0.975 |   0.585 |      0.667 |      0.619 |       0.19  |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.333 | 0.266 |     1.225 |   0.741 |      0.667 |      0.619 |       0.143 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        54 |
| close     |        14 |
| miss      |        36 |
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

1110 player forecasts in 78 matches: 125 scored against 150.5 expected. Brier 0.0932 (season-rate baseline 0.0954).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 507 |       0.056 |      0.043 |
| 10-20%  | 358 |       0.147 |      0.128 |
| 20-30%  | 175 |       0.242 |      0.171 |
| 30-40%  |  50 |       0.35  |      0.36  |
| 40-50%  |  16 |       0.439 |      0.312 |
| 50-100% |   4 |       0.578 |      1     |
