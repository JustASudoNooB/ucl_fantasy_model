# Graded predictions

58 model forecasts graded, last result 2026-12-07.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  48 | 0.438 | 0.227 |     1.075 |   0.646 |      0.562 |      0.583 |       0.062 |
| market   |  58 | 0.466 | 0.214 |     1.051 |   0.631 |    nan     |    nan     |     nan     |
| model    |  58 | 0.448 | 0.209 |     1.036 |   0.618 |      0.517 |      0.603 |       0.138 |
| trees    |  48 | 0.438 | 0.229 |     1.079 |   0.651 |      0.562 |      0.583 |       0.083 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.556 | 0.205 |     0.878 |   0.513 |      0.556 |      0.889 |       0.111 |
| Premier League | 0.4   | 0.177 |     1.047 |   0.628 |      0.5   |      0.55  |       0.25  |
| La Liga        | 0.5   | 0.202 |     0.944 |   0.56  |      0.6   |      0.6   |       0.1   |
| Ligue 1        | 0.556 | 0.223 |     1.033 |   0.617 |      0.333 |      0.222 |       0     |
| Serie A        | 0.3   | 0.27  |     1.254 |   0.751 |      0.6   |      0.8   |       0.1   |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        26 |
| close     |         4 |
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

612 player forecasts in 44 matches: 64 scored against 85.6 expected. Brier 0.0901 (season-rate baseline 0.0938).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 266 |       0.058 |      0.053 |
| 10-20%  | 206 |       0.148 |      0.097 |
| 20-30%  | 101 |       0.243 |      0.158 |
| 30-40%  |  26 |       0.348 |      0.308 |
| 40-50%  |  11 |       0.446 |      0.364 |
| 50-100% |   2 |       0.554 |      1     |
