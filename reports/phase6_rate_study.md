# Phase 6-2..6-4: alert rates, T8 gate, T7 recent years

Run `P6-20261104T233801Z-b9d17e5b` (commit `b51bd9fe35e2037ee3c7a723b9c7f00e9543616d`, config sha256 `b9d17e5bcb6a8505…`). Generated from `experiments/phase6/P6-20261104T233801Z-b9d17e5b/`; do not edit by hand. Plan: `docs/phase6_plan.md`.

**Development period only** (outer years 2016-2023 of Phase 5 run `P5-20261104T124536Z-07ec318b`). These years were used for model selection in Phases 3-5, so nothing here is independent evidence. The final OOS period was not read (oos_evaluated = False).

Intervals: 90 % moving-block bootstrap (block 20, 2,000 replicates, same rows for every model and rate). They are **unadjusted** for the choice among 3 rates and 2 candidates; `Bonf. lo` is the Bonferroni (m = 6) lower bound, shown as a sensitivity. Intervals reported for the selected rate are post-selection, exploratory intervals.

## OOS isolation

- Study re-run with random values in every final-OOS row: identical output = **True** (sha256 `17f36c96f36e92da…`).
- Features and labels rebuilt from sources with random OOS prices: development rows identical = features **True**, labels **True** (3336 rows).

## T7 — barrier_vol__h3__any (horizon 3 sessions)

Phase 5 outer scores reproduced (max abs diff 0.0e+00); reference before every outer year: True; inner folds separated: True; vol-rank ABSTAIN days: 0.

### Day-level (selection uses these only)

| rate | score | days | events | base | alert rate | alert days | precision | 90% CI | Bonf. lo | recall | F1 | lead | HIGH ALERT prec. | WARNING prec. | WATCH prec. |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | model | 2002 | 239 | 0.119 | 0.029 | 59 | 0.322 | 0.209 .. 0.490 | 0.152 | 0.079 | 0.128 | 2.05 | 0.250 (32) | 0.407 (27) | 0.268 (82) |
| 0.05 | volrank | 2002 | 239 | 0.119 | 0.061 | 123 | 0.057 | 0.000 .. 0.114 | 0.000 | 0.029 | 0.039 | 2.57 | 0.103 (68) | 0.000 (55) | 0.058 (103) |
| 0.1 | model | 2002 | 239 | 0.119 | 0.070 | 141 | 0.291 | 0.222 .. 0.370 | 0.194 | 0.172 | 0.216 | 2.22 | 0.322 (59) | 0.268 (82) | 0.208 (154) |
| 0.1 | volrank | 2002 | 239 | 0.119 | 0.113 | 226 | 0.058 | 0.020 .. 0.102 | 0.010 | 0.054 | 0.056 | 2.62 | 0.057 (123) | 0.058 (103) | 0.039 (155) |
| 0.15 | model | 2002 | 239 | 0.119 | 0.105 | 211 | 0.280 | 0.224 .. 0.342 | 0.203 | 0.247 | 0.262 | 2.27 | 0.303 (89) | 0.262 (122) | 0.186 (291) |
| 0.15 | volrank | 2002 | 239 | 0.119 | 0.153 | 306 | 0.049 | 0.018 .. 0.085 | 0.011 | 0.063 | 0.055 | 2.60 | 0.049 (183) | 0.049 (123) | 0.059 (237) |

Paired precision difference, model − vol-rank (same days, same replicates):

| rate | 90% CI | Bonf. lo |
|---|---|---:|
| model@0.05-volrank@0.05 | 0.134 .. 0.449 | 0.080 |
| model@0.1-volrank@0.1 | 0.153 .. 0.323 | 0.116 |
| model@0.15-volrank@0.15 | 0.166 .. 0.303 | 0.138 |

### By year (day-level precision / base rate, alert days)

