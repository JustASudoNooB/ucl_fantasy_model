# Graded predictions

35 model forecasts graded, last result 2026-12-05.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  25 |  0.32 | 0.271 |     1.244 |   0.76  |      0.64  |      0.48  |       0.04  |
| market   |  35 |  0.4  | 0.233 |     1.142 |   0.693 |    nan     |    nan     |     nan     |
| model    |  35 |  0.4  | 0.222 |     1.114 |   0.67  |      0.486 |      0.543 |       0.143 |
| trees    |  25 |  0.36 | 0.26  |     1.21  |   0.74  |      0.56  |      0.48  |       0.08  |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.571 | 0.202 |     0.895 |   0.524 |      0.571 |      0.857 |       0.143 |
| Premier League | 0.471 | 0.164 |     0.988 |   0.584 |      0.529 |      0.588 |       0.235 |
| La Liga        | 0     | 0.155 |     1.336 |   0.853 |      0     |      0     |       0     |
| Ligue 1        | 0.333 | 0.268 |     1.239 |   0.766 |      0.167 |      0     |       0     |
| Serie A        | 0     | 0.452 |     1.792 |   1.102 |      0.75  |      0.75  |       0     |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        14 |
| close     |         2 |
| miss      |        13 |
| upset     |         6 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-05 SSC Napoli 0-1 US Lecce: result rated 10%
- 2026-12-05 Racing Club de Lens 0-1 Le Havre AC: result rated 12%
- 2026-12-05 AC Monza 2-0 Como 1907: result rated 13%
- 2026-12-05 RB Leipzig 1-3 1. FSV Mainz 05: result rated 16%
- 2026-12-05 AFC Bournemouth 0-2 Hull City AFC: result rated 19%
- 2026-12-05 Frosinone Calcio 4-4 FC Internazionale Milano: result rated 19%
- 2026-12-05 Paris FC 0-0 Le Mans FC: result rated 22%
- 2026-12-05 Lille OSC 1-1 AJ Auxerre: result rated 22%
- 2026-12-05 SC Freiburg 1-1 TSG 1899 Hoffenheim: result rated 23%
- 2026-12-05 Aston Villa FC 3-3 Crystal Palace FC: result rated 24%

## Goalscorer forecasts

325 player forecasts in 30 matches: 22 scored against 55.5 expected. Brier 0.0701 (season-rate baseline 0.0796).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   |  78 |       0.07  |      0     |
| 10-20%  | 152 |       0.148 |      0.053 |
| 20-30%  |  64 |       0.244 |      0.094 |
| 30-40%  |  21 |       0.344 |      0.238 |
| 40-50%  |   8 |       0.448 |      0.25  |
| 50-100% |   2 |       0.567 |      0.5   |
