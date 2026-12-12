# Graded predictions

68 model forecasts graded, last result 2026-12-12.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  58 | 0.448 | 0.219 |     1.057 |   0.634 |      0.586 |      0.586 |       0.069 |
| market   |  68 | 0.471 | 0.21  |     1.039 |   0.623 |    nan     |    nan     |     nan     |
| model    |  68 | 0.441 | 0.205 |     1.025 |   0.611 |      0.544 |      0.603 |       0.132 |
| trees    |  58 | 0.448 | 0.224 |     1.07  |   0.646 |      0.603 |      0.586 |       0.103 |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.5   | 0.201 |     0.894 |   0.523 |      0.714 |      0.929 |       0.071 |
| Premier League | 0.375 | 0.18  |     1.063 |   0.642 |      0.5   |      0.5   |       0.208 |
| La Liga        | 0.5   | 0.202 |     0.944 |   0.56  |      0.6   |      0.6   |       0.1   |
| Ligue 1        | 0.6   | 0.208 |     0.972 |   0.574 |      0.3   |      0.2   |       0.1   |
| Serie A        | 0.3   | 0.27  |     1.254 |   0.751 |      0.6   |      0.8   |       0.1   |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        30 |
| close     |         7 |
| miss      |        24 |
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
- 2026-12-12 Manchester City FC 3-3 Chelsea FC: result rated 22%

## Goalscorer forecasts

649 player forecasts in 49 matches: 70 scored against 91.7 expected. Brier 0.0917 (season-rate baseline 0.0953).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 282 |       0.059 |      0.05  |
| 10-20%  | 215 |       0.148 |      0.107 |
| 20-30%  | 109 |       0.243 |      0.165 |
| 30-40%  |  28 |       0.348 |      0.286 |
| 40-50%  |  12 |       0.444 |      0.333 |
| 50-100% |   3 |       0.569 |      1     |