| rate | score | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|---|---|---|
| 0.05 | model | 0.14 / 0.12 (7) | 1.00 / 0.13 (2) | 0.38 / 0.15 (8) | 0.14 / 0.15 (7) | n/a / 0.10 (0) | 0.80 / 0.14 (10) | 0.00 / 0.08 (7) | 0.22 / 0.10 (18) |
| 0.05 | volrank | 0.00 / 0.12 (7) | n/a / 0.13 (0) | 0.03 / 0.15 (66) | 0.00 / 0.15 (1) | 0.16 / 0.10 (31) | n/a / 0.14 (0) | 0.00 / 0.08 (18) | n/a / 0.10 (0) |
| 0.1 | model | 0.27 / 0.12 (22) | 0.75 / 0.13 (4) | 0.41 / 0.15 (17) | 0.38 / 0.15 (13) | 1.00 / 0.10 (1) | 0.45 / 0.14 (29) | 0.06 / 0.08 (18) | 0.14 / 0.10 (37) |
| 0.1 | volrank | 0.03 / 0.12 (35) | n/a / 0.13 (0) | 0.04 / 0.15 (73) | 0.00 / 0.15 (11) | 0.19 / 0.10 (37) | n/a / 0.14 (0) | 0.03 / 0.08 (70) | n/a / 0.10 (0) |
| 0.15 | model | 0.28 / 0.12 (36) | 0.64 / 0.13 (14) | 0.38 / 0.15 (24) | 0.35 / 0.15 (17) | 0.44 / 0.10 (9) | 0.35 / 0.14 (37) | 0.05 / 0.08 (22) | 0.13 / 0.10 (52) |
| 0.15 | volrank | 0.02 / 0.12 (48) | 0.00 / 0.13 (16) | 0.04 / 0.15 (78) | 0.00 / 0.15 (17) | 0.15 / 0.10 (54) | n/a / 0.14 (0) | 0.03 / 0.08 (93) | n/a / 0.10 (0) |

### By regime (day-level precision / base rate, events)

| rate | score | regime | days | events | base | alert days | precision | recall |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 0.05 | model | high_vol | 654 | 35 | 0.054 | 12 | 0.083 | 0.029 |
| 0.05 | model | low_vol | 736 | 133 | 0.181 | 37 | 0.459 | 0.128 |
| 0.05 | model | mid_vol | 612 | 71 | 0.116 | 10 | 0.100 | 0.014 |
| 0.05 | model | downtrend | 620 | 60 | 0.097 | 32 | 0.188 | 0.100 |
| 0.05 | model | uptrend | 1382 | 179 | 0.130 | 27 | 0.481 | 0.073 |
| 0.05 | volrank | high_vol | 654 | 35 | 0.054 | 123 | 0.057 | 0.200 |
| 0.05 | volrank | low_vol | 736 | 133 | 0.181 | 0 | n/a | 0.000 |
| 0.05 | volrank | mid_vol | 612 | 71 | 0.116 | 0 | n/a | 0.000 |
| 0.05 | volrank | downtrend | 620 | 60 | 0.097 | 78 | 0.038 | 0.050 |
| 0.05 | volrank | uptrend | 1382 | 179 | 0.130 | 45 | 0.089 | 0.022 |
| 0.1 | model | high_vol | 654 | 35 | 0.054 | 19 | 0.105 | 0.057 |
| 0.1 | model | low_vol | 736 | 133 | 0.181 | 102 | 0.363 | 0.278 |
| 0.1 | model | mid_vol | 612 | 71 | 0.116 | 20 | 0.100 | 0.028 |
| 0.1 | model | downtrend | 620 | 60 | 0.097 | 55 | 0.182 | 0.167 |
| 0.1 | model | uptrend | 1382 | 179 | 0.130 | 86 | 0.360 | 0.173 |
| 0.1 | volrank | high_vol | 654 | 35 | 0.054 | 226 | 0.058 | 0.371 |
| 0.1 | volrank | low_vol | 736 | 133 | 0.181 | 0 | n/a | 0.000 |
| 0.1 | volrank | mid_vol | 612 | 71 | 0.116 | 0 | n/a | 0.000 |
| 0.1 | volrank | downtrend | 620 | 60 | 0.097 | 162 | 0.043 | 0.117 |
| 0.1 | volrank | uptrend | 1382 | 179 | 0.130 | 64 | 0.094 | 0.034 |
| 0.15 | model | high_vol | 654 | 35 | 0.054 | 29 | 0.069 | 0.057 |
| 0.15 | model | low_vol | 736 | 133 | 0.181 | 153 | 0.333 | 0.383 |
| 0.15 | model | mid_vol | 612 | 71 | 0.116 | 29 | 0.207 | 0.085 |
| 0.15 | model | downtrend | 620 | 60 | 0.097 | 71 | 0.169 | 0.200 |
| 0.15 | model | uptrend | 1382 | 179 | 0.130 | 140 | 0.336 | 0.263 |
| 0.15 | volrank | high_vol | 654 | 35 | 0.054 | 306 | 0.049 | 0.429 |
| 0.15 | volrank | low_vol | 736 | 133 | 0.181 | 0 | n/a | 0.000 |
| 0.15 | volrank | mid_vol | 612 | 71 | 0.116 | 0 | n/a | 0.000 |
| 0.15 | volrank | downtrend | 620 | 60 | 0.097 | 214 | 0.037 | 0.133 |
| 0.15 | volrank | uptrend | 1382 | 179 | 0.130 | 92 | 0.076 | 0.039 |

