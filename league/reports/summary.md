# Graded predictions

55 model forecasts graded, last result 2026-12-06.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  45 | 0.4   | 0.234 |     1.109 |   0.669 |      0.578 |      0.6   |       0.067 |
| market   |  55 | 0.436 | 0.219 |     1.076 |   0.648 |    nan     |    nan     |     nan     |
| model    |  55 | 0.436 | 0.211 |     1.052 |   0.629 |      0.527 |      0.6   |       0.145 |
| trees    |  45 | 0.422 | 0.232 |     1.101 |   0.666 |      0.578 |      0.578 |       0.089 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.556 | 0.205 |     0.878 |   0.513 |      0.556 |      0.889 |       0.111 |
| Premier League | 0.4   | 0.177 |     1.047 |   0.628 |      0.5   |      0.55  |       0.25  |
| La Liga        | 0.444 | 0.217 |     1.003 |   0.603 |      0.556 |      0.667 |       0.111 |
| Ligue 1        | 0.556 | 0.223 |     1.033 |   0.617 |      0.333 |      0.222 |       0     |
| Serie A        | 0.25  | 0.278 |     1.338 |   0.803 |      0.75  |      0.75  |       0.125 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        24 |
| close     |         3 |
| miss      |        21 |
| upset     |         7 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-05 SSC Napoli 0-1 US Lecce: result rated 10%
- 2026-12-05 Racing Club de Lens 0-1 Le Havre AC: result rated 12%
- 2026-12-05 AC Monza 2-0 Como 1907: result rated 13%
- 2026-12-05 RB Leipzig 1-3 1. FSV Mainz 05: result rated 16%
- 2026-12-05 AFC Bournemouth 0-2 Hull City AFC: result rated 19%
- 2026-12-06 Club Atlético de Madrid 5-6 Real Betis Balompié: result rated 19%
- 2026-12-05 Frosinone Calcio 4-4 FC Internazionale Milano: result rated 19%
- 2026-12-06 Newcastle United FC 0-1 Sunderland AFC: result rated 21%
- 2026-12-05 Paris FC 0-0 Le Mans FC: result rated 22%
- 2026-12-05 Lille OSC 1-1 AJ Auxerre: result rated 22%

## Goalscorer forecasts

593 player forecasts in 42 matches: 60 scored against 82.2 expected. Brier 0.0882 (season-rate baseline 0.0913).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 262 |       0.058 |      0.053 |
| 10-20%  | 198 |       0.148 |      0.091 |
| 20-30%  |  95 |       0.242 |      0.158 |
| 30-40%  |  25 |       0.35  |      0.28  |
| 40-50%  |  11 |       0.446 |      0.364 |
| 50-100% |   2 |       0.554 |      1     |
