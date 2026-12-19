# Graded predictions

112 model forecasts graded, last result 2026-12-19.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined | 102 | 0.422 | 0.224 |     1.07  |   0.646 |      0.618 |      0.588 |       0.078 |
| market   | 112 | 0.438 | 0.217 |     1.054 |   0.635 |    nan     |    nan     |     nan     |
| model    | 112 | 0.446 | 0.214 |     1.048 |   0.63  |      0.607 |      0.607 |       0.116 |
| trees    | 102 | 0.441 | 0.226 |     1.078 |   0.652 |      0.647 |      0.637 |       0.108 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.5   | 0.205 |     0.939 |   0.554 |      0.727 |      0.864 |       0.045 |
| Premier League | 0.441 | 0.184 |     1.023 |   0.617 |      0.559 |      0.529 |       0.147 |
| La Liga        | 0.421 | 0.187 |     1.028 |   0.622 |      0.632 |      0.632 |       0.158 |
| Ligue 1        | 0.529 | 0.258 |     1.052 |   0.633 |      0.412 |      0.353 |       0.059 |
| Serie A        | 0.35  | 0.263 |     1.227 |   0.741 |      0.7   |      0.65  |       0.15  |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        50 |
| close     |        13 |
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

1102 player forecasts in 77 matches: 123 scored against 148.9 expected. Brier 0.0922 (season-rate baseline 0.0944).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 506 |       0.056 |      0.043 |
| 10-20%  | 355 |       0.147 |      0.124 |
| 20-30%  | 172 |       0.242 |      0.174 |
| 30-40%  |  50 |       0.35  |      0.36  |
| 40-50%  |  15 |       0.44  |      0.333 |
| 50-100% |   4 |       0.578 |      1     |