### Episode-level (descriptive, no intervals; not mixed with day-level)

| rate | score | episodes | mean / max length | precision (dedup) | precision incl. duplicates | duplicate episodes | clusters | cluster recall | clusters hit repeatedly |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| 0.05 | model | 40 | 1.48 / 4 | 0.350 | 0.375 | 1 | 131 | 0.107 | 1 |
| 0.05 | volrank | 13 | 9.46 / 31 | 0.154 | 0.154 | 0 | 131 | 0.038 | 0 |
| 0.1 | model | 68 | 2.07 / 10 | 0.397 | 0.397 | 0 | 131 | 0.206 | 0 |
| 0.1 | volrank | 21 | 10.76 / 37 | 0.238 | 0.238 | 0 | 131 | 0.069 | 0 |
| 0.15 | model | 93 | 2.27 / 12 | 0.387 | 0.387 | 0 | 131 | 0.282 | 0 |
| 0.15 | volrank | 27 | 11.33 / 49 | 0.185 | 0.185 | 0 | 131 | 0.076 | 0 |

## T8 — close_fixed__h1__any (horizon 1 sessions)

Phase 5 outer scores reproduced (max abs diff 0.0e+00); reference before every outer year: True; inner folds separated: True; vol-rank ABSTAIN days: 0.

### Day-level (selection uses these only)

| rate | score | days | events | base | alert rate | alert days | precision | 90% CI | Bonf. lo | recall | F1 | lead | HIGH ALERT prec. | WARNING prec. | WATCH prec. |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0.05 | model | 2002 | 635 | 0.317 | 0.111 | 223 | 0.516 | 0.429 .. 0.611 | 0.390 | 0.181 | 0.268 | 1.00 | 0.500 (110) | 0.531 (113) | 0.516 (157) |
| 0.05 | volrank | 2002 | 635 | 0.317 | 0.061 | 123 | 0.537 | 0.381 .. 0.672 | 0.301 | 0.104 | 0.174 | 1.00 | 0.574 (68) | 0.491 (55) | 0.456 (103) |
| 0.1 | model | 2002 | 635 | 0.317 | 0.190 | 380 | 0.516 | 0.449 .. 0.589 | 0.415 | 0.309 | 0.386 | 1.00 | 0.516 (223) | 0.516 (157) | 0.397 (277) |
| 0.1 | volrank | 2002 | 635 | 0.317 | 0.113 | 226 | 0.500 | 0.399 .. 0.602 | 0.348 | 0.178 | 0.262 | 1.00 | 0.537 (123) | 0.456 (103) | 0.484 (155) |
| 0.15 | model | 2002 | 635 | 0.317 | 0.269 | 538 | 0.494 | 0.438 .. 0.554 | 0.409 | 0.419 | 0.454 | 1.00 | 0.522 (314) | 0.455 (224) | 0.384 (333) |
| 0.15 | volrank | 2002 | 635 | 0.317 | 0.152 | 305 | 0.475 | 0.382 .. 0.562 | 0.344 | 0.228 | 0.309 | 1.00 | 0.486 (183) | 0.459 (122) | 0.439 (237) |

