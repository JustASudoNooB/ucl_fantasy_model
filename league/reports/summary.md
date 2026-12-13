# Graded predictions

88 model forecasts graded, last result 2026-12-13.
Lower is better for RPS, log loss and Brier; hit columns are shares (0-1).

## By source

| source   |   n |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------|----:|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| combined |  78 | 0.423 | 0.231 |     1.078 |   0.651 |      0.603 |      0.577 |       0.064 |
| market   |  88 | 0.443 | 0.221 |     1.06  |   0.639 |    nan     |    nan     |     nan     |
| model    |  88 | 0.443 | 0.218 |     1.048 |   0.63  |      0.58  |      0.591 |       0.114 |
| trees    |  78 | 0.449 | 0.233 |     1.086 |   0.658 |      0.615 |      0.603 |       0.09  |

## Model by league

| league         |   hit |   rps |   logloss |   brier |   over_hit |   btts_hit |   score_hit |
|:---------------|------:|------:|----------:|--------:|-----------:|-----------:|------------:|
| Bundesliga     | 0.438 | 0.235 |     0.979 |   0.581 |      0.75  |      0.938 |       0.062 |
| Premier League | 0.429 | 0.173 |     1.019 |   0.611 |      0.536 |      0.5   |       0.179 |
| La Liga        | 0.462 | 0.195 |     1.002 |   0.606 |      0.615 |      0.615 |       0.154 |
| Ligue 1        | 0.562 | 0.255 |     1.05  |   0.631 |      0.375 |      0.312 |       0.062 |
| Serie A        | 0.333 | 0.266 |     1.213 |   0.737 |      0.667 |      0.667 |       0.067 |

## Model verdicts

hit: the favourite won. close: lost, but the result had 30% or more. miss: 20-30%. upset: under 20%.

| verdict   |   matches |
|:----------|----------:|
| hit       |        39 |
| close     |        11 |
| miss      |        28 |
| upset     |        10 |

## Biggest upsets (lowest probability given to what happened)

- 2026-12-05 SSC Napoli 0-1 US Lecce: result rated 10%
- 2026-12-05 Racing Club de Lens 0-1 Le Havre AC: result rated 12%
- 2026-12-05 AC Monza 2-0 Como 1907: result rated 13%
- 2026-12-13 TSG 1899 Hoffenheim 3-1 FC Bayern München: result rated 14%
- 2026-12-13 FC Internazionale Milano 3-3 Torino FC: result rated 15%
- 2026-12-05 RB Leipzig 1-3 1. FSV Mainz 05: result rated 16%
- 2026-12-12 Stade Brestois 29 0-1 ES Troyes AC: result rated 18%
- 2026-12-05 AFC Bournemouth 0-2 Hull City AFC: result rated 19%
- 2026-12-06 Club Atlético de Madrid 5-6 Real Betis Balompié: result rated 19%
- 2026-12-05 Frosinone Calcio 4-4 FC Internazionale Milano: result rated 19%

## Goalscorer forecasts

799 player forecasts in 65 matches: 98 scored against 117.8 expected. Brier 0.1018 (season-rate baseline 0.1058).

| band    |   n |   predicted |   observed |
|:--------|----:|------------:|-----------:|
| 0-10%   | 312 |       0.059 |      0.054 |
| 10-20%  | 287 |       0.149 |      0.122 |
| 20-30%  | 141 |       0.242 |      0.17  |
| 30-40%  |  43 |       0.35  |      0.349 |
| 40-50%  |  13 |       0.443 |      0.308 |
| 50-100% |   3 |       0.569 |      1     |
