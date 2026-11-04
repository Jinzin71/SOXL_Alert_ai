# Phase 5 report: nested optimization and robust validation

Run `P5-20261104T124536Z-07ec318b` (commit `ce7447090c975110bced8df90da50d0d2a7dd00a`, config sha256 `07ec318b67838cdd…`, Optuna 5.0.0). Generated from `experiments/phase5/P5-20261104T124536Z-07ec318b/`; do not edit by hand. Plan: `docs/phase5_plan.md`.

**Development period only.** The final OOS period (from 2024-01-02) was not read. Outer years 2016-2023 were already seen by the Phase 4 agents (Phase 3 pooled 2014-2023 results), so these figures test robustness inside the development period; they are not independent evidence. Agent proposals are treated as pre-registered hypotheses, not discoveries.

## Search budget

64 studies, 2560 trials (2539 complete, 21 failed and kept in the logs). Budget per study: 40 trials, timeout 900 s.

| target | trials | complete | failed | logreg | RF | LightGBM | XGBoost | Pareto points (objective vs ECE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 | 320 | 320 | 0 | 71 | 81 | 63 | 105 | 52 |
| T2 | 320 | 317 | 3 | 131 | 95 | 44 | 47 | 49 |
| T3 | 320 | 320 | 0 | 145 | 74 | 58 | 43 | 48 |
| T4 | 320 | 318 | 2 | 123 | 101 | 41 | 53 | 36 |
| T5 | 320 | 315 | 5 | 146 | 61 | 52 | 56 | 48 |
| T6 | 320 | 311 | 9 | 70 | 129 | 66 | 46 | 47 |
| T7 | 320 | 319 | 1 | 86 | 67 | 100 | 66 | 31 |
| T8 | 320 | 319 | 1 | 102 | 74 | 78 | 65 | 45 |

## Verdicts

Grades follow `docs/phase5_plan.md` section 10. Core = test vs reference survives Holm, PR-AUC above naive (CI), ECE, Brier skill (CI), label permutation.

| result | target | grade | core checks | years > naive | regimes ok | events ok | VIX dependent | direction | feature-selection claim | beats Phase 3 best (CI) |
|---|---|---|---|---:|---|---|---|---|---|---|
| `proc_T1` | close_fixed__h1__up | **기각** | holm_vs_naive=ok, beats_naive_ci=ok, ece=fail, brier_skill_ci=fail, permutation=ok | 8/8 | True | True | False | False | False | False |
| `proc_T2` | barrier_fixed__h3__up | **기각** | holm_vs_naive=ok, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | False | False | False |
| `proc_T3` | barrier_fixed__h3__down | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=ok | 7/8 | True | True | False | False | False | False |
| `proc_T4` | barrier_fixed__h3__any | **기각** | holm_vs_naive=ok, beats_naive_ci=ok, ece=fail, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | None | False | False |
| `proc_T5` | barrier_vol__h3__up | **기각** | holm_vs_naive=ok, beats_naive_ci=ok, ece=ok, brier_skill_ci=fail, permutation=ok | 8/8 | True | False | False | False | False | False |
| `proc_T6` | barrier_vol__h3__down | **기각** | holm_vs_naive=fail, beats_naive_ci=ok, ece=ok, brier_skill_ci=fail, permutation=ok | 7/8 | True | False | False | False | True | False |
| `proc_T7` | barrier_vol__h3__any | **OOS 평가 후보** | holm_vs_naive=ok, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | None | False | False |
| `proc_T8` | close_fixed__h1__any | **OOS 평가 후보** | holm_vs_naive=ok, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | None | False | False |
| `agent_critic-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | False | True | False | True | False |
| `agent_critic-2` | close_fixed__h1__up | **기각** | holm_vs_rule_vol=ok, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | False | False | False |
| `agent_quant-1` | barrier_fixed__h3__up | **기각** | holm_vs_logreg_all=fail, beats_naive_ci=ok, ece=fail, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | False | None | False |
| `agent_quant-2` | close_fixed__h1__up | **기각** | holm_vs_logreg_all=fail, beats_naive_ci=ok, ece=ok, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | False | False | False |
| `agent_regime-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=ok, ece=ok, brier_skill_ci=fail, permutation=ok | 8/8 | True | False | False | False | True | False |
| `agent_regime-2` | barrier_fixed__h3__down | **기각** | holm_vs_rule_vol=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=ok | 5/8 | True | True | False | False | False | False |
| `agent_technical-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=ok, ece=ok, brier_skill_ci=fail, permutation=ok | 8/8 | True | False | False | False | False | False |
| `agent_technical-3` | barrier_fixed__h3__up | **기각** | holm_vs_logreg_all=fail, beats_naive_ci=ok, ece=fail, brier_skill_ci=ok, permutation=ok | 8/8 | True | True | False | False | False | False |

## Multiple comparisons (Holm family fixed before the run)

29 tests; one-sided block-bootstrap P(Δ PR-AUC ≤ 0), 2000 replicates (block 20), so the smallest reportable p is 0.0005. α = 0.05.

| test | p | Holm | BH | pass |
|---|---:|---:|---:|---|
| proc_T1 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T1 vs logreg_all | 0.9940 | 1.0000 | 0.9940 | no |
| proc_T2 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T2 vs logreg_all | 0.9080 | 1.0000 | 0.9940 | no |
| proc_T3 vs naive | 0.1600 | 1.0000 | 0.4218 | no |
| proc_T3 vs random_forest | 0.6645 | 1.0000 | 0.9940 | no |
| proc_T4 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T4 vs logreg_all | 0.9735 | 1.0000 | 0.9940 | no |
| proc_T5 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T5 vs lightgbm | 0.6865 | 1.0000 | 0.9940 | no |
| proc_T6 vs naive | 0.0300 | 0.6600 | 0.1087 | no |
| proc_T6 vs random_forest | 0.7775 | 1.0000 | 0.9940 | no |
| proc_T7 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T7 vs logreg_all | 0.1810 | 1.0000 | 0.4374 | no |
| proc_T8 vs naive | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T8 vs logreg_all | 0.9390 | 1.0000 | 0.9940 | no |
| agent_critic-1 vs lightgbm | 0.0760 | 1.0000 | 0.2449 | no |
| agent_critic-2 vs rule_vol | 0.0000 | 0.0000 | 0.0000 | **yes** |
| agent_quant-1 vs logreg_all | 0.9895 | 1.0000 | 0.9940 | no |
| agent_quant-2 vs logreg_all | 0.9170 | 1.0000 | 0.9940 | no |
| agent_regime-1 vs lightgbm | 0.2680 | 1.0000 | 0.5978 | no |
| agent_regime-2 vs rule_vol | 0.1160 | 1.0000 | 0.3364 | no |
| agent_technical-1 vs lightgbm | 0.8965 | 1.0000 | 0.9940 | no |
| agent_technical-3 vs logreg_all | 0.7640 | 1.0000 | 0.9940 | no |
| D1_T1 directional vs any | 0.8485 | 1.0000 | 0.9940 | no |
| D1_T2 directional vs any | 0.4035 | 1.0000 | 0.7878 | no |
| D1_T3 directional vs any | 0.5790 | 1.0000 | 0.9940 | no |
| D1_T5 directional vs any | 0.7585 | 1.0000 | 0.9940 | no |
| D1_T6 directional vs any | 0.4075 | 1.0000 | 0.7878 | no |

## Direction tests

D1: PR-AUC on the directional label of the directional score minus the non-directional (any) score. D2: AUC of the directional score for 'this side' among rows where exactly one side was touched (0.5 = no direction information).

| test | rows | PR-AUC directional | PR-AUC any-score | Δ 90% CI | p | one-sided events | share this side | D2 AUC | D2 90% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| D1_T1 | 2002 | 0.268 | 0.289 | -0.044 .. +0.011 | 0.8485 | 635 | 0.556 | 0.505 | 0.478 .. 0.545 |
| D1_T2 | 2002 | 0.502 | 0.507 | -0.023 .. +0.033 | 0.4035 | 1203 | 0.538 | 0.524 | 0.493 .. 0.562 |
| D1_T3 | 2002 | 0.405 | 0.407 | -0.036 .. +0.029 | 0.5790 | 1203 | 0.462 | 0.482 | 0.447 .. 0.512 |
| D1_T5 | 2002 | 0.108 | 0.129 | -0.080 .. +0.034 | 0.7585 | 239 | 0.452 | 0.539 | 0.498 .. 0.662 |
| D1_T6 | 2002 | 0.111 | 0.109 | -0.025 .. +0.053 | 0.4075 | 239 | 0.548 | 0.453 | 0.369 .. 0.527 |
| agent_critic-1 (agent) | 2002 | 0.166 | 0.129 | -0.026 .. +0.113 | 0.1630 | 239 | 0.452 | 0.555 | 0.488 .. 0.686 |
| agent_critic-2 (agent) | 2002 | 0.306 | 0.289 | -0.011 .. +0.042 | 0.1480 | 635 | 0.556 | 0.513 | 0.484 .. 0.546 |
| agent_quant-1 (agent) | 2002 | 0.488 | 0.507 | -0.048 .. +0.012 | 0.8485 | 1203 | 0.538 | 0.505 | 0.475 .. 0.541 |
| agent_quant-2 (agent) | 2002 | 0.302 | 0.289 | -0.004 .. +0.031 | 0.1025 | 635 | 0.556 | 0.527 | 0.501 .. 0.560 |
| agent_regime-1 (agent) | 2002 | 0.135 | 0.129 | -0.058 .. +0.059 | 0.4415 | 239 | 0.452 | 0.576 | 0.532 .. 0.666 |
| agent_regime-2 (agent) | 2002 | 0.420 | 0.407 | -0.014 .. +0.034 | 0.2450 | 1203 | 0.462 | 0.481 | 0.444 .. 0.512 |
| agent_technical-1 (agent) | 2002 | 0.100 | 0.129 | -0.093 .. +0.012 | 0.8785 | 239 | 0.452 | 0.601 | 0.538 .. 0.681 |
| agent_technical-3 (agent) | 2002 | 0.519 | 0.507 | -0.018 .. +0.043 | 0.2400 | 1203 | 0.538 | 0.505 | 0.475 .. 0.538 |

## Sample size

Rule: at least 150 outer events in total and 10 in every outer year; otherwise conclusions are limited whatever the performance.

| result | events | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `proc_T1` | 353 | 26 | 17 | 34 | 48 | 66 | 50 | 66 | 46 |
| `proc_T2` | 682 | 53 | 43 | 71 | 91 | 112 | 99 | 116 | 97 |
| `proc_T3` | 601 | 41 | 32 | 82 | 59 | 84 | 84 | 148 | 71 |
| `proc_T4` | 1214 | 94 | 73 | 146 | 150 | 180 | 175 | 235 | 161 |
| `proc_T5` | 108 | 11 | 14 | 9 | 19 | 9 | 16 | 9 | 21 |
| `proc_T6` | 132 | 19 | 18 | 28 | 18 | 17 | 20 | 10 | 2 |
| `proc_T7` | 239 | 29 | 32 | 37 | 37 | 26 | 36 | 19 | 23 |
| `proc_T8` | 635 | 46 | 30 | 68 | 75 | 111 | 85 | 140 | 80 |
| `agent_critic-1` | 108 | 11 | 14 | 9 | 19 | 9 | 16 | 9 | 21 |
| `agent_critic-2` | 353 | 26 | 17 | 34 | 48 | 66 | 50 | 66 | 46 |
| `agent_quant-1` | 682 | 53 | 43 | 71 | 91 | 112 | 99 | 116 | 97 |
| `agent_quant-2` | 353 | 26 | 17 | 34 | 48 | 66 | 50 | 66 | 46 |
| `agent_regime-1` | 108 | 11 | 14 | 9 | 19 | 9 | 16 | 9 | 21 |
| `agent_regime-2` | 601 | 41 | 32 | 82 | 59 | 84 | 84 | 148 | 71 |
| `agent_technical-1` | 108 | 11 | 14 | 9 | 19 | 9 | 16 | 9 | 21 |
| `agent_technical-3` | 682 | 53 | 43 | 71 | 91 | 112 | 99 | 116 | 97 |

## Results in detail

### `proc_T1` — close_fixed__h1__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 353, prevalence 0.176.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.268 | 0.241 .. 0.312 | 0.670 | -0.006 | 0.052 | 0.22 | -1.14 |
| model_raw | 0.282 | 0.254 .. 0.323 | 0.679 | +0.062 | 0.031 | 0.89 | 0.06 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.231 | 0.211 .. 0.253 | 0.630 | +0.041 | 0.030 | 0.95 | 0.14 |
| logreg_all | 0.322 | 0.284 .. 0.366 | 0.676 | -0.001 | 0.079 | 0.38 | -0.82 |

Differences (model = calibrated output): model-logreg_all: -0.085 .. -0.014 (p 0.9940); model-naive: 0.042 .. 0.099 (p 0.0000); model-rule_vol: 0.018 .. 0.072 (p 0.0010). Brier skill 90% CI -0.065 .. 0.052.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.062 | 0.031 | 0.89 |
| platt | +0.044 | 0.040 | 0.59 |
| isotonic | -0.190 | 0.095 | 0.08 |

Alerts: 750 (0.375 of rows), precision 0.277, recall 0.589, F1 0.377, TP 208 / FP 542 / FN 145 / TN 1107, mean lead 1.00 sessions, median max up / down after an alert 0.040 / -0.033.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.182 | 1.77 | 0.148 | 0.190 | xgboost (39 f.) | isotonic | 0.75 |
| 2017 | 251 | 17 | 0.068 | 0.123 | 1.82 | 0.079 | 0.145 | random_forest (31 f.) | none | 1.0 |
| 2018 | 251 | 34 | 0.135 | 0.296 | 2.18 | 0.202 | 0.255 | logreg (22 f.) | platt | 1.0 |
| 2019 | 252 | 48 | 0.190 | 0.309 | 1.62 | 0.217 | 0.313 | random_forest (27 f.) | none | 1.5 |
| 2020 | 253 | 66 | 0.261 | 0.428 | 1.64 | 0.278 | 0.458 | random_forest (44 f.) | none | 1.0 |
| 2021 | 252 | 50 | 0.198 | 0.285 | 1.44 | 0.236 | 0.390 | xgboost (29 f.) | isotonic | 0.5 |
| 2022 | 251 | 66 | 0.263 | 0.311 | 1.18 | 0.263 | 0.347 | lightgbm (34 f.) | platt | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.265 | 1.38 | 0.192 | 0.286 | xgboost (29 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.321 | 1.40 |
| low_vol | 736 | 101 | 0.137 | 0.247 | 1.80 |
| mid_vol | 612 | 102 | 0.167 | 0.233 | 1.40 |
| downtrend | 620 | 150 | 0.242 | 0.276 | 1.14 |
| uptrend | 1382 | 203 | 0.147 | 0.258 | 1.76 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.282, permuted mean 0.161, 95th pct 0.200, p = 0.0196.
- Random feature subsets of the same size (20): real 0.282, random 90th pct 0.288, share at or above real 0.45.
- VIX: PR-AUC as is 0.282, lagged one session 0.280 (Δ CI -0.007 .. 0.006), removed 0.268 (Δ CI -0.031 .. -0.001); share of lift above 1 lost without VIX 0.13.

### `proc_T2` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.502 | 0.472 .. 0.557 | 0.684 | +0.112 | 0.042 | 0.69 | -0.09 |
| model_raw | 0.504 | 0.470 .. 0.544 | 0.675 | +0.089 | 0.077 | 0.66 | -0.03 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.434 | 0.403 .. 0.469 | 0.642 | +0.078 | 0.050 | 0.85 | 0.12 |
| logreg_all | 0.528 | 0.487 .. 0.575 | 0.669 | +0.037 | 0.129 | 0.37 | -0.23 |

Differences (model = calibrated output): model-logreg_all: -0.040 .. 0.005 (p 0.9080); model-naive: 0.077 .. 0.146 (p 0.0000); model-rule_vol: 0.049 .. 0.109 (p 0.0000). Brier skill 90% CI 0.080 .. 0.150.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.089 | 0.077 | 0.66 |
| platt | +0.112 | 0.046 | 0.69 |
| isotonic | +0.078 | 0.073 | 0.17 |

Alerts: 1104 (0.551 of rows), precision 0.456, recall 0.738, F1 0.563, TP 503 / FP 601 / FN 179 / TN 719, mean lead 1.77 sessions, median max up / down after an alert 0.072 / -0.060.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.401 | 1.91 | 0.337 | 0.347 | logreg (48 f.) | platt | 1.5 |
| 2017 | 251 | 43 | 0.171 | 0.234 | 1.37 | 0.172 | 0.237 | random_forest (62 f.) | none | 1.0 |
| 2018 | 251 | 71 | 0.283 | 0.564 | 1.99 | 0.402 | 0.525 | logreg (39 f.) | none | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.561 | 1.55 | 0.415 | 0.523 | random_forest (52 f.) | platt | 1.5 |
| 2020 | 253 | 112 | 0.443 | 0.580 | 1.31 | 0.477 | 0.659 | random_forest (22 f.) | platt | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.563 | 1.43 | 0.416 | 0.566 | logreg (52 f.) | platt | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.592 | 1.28 | 0.462 | 0.605 | logreg (62 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.482 | 1.19 | 0.428 | 0.506 | logreg (43 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.573 | 1.34 |
| low_vol | 736 | 192 | 0.261 | 0.432 | 1.66 |
| mid_vol | 612 | 211 | 0.345 | 0.447 | 1.30 |
| downtrend | 620 | 296 | 0.477 | 0.570 | 1.19 |
| uptrend | 1382 | 386 | 0.279 | 0.420 | 1.50 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.504, permuted mean 0.314, 95th pct 0.385, p = 0.0196.
- Random feature subsets of the same size (20): real 0.504, random 90th pct 0.512, share at or above real 0.65.
- VIX: PR-AUC as is 0.504, lagged one session 0.503 (Δ CI -0.004 .. 0.001), removed 0.499 (Δ CI -0.012 .. 0.002); share of lift above 1 lost without VIX 0.03.

### `proc_T3` — barrier_fixed__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 601, prevalence 0.300.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.405 | 0.352 .. 0.463 | 0.631 | +0.045 | 0.072 | 0.60 | -0.21 |
| model_raw | 0.409 | 0.354 .. 0.468 | 0.626 | +0.033 | 0.081 | 0.53 | -0.23 |
| naive | 0.368 | 0.327 .. 0.420 | 0.596 | +0.000 | 0.113 | 2.06 | 1.76 |
| rule_vol | 0.384 | 0.333 .. 0.434 | 0.604 | +0.035 | 0.077 | 0.92 | 0.17 |
| logreg_all | 0.382 | 0.333 .. 0.438 | 0.588 | +0.002 | 0.088 | 0.36 | -0.44 |
| random_forest | 0.413 | 0.367 .. 0.465 | 0.651 | +0.071 | 0.034 | 1.00 | 0.18 |

Differences (model = calibrated output): model-naive: -0.019 .. 0.085 (p 0.1600); model-random_forest: -0.053 .. 0.034 (p 0.6645); model-rule_vol: -0.030 .. 0.072 (p 0.2640). Brier skill 90% CI 0.010 .. 0.082.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.033 | 0.081 | 0.53 |
| platt | +0.053 | 0.063 | 0.68 |
| isotonic | +0.023 | 0.088 | 0.20 |

Alerts: 889 (0.444 of rows), precision 0.384, recall 0.567, F1 0.458, TP 341 / FP 548 / FN 260 / TN 853, mean lead 1.74 sessions, median max up / down after an alert 0.073 / -0.057.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 41 | 0.163 | 0.240 | 1.47 | 0.174 | 0.263 | lightgbm (49 f.) | platt | 1.5 |
| 2017 | 251 | 32 | 0.127 | 0.119 | 0.93 | 0.131 | 0.138 | random_forest (57 f.) | none | 1.5 |
| 2018 | 251 | 82 | 0.327 | 0.415 | 1.27 | 0.364 | 0.434 | random_forest (50 f.) | none | 1.0 |
| 2019 | 252 | 59 | 0.234 | 0.276 | 1.18 | 0.211 | 0.241 | logreg (53 f.) | none | 1.5 |
| 2020 | 253 | 84 | 0.332 | 0.514 | 1.55 | 0.352 | 0.392 | logreg (48 f.) | none | 1.5 |
| 2021 | 252 | 84 | 0.333 | 0.379 | 1.14 | 0.358 | 0.403 | random_forest (12 f.) | platt | 1.5 |
| 2022 | 251 | 148 | 0.590 | 0.643 | 1.09 | 0.590 | 0.618 | logreg (43 f.) | platt | 1.5 |
| 2023 | 240 | 71 | 0.296 | 0.306 | 1.03 | 0.291 | 0.306 | logreg (44 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 260 | 0.398 | 0.489 | 1.23 |
| low_vol | 736 | 179 | 0.243 | 0.287 | 1.18 |
| mid_vol | 612 | 162 | 0.265 | 0.380 | 1.44 |
| downtrend | 620 | 251 | 0.405 | 0.488 | 1.21 |
| uptrend | 1382 | 350 | 0.253 | 0.337 | 1.33 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.409, permuted mean 0.281, 95th pct 0.359, p = 0.0196.
- Random feature subsets of the same size (20): real 0.409, random 90th pct 0.416, share at or above real 0.25.
- VIX: PR-AUC as is 0.409, lagged one session 0.412 (Δ CI -0.001 .. 0.008), removed 0.409 (Δ CI -0.009 .. 0.012); share of lift above 1 lost without VIX 0.00.

### `proc_T4` — barrier_fixed__h3__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 1214, prevalence 0.606.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.818 | 0.780 .. 0.856 | 0.770 | +0.249 | 0.064 | 0.82 | 0.33 |
| model_raw | 0.844 | 0.810 .. 0.876 | 0.775 | +0.237 | 0.097 | 1.13 | 0.51 |
| naive | 0.712 | 0.669 .. 0.761 | 0.648 | +0.000 | 0.206 | 3.31 | 1.22 |
| rule_vol | 0.756 | 0.712 .. 0.799 | 0.704 | +0.148 | 0.100 | 1.00 | 0.39 |
| logreg_all | 0.837 | 0.798 .. 0.872 | 0.766 | +0.203 | 0.112 | 0.67 | 0.46 |

Differences (model = calibrated output): model-logreg_all: -0.035 .. -0.002 (p 0.9735); model-naive: 0.076 .. 0.136 (p 0.0000); model-rule_vol: 0.042 .. 0.084 (p 0.0000). Brier skill 90% CI 0.192 .. 0.314.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.237 | 0.097 | 1.13 |
| platt | +0.250 | 0.065 | 0.82 |
| isotonic | +0.246 | 0.080 | 0.35 |

Alerts: 1463 (0.731 of rows), precision 0.716, recall 0.862, F1 0.782, TP 1047 / FP 416 / FN 167 / TN 372, mean lead 1.76 sessions, median max up / down after an alert 0.064 / -0.055.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 94 | 0.373 | 0.625 | 1.68 | 0.482 | 0.614 | logreg (52 f.) | none | 1.5 |
| 2017 | 251 | 73 | 0.291 | 0.397 | 1.37 | 0.305 | 0.279 | logreg (48 f.) | platt | 1.5 |
| 2018 | 251 | 146 | 0.582 | 0.845 | 1.45 | 0.710 | 0.845 | logreg (50 f.) | none | 1.5 |
| 2019 | 252 | 150 | 0.595 | 0.748 | 1.26 | 0.612 | 0.769 | random_forest (55 f.) | none | 1.5 |
| 2020 | 253 | 180 | 0.711 | 0.874 | 1.23 | 0.755 | 0.877 | random_forest (33 f.) | platt | 1.5 |
| 2021 | 252 | 175 | 0.694 | 0.861 | 1.24 | 0.720 | 0.853 | logreg (53 f.) | platt | 1.5 |
| 2022 | 251 | 235 | 0.936 | 0.959 | 1.02 | 0.936 | 0.957 | random_forest (33 f.) | platt | 1.5 |
| 2023 | 240 | 161 | 0.671 | 0.726 | 1.08 | 0.683 | 0.720 | random_forest (54 f.) | isotonic | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 494 | 0.755 | 0.931 | 1.23 |
| low_vol | 736 | 362 | 0.492 | 0.698 | 1.42 |
| mid_vol | 612 | 358 | 0.585 | 0.764 | 1.31 |
| downtrend | 620 | 500 | 0.806 | 0.905 | 1.12 |
| uptrend | 1382 | 714 | 0.517 | 0.715 | 1.38 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.844, permuted mean 0.578, 95th pct 0.707, p = 0.0196.
- Random feature subsets of the same size (20): real 0.844, random 90th pct 0.844, share at or above real 0.15.
- VIX: PR-AUC as is 0.844, lagged one session 0.842 (Δ CI -0.004 .. 0.002), removed 0.834 (Δ CI -0.018 .. -0.003); share of lift above 1 lost without VIX 0.04.

### `proc_T5` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.108 | 0.078 .. 0.179 | 0.668 | -0.020 | 0.026 | 0.30 | -1.61 |
| model_raw | 0.123 | 0.084 .. 0.204 | 0.687 | -0.012 | 0.028 | 0.33 | -1.48 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.080 | 0.058 .. 0.103 | 0.606 | +0.011 | 0.019 | 0.74 | -0.51 |
| logreg_all | 0.109 | 0.081 .. 0.164 | 0.705 | -0.163 | 0.051 | 0.30 | -1.59 |
| lightgbm | 0.121 | 0.091 .. 0.178 | 0.669 | -0.014 | 0.036 | 0.35 | -1.27 |

Differences (model = calibrated output): model-lightgbm: -0.053 .. 0.035 (p 0.6865); model-naive: 0.037 .. 0.126 (p 0.0000); model-rule_vol: 0.004 .. 0.094 (p 0.0315). Brier skill 90% CI -0.070 .. 0.033.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.012 | 0.028 | 0.33 |
| platt | +0.002 | 0.021 | 0.53 |
| isotonic | -0.044 | 0.030 | 0.11 |

Alerts: 89 (0.044 of rows), precision 0.112, recall 0.093, F1 0.102, TP 10 / FP 79 / FN 98 / TN 1815, mean lead 2.30 sessions, median max up / down after an alert 0.076 / -0.049.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.077 | 1.75 | 0.056 | 0.181 | logreg (15 f.) | none | 1.5 |
| 2017 | 251 | 14 | 0.056 | 0.297 | 5.33 | 0.087 | 0.355 | random_forest (47 f.) | platt | 0.75 |
| 2018 | 251 | 9 | 0.036 | 0.109 | 3.05 | 0.074 | 0.173 | logreg (22 f.) | none | 0.75 |
| 2019 | 252 | 19 | 0.075 | 0.168 | 2.23 | 0.114 | 0.144 | lightgbm (51 f.) | none | 0.5 |
| 2020 | 253 | 9 | 0.036 | 0.199 | 5.59 | 0.029 | 0.181 | logreg (32 f.) | none | 1.0 |
| 2021 | 252 | 16 | 0.063 | 0.245 | 3.85 | 0.251 | 0.211 | logreg (57 f.) | platt | 1.5 |
| 2022 | 251 | 9 | 0.036 | 0.117 | 3.26 | 0.036 | 0.089 | logreg (29 f.) | none | 1.0 |
| 2023 | 240 | 21 | 0.087 | 0.210 | 2.40 | 0.120 | 0.112 | logreg (51 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.034 | 2.45 |
| low_vol | 736 | 69 | 0.094 | 0.164 | 1.75 |
| mid_vol | 612 | 30 | 0.049 | 0.085 | 1.74 |
| downtrend | 620 | 31 | 0.050 | 0.087 | 1.73 |
| uptrend | 1382 | 77 | 0.056 | 0.141 | 2.53 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.123, permuted mean 0.058, 95th pct 0.077, p = 0.0196.
- Random feature subsets of the same size (20): real 0.123, random 90th pct 0.133, share at or above real 0.15.
- VIX: PR-AUC as is 0.123, lagged one session 0.120 (Δ CI -0.016 .. 0.004), removed 0.108 (Δ CI -0.058 .. 0.004); share of lift above 1 lost without VIX 0.22.

### `proc_T6` — barrier_vol__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 132, prevalence 0.066.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.111 | 0.079 .. 0.179 | 0.601 | -0.006 | 0.034 | 0.17 | -2.15 |
| model_raw | 0.132 | 0.093 .. 0.208 | 0.614 | +0.009 | 0.026 | 0.54 | -1.12 |
| naive | 0.065 | 0.049 .. 0.092 | 0.475 | +0.000 | 0.021 | -2.59 | -9.26 |
| rule_vol | 0.129 | 0.101 .. 0.172 | 0.682 | +0.031 | 0.016 | 1.20 | 0.68 |
| logreg_all | 0.095 | 0.073 .. 0.127 | 0.630 | -0.087 | 0.047 | 0.25 | -1.77 |
| random_forest | 0.142 | 0.097 .. 0.205 | 0.647 | +0.018 | 0.017 | 0.87 | -0.45 |

Differences (model = calibrated output): model-naive: 0.007 .. 0.114 (p 0.0300); model-random_forest: -0.083 .. 0.034 (p 0.7775); model-rule_vol: -0.051 .. 0.031 (p 0.7260). Brier skill 90% CI -0.044 .. 0.030.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.009 | 0.026 | 0.54 |
| platt | -0.013 | 0.036 | 0.42 |
| isotonic | -0.140 | 0.056 | 0.10 |

Alerts: 230 (0.115 of rows), precision 0.161, recall 0.280, F1 0.204, TP 37 / FP 193 / FN 95 / TN 1677, mean lead 2.14 sessions, median max up / down after an alert 0.038 / -0.040.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 19 | 0.075 | 0.306 | 4.05 | 0.121 | 0.150 | random_forest (22 f.) | none | 1.5 |
| 2017 | 251 | 18 | 0.072 | 0.223 | 3.10 | 0.092 | 0.274 | random_forest (55 f.) | platt | 1.5 |
| 2018 | 251 | 28 | 0.112 | 0.319 | 2.86 | 0.207 | 0.222 | random_forest (15 f.) | none | 1.5 |
| 2019 | 252 | 18 | 0.071 | 0.143 | 2.01 | 0.158 | 0.138 | random_forest (49 f.) | none | 1.0 |
| 2020 | 253 | 17 | 0.067 | 0.105 | 1.57 | 0.122 | 0.263 | logreg (5 f.) | none | 1.5 |
| 2021 | 252 | 20 | 0.079 | 0.263 | 3.31 | 0.122 | 0.124 | random_forest (17 f.) | platt | 1.5 |
| 2022 | 251 | 10 | 0.040 | 0.033 | 0.83 | 0.040 | 0.030 | random_forest (23 f.) | isotonic | 0.5 |
| 2023 | 240 | 2 | 0.008 | 0.055 | 6.65 | 0.019 | 0.010 | logreg (5 f.) | none | 0.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 26 | 0.040 | 0.040 | 1.01 |
| low_vol | 736 | 65 | 0.088 | 0.188 | 2.12 |
| mid_vol | 612 | 41 | 0.067 | 0.082 | 1.22 |
| downtrend (too few events) | 620 | 29 | 0.047 | 0.044 | 0.94 |
| uptrend | 1382 | 103 | 0.075 | 0.149 | 2.00 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.132, permuted mean 0.070, 95th pct 0.095, p = 0.0196.
- Random feature subsets of the same size (20): real 0.132, random 90th pct 0.126, share at or above real 0.10.
- VIX: PR-AUC as is 0.132, lagged one session 0.134 (Δ CI -0.003 .. 0.008), removed 0.131 (Δ CI -0.007 .. 0.008); share of lift above 1 lost without VIX 0.02.

### `proc_T7` — barrier_vol__h3__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 239, prevalence 0.119.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.224 | 0.180 .. 0.286 | 0.671 | +0.042 | 0.023 | 0.69 | -0.45 |
| model_raw | 0.236 | 0.192 .. 0.296 | 0.676 | +0.044 | 0.023 | 0.75 | -0.26 |
| naive | 0.113 | 0.093 .. 0.134 | 0.478 | +0.000 | 0.019 | 0.81 | -0.41 |
| rule_vol | 0.212 | 0.175 .. 0.255 | 0.676 | +0.046 | 0.027 | 1.05 | 0.31 |
| logreg_all | 0.203 | 0.163 .. 0.249 | 0.684 | -0.026 | 0.069 | 0.38 | -0.84 |

Differences (model = calibrated output): model-logreg_all: -0.017 .. 0.076 (p 0.1810); model-naive: 0.071 .. 0.171 (p 0.0000); model-rule_vol: -0.031 .. 0.065 (p 0.2990). Brier skill 90% CI 0.014 .. 0.074.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.044 | 0.023 | 0.75 |
| platt | +0.050 | 0.021 | 0.84 |
| isotonic | +0.019 | 0.025 | 0.18 |

Alerts: 220 (0.110 of rows), precision 0.291, recall 0.268, F1 0.279, TP 64 / FP 156 / FN 175 / TN 1607, mean lead 2.28 sessions, median max up / down after an alert 0.063 / -0.049.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 29 | 0.115 | 0.258 | 2.24 | 0.170 | 0.340 | lightgbm (57 f.) | none | 1.5 |
| 2017 | 251 | 32 | 0.127 | 0.420 | 3.29 | 0.178 | 0.258 | logreg (27 f.) | none | 1.5 |
| 2018 | 251 | 37 | 0.147 | 0.315 | 2.14 | 0.281 | 0.316 | logreg (43 f.) | none | 1.0 |
| 2019 | 252 | 37 | 0.147 | 0.295 | 2.01 | 0.269 | 0.350 | logreg (15 f.) | none | 1.5 |
| 2020 | 253 | 26 | 0.103 | 0.317 | 3.09 | 0.154 | 0.137 | lightgbm (39 f.) | none | 1.5 |
| 2021 | 252 | 36 | 0.143 | 0.444 | 3.11 | 0.341 | 0.292 | random_forest (60 f.) | platt | 1.0 |
| 2022 | 251 | 19 | 0.076 | 0.079 | 1.05 | 0.076 | 0.185 | lightgbm (67 f.) | platt | 1.5 |
| 2023 | 240 | 23 | 0.096 | 0.124 | 1.29 | 0.137 | 0.203 | lightgbm (47 f.) | none | 1.0 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 35 | 0.054 | 0.090 | 1.69 |
| low_vol | 736 | 133 | 0.181 | 0.348 | 1.93 |
| mid_vol | 612 | 71 | 0.116 | 0.144 | 1.24 |
| downtrend | 620 | 60 | 0.097 | 0.134 | 1.39 |
| uptrend | 1382 | 179 | 0.130 | 0.294 | 2.27 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.236, permuted mean 0.123, 95th pct 0.143, p = 0.0196.
- Random feature subsets of the same size (20): real 0.236, random 90th pct 0.245, share at or above real 0.40.
- VIX: PR-AUC as is 0.236, lagged one session 0.248 (Δ CI 0.001 .. 0.031), removed 0.252 (Δ CI -0.003 .. 0.040); share of lift above 1 lost without VIX -0.14.

### `proc_T8` — close_fixed__h1__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 635, prevalence 0.317.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.501 | 0.447 .. 0.562 | 0.701 | +0.127 | 0.044 | 0.75 | -0.14 |
| model_raw | 0.497 | 0.449 .. 0.552 | 0.702 | +0.122 | 0.042 | 0.83 | 0.02 |
| naive | 0.383 | 0.348 .. 0.427 | 0.596 | +0.000 | 0.123 | 2.11 | 1.88 |
| rule_vol | 0.428 | 0.389 .. 0.470 | 0.658 | +0.078 | 0.061 | 1.09 | 0.33 |
| logreg_all | 0.520 | 0.461 .. 0.580 | 0.698 | +0.104 | 0.074 | 0.59 | -0.13 |

Differences (model = calibrated output): model-logreg_all: -0.035 .. 0.001 (p 0.9390); model-naive: 0.080 .. 0.160 (p 0.0000); model-rule_vol: 0.040 .. 0.113 (p 0.0000). Brier skill 90% CI 0.083 .. 0.175.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.122 | 0.042 | 0.83 |
| platt | +0.126 | 0.049 | 0.74 |
| isotonic | +0.106 | 0.060 | 0.24 |

Alerts: 1095 (0.547 of rows), precision 0.438, recall 0.756, F1 0.555, TP 480 / FP 615 / FN 155 / TN 752, mean lead 1.00 sessions, median max up / down after an alert 0.036 / -0.032.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 46 | 0.183 | 0.282 | 1.55 | 0.230 | 0.294 | logreg (40 f.) | none | 1.5 |
| 2017 | 251 | 30 | 0.120 | 0.210 | 1.76 | 0.127 | 0.167 | random_forest (50 f.) | platt | 1.0 |
| 2018 | 251 | 68 | 0.271 | 0.373 | 1.38 | 0.340 | 0.437 | random_forest (46 f.) | platt | 1.5 |
| 2019 | 252 | 75 | 0.298 | 0.447 | 1.50 | 0.330 | 0.478 | lightgbm (27 f.) | none | 1.5 |
| 2020 | 253 | 111 | 0.439 | 0.684 | 1.56 | 0.476 | 0.661 | xgboost (43 f.) | platt | 1.5 |
| 2021 | 252 | 85 | 0.337 | 0.521 | 1.54 | 0.401 | 0.534 | logreg (34 f.) | platt | 1.5 |
| 2022 | 251 | 140 | 0.558 | 0.584 | 1.05 | 0.558 | 0.589 | logreg (59 f.) | platt | 1.5 |
| 2023 | 240 | 80 | 0.333 | 0.412 | 1.24 | 0.341 | 0.405 | lightgbm (35 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 288 | 0.440 | 0.616 | 1.40 |
| low_vol | 736 | 172 | 0.234 | 0.395 | 1.69 |
| mid_vol | 612 | 175 | 0.286 | 0.401 | 1.40 |
| downtrend | 620 | 272 | 0.439 | 0.572 | 1.30 |
| uptrend | 1382 | 363 | 0.263 | 0.425 | 1.62 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.497, permuted mean 0.291, 95th pct 0.360, p = 0.0196.
- Random feature subsets of the same size (20): real 0.497, random 90th pct 0.509, share at or above real 0.75.
- VIX: PR-AUC as is 0.497, lagged one session 0.496 (Δ CI -0.006 .. 0.003), removed 0.488 (Δ CI -0.016 .. -0.001); share of lift above 1 lost without VIX 0.05.

### `agent_critic-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.166 | 0.113 .. 0.266 | 0.721 | +0.042 | 0.023 | 0.72 | -0.31 |
| model_raw | 0.163 | 0.110 .. 0.261 | 0.719 | +0.044 | 0.023 | 0.77 | -0.29 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.080 | 0.058 .. 0.103 | 0.606 | +0.011 | 0.019 | 0.74 | -0.51 |
| logreg_all | 0.109 | 0.081 .. 0.164 | 0.705 | -0.163 | 0.051 | 0.30 | -1.59 |
| lightgbm | 0.121 | 0.091 .. 0.178 | 0.669 | -0.014 | 0.036 | 0.35 | -1.27 |

Differences (model = calibrated output): model-lightgbm: -0.006 .. 0.116 (p 0.0760); model-naive: 0.072 .. 0.213 (p 0.0000); model-rule_vol: 0.040 .. 0.181 (p 0.0000). Brier skill 90% CI 0.013 .. 0.081.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.044 | 0.023 | 0.77 |
| platt | +0.030 | 0.016 | 0.64 |
| isotonic | -0.099 | 0.028 | 0.12 |

Alerts: 121 (0.060 of rows), precision 0.182, recall 0.204, F1 0.192, TP 22 / FP 99 / FN 86 / TN 1795, mean lead 2.32 sessions, median max up / down after an alert 0.067 / -0.052.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.243 | 5.57 | 0.056 | 0.181 | logreg (8 f.) | platt | 1.0 |
| 2017 | 251 | 14 | 0.056 | 0.434 | 7.79 | 0.087 | 0.355 | logreg (8 f.) | platt | 1.5 |
| 2018 | 251 | 9 | 0.036 | 0.193 | 5.39 | 0.074 | 0.173 | logreg (8 f.) | none | 1.5 |
| 2019 | 252 | 19 | 0.075 | 0.269 | 3.56 | 0.114 | 0.144 | logreg (8 f.) | none | 1.5 |
| 2020 | 253 | 9 | 0.036 | 0.243 | 6.83 | 0.029 | 0.181 | logreg (8 f.) | none | 1.5 |
| 2021 | 252 | 16 | 0.063 | 0.579 | 9.11 | 0.251 | 0.211 | logreg (8 f.) | none | 1.5 |
| 2022 | 251 | 9 | 0.036 | 0.122 | 3.40 | 0.036 | 0.089 | logreg (8 f.) | none | 1.0 |
| 2023 | 240 | 21 | 0.087 | 0.147 | 1.68 | 0.120 | 0.112 | logreg (8 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.060 | 4.33 |
| low_vol | 736 | 69 | 0.094 | 0.253 | 2.70 |
| mid_vol | 612 | 30 | 0.049 | 0.099 | 2.02 |
| downtrend | 620 | 31 | 0.050 | 0.116 | 2.33 |
| uptrend | 1382 | 77 | 0.056 | 0.217 | 3.89 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.163, permuted mean 0.057, 95th pct 0.072, p = 0.0196.
- Random feature subsets of the same size (20): real 0.163, random 90th pct 0.096, share at or above real 0.00.
- VIX: PR-AUC as is 0.163, lagged one session 0.147 (Δ CI -0.038 .. 0.005), removed 0.106 (Δ CI -0.125 .. -0.017); share of lift above 1 lost without VIX 0.52.

### `agent_critic-2` — close_fixed__h1__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 353, prevalence 0.176.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.306 | 0.270 .. 0.349 | 0.671 | +0.051 | 0.038 | 0.56 | -0.58 |
| model_raw | 0.315 | 0.279 .. 0.357 | 0.680 | +0.049 | 0.045 | 0.56 | -0.55 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.231 | 0.211 .. 0.253 | 0.630 | +0.041 | 0.030 | 0.95 | 0.14 |
| logreg_all | 0.322 | 0.284 .. 0.366 | 0.676 | -0.001 | 0.079 | 0.38 | -0.82 |

Differences (model = calibrated output): model-logreg_all: -0.028 .. -0.003 (p 0.9760); model-naive: 0.069 .. 0.135 (p 0.0000); model-rule_vol: 0.047 .. 0.110 (p 0.0000). Brier skill 90% CI 0.033 .. 0.073.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.049 | 0.045 | 0.56 |
| platt | +0.059 | 0.033 | 0.62 |
| isotonic | +0.041 | 0.036 | 0.14 |

Alerts: 584 (0.292 of rows), precision 0.293, recall 0.484, F1 0.365, TP 171 / FP 413 / FN 182 / TN 1236, mean lead 1.00 sessions, median max up / down after an alert 0.044 / -0.036.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.193 | 1.87 | 0.148 | 0.190 | logreg (70 f.) | platt | 1.5 |
| 2017 | 251 | 17 | 0.068 | 0.165 | 2.43 | 0.079 | 0.145 | logreg (70 f.) | none | 1.5 |
| 2018 | 251 | 34 | 0.135 | 0.282 | 2.08 | 0.202 | 0.255 | logreg (70 f.) | none | 1.5 |
| 2019 | 252 | 48 | 0.190 | 0.268 | 1.41 | 0.217 | 0.313 | logreg (70 f.) | isotonic | 1.0 |
| 2020 | 253 | 66 | 0.261 | 0.435 | 1.67 | 0.278 | 0.458 | logreg (70 f.) | none | 1.5 |
| 2021 | 252 | 50 | 0.198 | 0.388 | 1.96 | 0.236 | 0.390 | logreg (70 f.) | platt | 1.5 |
| 2022 | 251 | 66 | 0.263 | 0.318 | 1.21 | 0.263 | 0.347 | logreg (70 f.) | platt | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.266 | 1.39 | 0.192 | 0.286 | logreg (70 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.370 | 1.61 |
| low_vol | 736 | 101 | 0.137 | 0.252 | 1.84 |
| mid_vol | 612 | 102 | 0.167 | 0.263 | 1.58 |
| downtrend | 620 | 150 | 0.242 | 0.362 | 1.50 |
| uptrend | 1382 | 203 | 0.147 | 0.271 | 1.85 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.315, permuted mean 0.158, 95th pct 0.197, p = 0.0196.
- Random feature subsets of the same size (20): real 0.315, random 90th pct 0.318, share at or above real 0.65.
- VIX: not used by this result.

### `agent_quant-1` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.488 | 0.453 .. 0.532 | 0.675 | +0.098 | 0.058 | 0.69 | -0.08 |
| model_raw | 0.495 | 0.464 .. 0.542 | 0.675 | +0.077 | 0.087 | 0.56 | -0.06 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.434 | 0.403 .. 0.469 | 0.642 | +0.078 | 0.050 | 0.85 | 0.12 |
| logreg_all | 0.528 | 0.487 .. 0.575 | 0.669 | +0.037 | 0.129 | 0.37 | -0.23 |

Differences (model = calibrated output): model-logreg_all: -0.069 .. -0.010 (p 0.9895); model-naive: 0.060 .. 0.118 (p 0.0000); model-rule_vol: 0.033 .. 0.080 (p 0.0005). Brier skill 90% CI 0.066 .. 0.135.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.077 | 0.087 | 0.56 |
| platt | +0.098 | 0.058 | 0.69 |
| isotonic | +0.051 | 0.089 | 0.12 |

Alerts: 1030 (0.514 of rows), precision 0.445, recall 0.672, F1 0.535, TP 458 / FP 572 / FN 224 / TN 748, mean lead 1.75 sessions, median max up / down after an alert 0.070 / -0.062.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.328 | 1.56 | 0.337 | 0.347 | lightgbm (74 f.) | platt | 1.0 |
| 2017 | 251 | 43 | 0.171 | 0.252 | 1.47 | 0.172 | 0.237 | lightgbm (74 f.) | platt | 1.5 |
| 2018 | 251 | 71 | 0.283 | 0.514 | 1.82 | 0.402 | 0.525 | lightgbm (74 f.) | platt | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.564 | 1.56 | 0.415 | 0.523 | lightgbm (74 f.) | platt | 1.5 |
| 2020 | 253 | 112 | 0.443 | 0.588 | 1.33 | 0.477 | 0.659 | lightgbm (74 f.) | platt | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.586 | 1.49 | 0.416 | 0.566 | lightgbm (74 f.) | platt | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.575 | 1.24 | 0.462 | 0.605 | lightgbm (74 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.480 | 1.19 | 0.428 | 0.506 | lightgbm (74 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.536 | 1.26 |
| low_vol | 736 | 192 | 0.261 | 0.420 | 1.61 |
| mid_vol | 612 | 211 | 0.345 | 0.480 | 1.39 |
| downtrend | 620 | 296 | 0.477 | 0.555 | 1.16 |
| uptrend | 1382 | 386 | 0.279 | 0.412 | 1.48 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.495, permuted mean 0.318, 95th pct 0.376, p = 0.0196.
- VIX: PR-AUC as is 0.495, lagged one session 0.492 (Δ CI -0.010 .. 0.004), removed 0.482 (Δ CI -0.027 .. -0.002); share of lift above 1 lost without VIX 0.08.

### `agent_quant-2` — close_fixed__h1__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 353, prevalence 0.176.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.302 | 0.273 .. 0.341 | 0.680 | +0.052 | 0.042 | 0.59 | -0.49 |
| model_raw | 0.307 | 0.278 .. 0.346 | 0.686 | +0.051 | 0.048 | 0.60 | -0.44 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.231 | 0.211 .. 0.253 | 0.630 | +0.041 | 0.030 | 0.95 | 0.14 |
| logreg_all | 0.322 | 0.284 .. 0.366 | 0.676 | -0.001 | 0.079 | 0.38 | -0.82 |

Differences (model = calibrated output): model-logreg_all: -0.039 .. 0.004 (p 0.9170); model-naive: 0.074 .. 0.124 (p 0.0000); model-rule_vol: 0.051 .. 0.099 (p 0.0000). Brier skill 90% CI 0.033 .. 0.073.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.051 | 0.048 | 0.60 |
| platt | +0.052 | 0.026 | 0.54 |
| isotonic | +0.033 | 0.042 | 0.15 |

Alerts: 640 (0.320 of rows), precision 0.286, recall 0.518, F1 0.369, TP 183 / FP 457 / FN 170 / TN 1192, mean lead 1.00 sessions, median max up / down after an alert 0.043 / -0.035.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.185 | 1.80 | 0.148 | 0.190 | logreg (12 f.) | none | 1.5 |
| 2017 | 251 | 17 | 0.068 | 0.191 | 2.82 | 0.079 | 0.145 | logreg (12 f.) | none | 1.5 |
| 2018 | 251 | 34 | 0.135 | 0.297 | 2.19 | 0.202 | 0.255 | logreg (12 f.) | none | 1.5 |
| 2019 | 252 | 48 | 0.190 | 0.335 | 1.76 | 0.217 | 0.313 | logreg (12 f.) | none | 1.0 |
| 2020 | 253 | 66 | 0.261 | 0.402 | 1.54 | 0.278 | 0.458 | logreg (12 f.) | none | 1.5 |
| 2021 | 252 | 50 | 0.198 | 0.391 | 1.97 | 0.236 | 0.390 | logreg (12 f.) | none | 1.5 |
| 2022 | 251 | 66 | 0.263 | 0.340 | 1.29 | 0.263 | 0.347 | logreg (12 f.) | none | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.254 | 1.33 | 0.192 | 0.286 | logreg (12 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.369 | 1.61 |
| low_vol | 736 | 101 | 0.137 | 0.257 | 1.87 |
| mid_vol | 612 | 102 | 0.167 | 0.241 | 1.45 |
| downtrend | 620 | 150 | 0.242 | 0.352 | 1.46 |
| uptrend | 1382 | 203 | 0.147 | 0.270 | 1.84 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.307, permuted mean 0.158, 95th pct 0.197, p = 0.0196.
- Random feature subsets of the same size (20): real 0.307, random 90th pct 0.311, share at or above real 0.25.
- VIX: PR-AUC as is 0.307, lagged one session 0.306 (Δ CI -0.004 .. 0.002), removed 0.297 (Δ CI -0.018 .. -0.003); share of lift above 1 lost without VIX 0.07.

### `agent_regime-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.135 | 0.098 .. 0.196 | 0.657 | +0.017 | 0.024 | 0.47 | -1.23 |
| model_raw | 0.135 | 0.098 .. 0.196 | 0.657 | +0.017 | 0.024 | 0.47 | -1.23 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.080 | 0.058 .. 0.103 | 0.606 | +0.011 | 0.019 | 0.74 | -0.51 |
| logreg_all | 0.109 | 0.081 .. 0.164 | 0.705 | -0.163 | 0.051 | 0.30 | -1.59 |
| lightgbm | 0.121 | 0.091 .. 0.178 | 0.669 | -0.014 | 0.036 | 0.35 | -1.27 |

Differences (model = calibrated output): model-lightgbm: -0.022 .. 0.052 (p 0.2680); model-naive: 0.055 .. 0.147 (p 0.0000); model-rule_vol: 0.020 .. 0.117 (p 0.0060). Brier skill 90% CI -0.007 .. 0.052.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.017 | 0.024 | 0.47 |
| platt | +0.017 | 0.019 | 0.54 |
| isotonic | -0.038 | 0.023 | 0.12 |

Alerts: 126 (0.063 of rows), precision 0.167, recall 0.194, F1 0.179, TP 21 / FP 105 / FN 87 / TN 1789, mean lead 2.52 sessions, median max up / down after an alert 0.091 / -0.049.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.329 | 7.54 | 0.056 | 0.181 | lightgbm (15 f.) | none | 0.75 |
| 2017 | 251 | 14 | 0.056 | 0.330 | 5.92 | 0.087 | 0.355 | lightgbm (15 f.) | none | 1.0 |
| 2018 | 251 | 9 | 0.036 | 0.098 | 2.74 | 0.074 | 0.173 | lightgbm (15 f.) | none | 1.5 |
| 2019 | 252 | 19 | 0.075 | 0.159 | 2.11 | 0.114 | 0.144 | lightgbm (15 f.) | none | 1.0 |
| 2020 | 253 | 9 | 0.036 | 0.114 | 3.20 | 0.029 | 0.181 | lightgbm (15 f.) | none | 1.0 |
| 2021 | 252 | 16 | 0.063 | 0.278 | 4.37 | 0.251 | 0.211 | lightgbm (15 f.) | none | 1.0 |
| 2022 | 251 | 9 | 0.036 | 0.052 | 1.46 | 0.036 | 0.089 | lightgbm (15 f.) | none | 1.5 |
| 2023 | 240 | 21 | 0.087 | 0.116 | 1.32 | 0.120 | 0.112 | lightgbm (15 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.079 | 5.77 |
| low_vol | 736 | 69 | 0.094 | 0.208 | 2.22 |
| mid_vol | 612 | 30 | 0.049 | 0.068 | 1.40 |
| downtrend | 620 | 31 | 0.050 | 0.079 | 1.59 |
| uptrend | 1382 | 77 | 0.056 | 0.196 | 3.52 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.135, permuted mean 0.058, 95th pct 0.071, p = 0.0196.
- Random feature subsets of the same size (20): real 0.135, random 90th pct 0.118, share at or above real 0.05.
- VIX: PR-AUC as is 0.135, lagged one session 0.121 (Δ CI -0.034 .. 0.006), removed 0.114 (Δ CI -0.049 .. 0.005); share of lift above 1 lost without VIX 0.26.

### `agent_regime-2` — barrier_fixed__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 601, prevalence 0.300.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.420 | 0.363 .. 0.481 | 0.657 | +0.066 | 0.055 | 0.89 | 0.10 |
| model_raw | 0.424 | 0.365 .. 0.484 | 0.647 | +0.065 | 0.052 | 0.79 | -0.00 |
| naive | 0.368 | 0.327 .. 0.420 | 0.596 | +0.000 | 0.113 | 2.06 | 1.76 |
| rule_vol | 0.384 | 0.333 .. 0.434 | 0.604 | +0.035 | 0.077 | 0.92 | 0.17 |
| logreg_all | 0.382 | 0.333 .. 0.438 | 0.588 | +0.002 | 0.088 | 0.36 | -0.44 |
| random_forest | 0.413 | 0.367 .. 0.465 | 0.651 | +0.071 | 0.034 | 1.00 | 0.18 |

Differences (model = calibrated output): model-naive: -0.001 .. 0.096 (p 0.0545); model-random_forest: -0.032 .. 0.043 (p 0.4475); model-rule_vol: -0.011 .. 0.084 (p 0.1160). Brier skill 90% CI 0.039 .. 0.098.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.065 | 0.052 | 0.79 |
| platt | +0.051 | 0.070 | 0.68 |
| isotonic | +0.044 | 0.075 | 0.73 |

Alerts: 1176 (0.587 of rows), precision 0.357, recall 0.699, F1 0.473, TP 420 / FP 756 / FN 181 / TN 645, mean lead 1.72 sessions, median max up / down after an alert 0.066 / -0.055.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 41 | 0.163 | 0.156 | 0.96 | 0.174 | 0.263 | logreg (7 f.) | isotonic | 0.5 |
| 2017 | 251 | 32 | 0.127 | 0.139 | 1.09 | 0.131 | 0.138 | logreg (7 f.) | none | 1.0 |
| 2018 | 251 | 82 | 0.327 | 0.433 | 1.32 | 0.364 | 0.434 | logreg (7 f.) | none | 1.0 |
| 2019 | 252 | 59 | 0.234 | 0.233 | 1.00 | 0.211 | 0.241 | logreg (7 f.) | none | 1.5 |
| 2020 | 253 | 84 | 0.332 | 0.500 | 1.51 | 0.352 | 0.392 | logreg (7 f.) | none | 1.5 |
| 2021 | 252 | 84 | 0.333 | 0.393 | 1.18 | 0.358 | 0.403 | logreg (7 f.) | platt | 1.5 |
| 2022 | 251 | 148 | 0.590 | 0.563 | 0.96 | 0.590 | 0.618 | logreg (7 f.) | platt | 1.5 |
| 2023 | 240 | 71 | 0.296 | 0.308 | 1.04 | 0.291 | 0.306 | logreg (7 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 260 | 0.398 | 0.503 | 1.27 |
| low_vol | 736 | 179 | 0.243 | 0.309 | 1.27 |
| mid_vol | 612 | 162 | 0.265 | 0.361 | 1.36 |
| downtrend | 620 | 251 | 0.405 | 0.468 | 1.16 |
| uptrend | 1382 | 350 | 0.253 | 0.357 | 1.41 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.424, permuted mean 0.291, 95th pct 0.378, p = 0.0196.
- Random feature subsets of the same size (20): real 0.424, random 90th pct 0.441, share at or above real 0.40.
- VIX: PR-AUC as is 0.424, lagged one session 0.426 (Δ CI -0.002 .. 0.006), removed 0.424 (Δ CI -0.014 .. 0.013); share of lift above 1 lost without VIX 0.00.

### `agent_technical-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.100 | 0.075 .. 0.148 | 0.658 | +0.004 | 0.024 | 0.23 | -2.08 |
| model_raw | 0.098 | 0.075 .. 0.140 | 0.671 | -0.016 | 0.029 | 0.46 | -1.32 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.080 | 0.058 .. 0.103 | 0.606 | +0.011 | 0.019 | 0.74 | -0.51 |
| logreg_all | 0.109 | 0.081 .. 0.164 | 0.705 | -0.163 | 0.051 | 0.30 | -1.59 |
| lightgbm | 0.121 | 0.091 .. 0.178 | 0.669 | -0.014 | 0.036 | 0.35 | -1.27 |

Differences (model = calibrated output): model-lightgbm: -0.057 .. 0.007 (p 0.8965); model-naive: 0.034 .. 0.097 (p 0.0000); model-rule_vol: -0.003 .. 0.066 (p 0.0715). Brier skill 90% CI -0.025 .. 0.033.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.016 | 0.029 | 0.46 |
| platt | +0.012 | 0.014 | 0.65 |
| isotonic | -0.034 | 0.024 | 0.11 |

Alerts: 159 (0.079 of rows), precision 0.101, recall 0.148, F1 0.120, TP 16 / FP 143 / FN 92 / TN 1751, mean lead 2.50 sessions, median max up / down after an alert 0.070 / -0.047.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.118 | 2.69 | 0.056 | 0.181 | lightgbm (27 f.) | none | 1.5 |
| 2017 | 251 | 14 | 0.056 | 0.223 | 4.00 | 0.087 | 0.355 | lightgbm (27 f.) | none | 1.5 |
| 2018 | 251 | 9 | 0.036 | 0.205 | 5.73 | 0.074 | 0.173 | lightgbm (27 f.) | platt | 0.5 |
| 2019 | 252 | 19 | 0.075 | 0.146 | 1.94 | 0.114 | 0.144 | lightgbm (27 f.) | isotonic | 0.5 |
| 2020 | 253 | 9 | 0.036 | 0.273 | 7.68 | 0.029 | 0.181 | lightgbm (27 f.) | none | 1.5 |
| 2021 | 252 | 16 | 0.063 | 0.120 | 1.88 | 0.251 | 0.211 | lightgbm (27 f.) | none | 0.5 |
| 2022 | 251 | 9 | 0.036 | 0.049 | 1.38 | 0.036 | 0.089 | lightgbm (27 f.) | platt | 1.0 |
| 2023 | 240 | 21 | 0.087 | 0.099 | 1.13 | 0.120 | 0.112 | lightgbm (27 f.) | platt | 1.0 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.100 | 7.27 |
| low_vol | 736 | 69 | 0.094 | 0.139 | 1.49 |
| mid_vol | 612 | 30 | 0.049 | 0.093 | 1.91 |
| downtrend | 620 | 31 | 0.050 | 0.070 | 1.40 |
| uptrend | 1382 | 77 | 0.056 | 0.119 | 2.14 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.098, permuted mean 0.057, 95th pct 0.076, p = 0.0392.
- Random feature subsets of the same size (20): real 0.098, random 90th pct 0.146, share at or above real 1.00.
- VIX: not used by this result.

### `agent_technical-3` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.519 | 0.477 .. 0.565 | 0.675 | +0.102 | 0.058 | 0.59 | -0.12 |
| model_raw | 0.515 | 0.477 .. 0.559 | 0.671 | +0.091 | 0.072 | 0.58 | -0.14 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.434 | 0.403 .. 0.469 | 0.642 | +0.078 | 0.050 | 0.85 | 0.12 |
| logreg_all | 0.528 | 0.487 .. 0.575 | 0.669 | +0.037 | 0.129 | 0.37 | -0.23 |

Differences (model = calibrated output): model-logreg_all: -0.031 .. 0.013 (p 0.7640); model-naive: 0.083 .. 0.156 (p 0.0000); model-rule_vol: 0.054 .. 0.119 (p 0.0000). Brier skill 90% CI 0.068 .. 0.140.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.091 | 0.072 | 0.58 |
| platt | +0.106 | 0.049 | 0.65 |
| isotonic | +0.085 | 0.079 | 0.18 |

Alerts: 951 (0.475 of rows), precision 0.456, recall 0.636, F1 0.532, TP 434 / FP 517 / FN 248 / TN 803, mean lead 1.74 sessions, median max up / down after an alert 0.072 / -0.063.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.363 | 1.73 | 0.337 | 0.347 | logreg (20 f.) | platt | 1.5 |
| 2017 | 251 | 43 | 0.171 | 0.228 | 1.33 | 0.172 | 0.237 | logreg (20 f.) | none | 1.5 |
| 2018 | 251 | 71 | 0.283 | 0.580 | 2.05 | 0.402 | 0.525 | logreg (20 f.) | none | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.464 | 1.29 | 0.415 | 0.523 | logreg (20 f.) | none | 1.0 |
| 2020 | 253 | 112 | 0.443 | 0.628 | 1.42 | 0.477 | 0.659 | logreg (20 f.) | none | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.614 | 1.56 | 0.416 | 0.566 | logreg (20 f.) | none | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.627 | 1.36 | 0.462 | 0.605 | logreg (20 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.436 | 1.08 | 0.428 | 0.506 | logreg (20 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.601 | 1.41 |
| low_vol | 736 | 192 | 0.261 | 0.410 | 1.57 |
| mid_vol | 612 | 211 | 0.345 | 0.487 | 1.41 |
| downtrend | 620 | 296 | 0.477 | 0.611 | 1.28 |
| uptrend | 1382 | 386 | 0.279 | 0.412 | 1.48 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.515, permuted mean 0.303, 95th pct 0.368, p = 0.0196.
- Random feature subsets of the same size (20): real 0.515, random 90th pct 0.526, share at or above real 0.65.
- VIX: PR-AUC as is 0.515, lagged one session 0.513 (Δ CI -0.004 .. -0.000), removed 0.517 (Δ CI -0.005 .. 0.008); share of lift above 1 lost without VIX -0.02.