Paired precision difference, model − vol-rank (same days, same replicates):

| rate | 90% CI | Bonf. lo |
|---|---|---:|
| model@0.05-volrank@0.05 | -0.103 .. 0.084 | -0.147 |
| model@0.1-volrank@0.1 | -0.065 .. 0.096 | -0.101 |
| model@0.15-volrank@0.15 | -0.050 .. 0.089 | -0.079 |

### By year (day-level precision / base rate, alert days)

| rate | score | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|---|---|---|
| 0.05 | model | 0.36 / 0.18 (42) | n/a / 0.12 (0) | 0.30 / 0.27 (46) | 0.53 / 0.30 (19) | 0.67 / 0.44 (81) | 1.00 / 0.34 (2) | 0.61 / 0.56 (33) | n/a / 0.33 (0) |
| 0.05 | volrank | 0.29 / 0.18 (7) | n/a / 0.12 (0) | 0.39 / 0.27 (66) | 0.00 / 0.30 (1) | 0.90 / 0.44 (31) | n/a / 0.34 (0) | 0.56 / 0.56 (18) | n/a / 0.33 (0) |
| 0.1 | model | 0.29 / 0.18 (51) | n/a / 0.12 (0) | 0.42 / 0.27 (67) | 0.54 / 0.30 (28) | 0.58 / 0.44 (130) | 0.88 / 0.34 (8) | 0.57 / 0.56 (95) | 1.00 / 0.33 (1) |
| 0.1 | volrank | 0.26 / 0.18 (35) | n/a / 0.12 (0) | 0.41 / 0.27 (73) | 0.36 / 0.30 (11) | 0.89 / 0.44 (37) | n/a / 0.34 (0) | 0.53 / 0.56 (70) | n/a / 0.33 (0) |
| 0.15 | model | 0.26 / 0.18 (66) | 1.00 / 0.12 (1) | 0.44 / 0.27 (88) | 0.49 / 0.30 (49) | 0.53 / 0.44 (167) | 0.59 / 0.34 (22) | 0.57 / 0.56 (136) | 0.56 / 0.33 (9) |
| 0.15 | volrank | 0.25 / 0.18 (48) | 0.06 / 0.12 (16) | 0.41 / 0.27 (78) | 0.38 / 0.30 (16) | 0.76 / 0.44 (54) | n/a / 0.34 (0) | 0.57 / 0.56 (93) | n/a / 0.33 (0) |

### By regime (day-level precision / base rate, events)

