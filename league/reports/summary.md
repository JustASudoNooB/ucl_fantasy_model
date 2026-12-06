# Graded predictions

40 model forecasts graded, last result 2026-12-06.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  30 | 0.367 | 0.249 |     1.159 |   0.702 |      0.633 |      0.5   |       0.033 |
| market   |  40 | 0.425 | 0.222 |     1.093 |   0.659 |    nan     |    nan     |     nan     |
| model    |  40 | 0.425 | 0.213 |     1.072 |   0.642 |      0.525 |      0.55  |       0.125 |
| trees    |  30 | 0.4   | 0.245 |     1.147 |   0.696 |      0.6   |      0.567 |       0.067 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.571 | 0.202 |     0.895 |   0.524 |      0.571 |      0.857 |       0.143 |
| Premier League | 0.471 | 0.164 |     0.988 |   0.584 |      0.529 |      0.588 |       0.235 |
| La Liga        | 0.6   | 0.154 |     0.788 |   0.453 |      0.8   |      0.6   |       0     |
| Ligue 1        | 0.333 | 0.268 |     1.239 |   0.766 |      0.167 |      0     |       0     |
| Serie A        | 0     | 0.388 |     1.693 |   1.042 |      0.6   |      0.6   |       0     |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        17 |
| close     |         2 |
| miss      |        15 |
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

271 player forecasts in 26 matches: 25 scored against 46.6 expected. Brier 0.0809 (season-rate baseline 0.0886).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   |  67 |       0.071 |      0     |
| 10-20%  | 123 |       0.148 |      0.081 |
| 20-30%  |  55 |       0.243 |      0.091 |
| 30-40%  |  16 |       0.347 |      0.375 |
| 40-50%  |   8 |       0.448 |      0.25  |
| 50-100% |   2 |       0.554 |      1     |