| rate | score | regime | days | events | base | alert days | precision | recall |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 0.05 | model | high_vol | 654 | 288 | 0.440 | 164 | 0.530 | 0.302 |
| 0.05 | model | low_vol | 736 | 172 | 0.234 | 10 | 0.500 | 0.029 |
| 0.05 | model | mid_vol | 612 | 175 | 0.286 | 49 | 0.469 | 0.131 |
| 0.05 | model | downtrend | 620 | 272 | 0.439 | 166 | 0.488 | 0.298 |
| 0.05 | model | uptrend | 1382 | 363 | 0.263 | 57 | 0.596 | 0.094 |
| 0.05 | volrank | high_vol | 654 | 288 | 0.440 | 123 | 0.537 | 0.229 |
| 0.05 | volrank | low_vol | 736 | 172 | 0.234 | 0 | n/a | 0.000 |
| 0.05 | volrank | mid_vol | 612 | 175 | 0.286 | 0 | n/a | 0.000 |
| 0.05 | volrank | downtrend | 620 | 272 | 0.439 | 78 | 0.513 | 0.147 |
| 0.05 | volrank | uptrend | 1382 | 363 | 0.263 | 45 | 0.578 | 0.072 |
| 0.1 | model | high_vol | 654 | 288 | 0.440 | 258 | 0.570 | 0.510 |
| 0.1 | model | low_vol | 736 | 172 | 0.234 | 24 | 0.458 | 0.064 |
| 0.1 | model | mid_vol | 612 | 175 | 0.286 | 98 | 0.388 | 0.217 |
| 0.1 | model | downtrend | 620 | 272 | 0.439 | 271 | 0.498 | 0.496 |
| 0.1 | model | uptrend | 1382 | 363 | 0.263 | 109 | 0.560 | 0.168 |
| 0.1 | volrank | high_vol | 654 | 288 | 0.440 | 226 | 0.500 | 0.392 |
| 0.1 | volrank | low_vol | 736 | 172 | 0.234 | 0 | n/a | 0.000 |
| 0.1 | volrank | mid_vol | 612 | 175 | 0.286 | 0 | n/a | 0.000 |
| 0.1 | volrank | downtrend | 620 | 272 | 0.439 | 162 | 0.494 | 0.294 |
| 0.1 | volrank | uptrend | 1382 | 363 | 0.263 | 64 | 0.516 | 0.091 |
| 0.15 | model | high_vol | 654 | 288 | 0.440 | 342 | 0.558 | 0.663 |
| 0.15 | model | low_vol | 736 | 172 | 0.234 | 51 | 0.392 | 0.116 |
| 0.15 | model | mid_vol | 612 | 175 | 0.286 | 145 | 0.379 | 0.314 |
| 0.15 | model | downtrend | 620 | 272 | 0.439 | 356 | 0.494 | 0.647 |
| 0.15 | model | uptrend | 1382 | 363 | 0.263 | 182 | 0.495 | 0.248 |
| 0.15 | volrank | high_vol | 654 | 288 | 0.440 | 305 | 0.475 | 0.503 |
| 0.15 | volrank | low_vol | 736 | 172 | 0.234 | 0 | n/a | 0.000 |
| 0.15 | volrank | mid_vol | 612 | 175 | 0.286 | 0 | n/a | 0.000 |
| 0.15 | volrank | downtrend | 620 | 272 | 0.439 | 213 | 0.498 | 0.390 |
| 0.15 | volrank | uptrend | 1382 | 363 | 0.263 | 92 | 0.424 | 0.107 |

### Episode-level (descriptive, no intervals; not mixed with day-level)

| rate | score | episodes | mean / max length | precision (dedup) | precision incl. duplicates | duplicate episodes | clusters | cluster recall | clusters hit repeatedly |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| 0.05 | model | 63 | 3.54 / 27 | 0.619 | 0.683 | 4 | 383 | 0.159 | 3 |
| 0.05 | volrank | 13 | 9.46 / 31 | 0.538 | 0.538 | 0 | 383 | 0.068 | 0 |
| 0.1 | model | 85 | 4.47 / 30 | 0.659 | 0.718 | 5 | 383 | 0.261 | 7 |
| 0.1 | volrank | 21 | 10.76 / 37 | 0.619 | 0.714 | 2 | 383 | 0.131 | 1 |
| 0.15 | model | 104 | 5.17 / 40 | 0.644 | 0.663 | 2 | 383 | 0.379 | 4 |
| 0.15 | volrank | 28 | 10.89 / 49 | 0.571 | 0.571 | 0 | 383 | 0.170 | 0 |

## Rate selection (rule fixed in config `phase6.rate_rule`, T7, day-level)

| rate | precision / base | lift ≥ 2 | CI lo > base | years above base | ≥ 6 years | regimes ok | pass | pass with Bonferroni lower bound |
|---|---:|---|---|---:|---|---|---|---|
| 0.05 | 2.70 | True | True | 5/8 | False | False | **False** | False |
| 0.1 | 2.44 | True | True | 7/8 | True | False | **False** | False |
| 0.15 | 2.34 | True | True | 7/8 | True | True | **True** | True |

Rule result r* = **0.15** (with Bonferroni lower bounds: 0.15).

## T8 gate at r*

- primary: Phase 5 grade ok True, precision/base 1.56 (≥1.5: True), CI lo > base True, years above base 8/8 (True), beats vol-rank (paired) False → include **False**
- bonferroni: Phase 5 grade ok True, precision/base 1.56 (≥1.5: True), CI lo > base True, years above base 8/8 (True), beats vol-rank (paired) False → include **False**

## T7 recent years (descriptive; no model change)

| year | days | events | base | lift T7 | lift rule_vol | lift logreg_all | ECE T7 | calib. slope | high-vol share | downtrend share |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | 252 | 29 | 0.115 | 2.24 | 1.48 | 2.95 | 0.062 | 1.44 | 0.31 | 0.27 |
| 2017 | 251 | 32 | 0.127 | 3.29 | 1.39 | 2.02 | 0.069 | 0.97 | 0.27 | 0.00 |
| 2018 | 251 | 37 | 0.147 | 2.14 | 1.91 | 2.14 | 0.068 | 0.83 | 0.53 | 0.45 |
| 2019 | 252 | 37 | 0.147 | 2.01 | 1.83 | 2.38 | 0.076 | 0.60 | 0.23 | 0.25 |
| 2020 | 253 | 26 | 0.103 | 3.09 | 1.49 | 1.33 | 0.044 | 2.63 | 0.44 | 0.32 |
| 2021 | 252 | 36 | 0.143 | 3.11 | 2.38 | 2.04 | 0.082 | 1.27 | 0.21 | 0.03 |
| 2022 | 251 | 19 | 0.076 | 1.05 | 1.00 | 2.45 | 0.089 | -0.08 | 0.60 | 0.94 |
| 2023 | 240 | 23 | 0.096 | 1.29 | 1.43 | 2.11 | 0.075 | 0.11 | 0.00 | 0.21 |

Feature drift (mean |median training percentile − 0.5| of the outer year's rows):

- 2016: 0.067; largest: qqq_vs_ma200 0.292, rv_60 0.163, soxx_rel_qqq_20 0.226, soxx_vs_ma50 0.191, vix 0.181
- 2017: 0.097; largest: close_vs_ma200 0.384, rise_252 0.486, soxx_vs_ma200 0.391, vix 0.497, vix_rank_252 0.302
- 2018: 0.091; largest: e_center_slope_5 0.228, rv_20 0.219, rv_60 0.329, soxx_vs_ma50 0.22, vix_rank_252 0.336
- 2019: 0.095; largest: ma5_vs_ma20 0.257, rv_20 0.284, rv_60 0.335, soxx_ret_20 0.227, soxx_rv_20 0.282
- 2020: 0.133; largest: qqq_vs_ma200 0.494, qqq_vs_ma50 0.423, rise_252 0.404, soxx_vs_ma200 0.399, vix 0.452
- 2021: 0.070; largest: qqq_vs_ma200 0.32, rise_252 0.372, soxx_vs_ma200 0.278, spy_vs_ma200 0.455, vix_rank_252 0.27
- 2022: 0.217; largest: atr14_pct 0.467, close_vs_ma200 0.483, drawdown_252 0.497, qqq_vs_ma200 0.493, rv_60 0.474
- 2023: 0.061; largest: atr14_pct 0.221, qqq_vs_ma50 0.214, rv_20_rank_252 0.342, rv_60 0.206, vix_rank_252 0.348

Rolling 252-session PR-AUC lift (every 21 sessions; end date: T7 / rule_vol):

2016-12-30: 2.24/1.48, 2017-02-01: 2.92/1.59, 2017-03-03: 2.73/1.54, 2017-04-03: 2.75/1.67, 2017-05-03: 2.75/1.63, 2017-06-02: 2.61/1.63, 2017-07-03: 2.10/1.58, 2017-08-02: 2.11/1.54, 2017-08-31: 2.54/1.64, 2017-10-02: 2.22/1.42, 2017-10-31: 3.49/1.57, 2017-11-30: 3.41/1.40, 2018-01-02: 3.31/1.40, 2018-02-01: 2.67/1.35, 2018-03-05: 2.39/1.44, 2018-04-04: 2.29/1.64, 2018-05-03: 2.49/1.93, 2018-06-04: 2.60/2.00, 2018-07-03: 2.60/1.90, 2018-08-02: 2.60/1.97, 2018-08-31: 2.38/1.71, 2018-10-02: 2.37/1.81, 2018-10-31: 1.92/1.92, 2018-11-30: 2.17/2.08, 2019-01-03: 2.15/1.92, 2019-02-04: 2.71/2.18, 2019-03-06: 2.94/2.45, 2019-04-04: 3.09/2.23, 2019-05-06: 2.66/2.05, 2019-06-05: 1.97/1.92, 2019-07-05: 2.09/2.09, 2019-08-05: 1.84/1.93, 2019-09-04: 1.96/2.22, 2019-10-03: 2.10/2.39, 2019-11-01: 2.25/2.22, 2019-12-03: 2.09/2.02, 2020-01-03: 2.01/1.86, 2020-02-04: 1.80/1.52, 2020-03-05: 1.65/1.41, 2020-04-03: 1.62/1.38, 2020-05-05: 1.66/1.41, 2020-06-04: 1.93/1.44, 2020-07-06: 1.95/1.47, 2020-08-04: 2.37/1.59, 2020-09-02: 2.34/1.62, 2020-10-02: 2.64/1.60, 2020-11-02: 2.67/1.72, 2020-12-02: 2.75/1.58, 2021-01-04: 3.11/1.47, 2021-02-03: 2.82/2.33, 2021-03-05: 2.86/2.73, 2021-04-06: 3.29/3.24, 2021-05-05: 2.85/3.02, 2021-06-04: 2.65/2.86, 2021-07-06: 2.53/2.57, 2021-08-04: 2.44/2.17, 2021-09-02: 2.84/2.08, 2021-10-04: 2.98/2.09, 2021-11-02: 3.03/2.25, 2021-12-02: 2.99/2.30, 2022-01-03: 3.14/2.46, 2022-02-02: 3.24/2.34, 2022-03-04: 3.75/2.71, 2022-04-04: 3.57/2.58, 2022-05-04: 2.87/2.59, 2022-06-03: 3.16/2.85, 2022-07-06: 3.31/2.83, 2022-08-04: 3.37/2.91, 2022-09-02: 3.08/3.12, 2022-10-04: 1.42/2.45, 2022-11-02: 1.20/1.27, 2022-12-02: 1.13/1.00, 2023-01-04: 1.03/1.01, 2023-02-03: 0.89/0.89, 2023-03-07: 0.89/0.96, 2023-04-05: 0.95/0.97, 2023-05-05: 1.11/0.98, 2023-06-06: 0.97/1.29, 2023-07-07: 1.02/1.25, 2023-08-07: 1.01/1.19, 2023-09-06: 1.09/1.29, 2023-10-05: 1.16/1.23, 2023-11-03: 1.30/1.35, 2023-12-05: 1.54/1.37

2022-2023 by regime at r* (days, events, alert days, precision):

- model_2022: downtrend 237/16/22/0.05; high_vol 151/7/11/0.09; low_vol 21/1/6/0.00; mid_vol 79/11/5/0.00; uptrend 14/3/0/n/a
- model_2023: downtrend 51/11/19/0.26; low_vol 197/22/50/0.14; mid_vol 43/1/2/0.00; uptrend 189/12/33/0.06
- volrank_2022: downtrend 237/16/91/0.03; high_vol 151/7/93/0.03; low_vol 21/1/0/n/a; mid_vol 79/11/0/n/a; uptrend 14/3/2/0.00
- volrank_2023: downtrend 51/11/0/n/a; low_vol 197/22/0/n/a; mid_vol 43/1/0/n/a; uptrend 189/12/0/n/a
