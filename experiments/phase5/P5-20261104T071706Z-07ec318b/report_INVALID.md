# Phase 5 report: nested optimization and robust validation

Run `P5-20261104T071706Z-07ec318b` (commit `fe38b5004ce4f7c00ea9f2f6038bc2f0f7dec96f`, config sha256 `07ec318b67838cdd…`, Optuna 5.0.0). Generated from `experiments/phase5/P5-20261104T071706Z-07ec318b/`; do not edit by hand. Plan: `docs/phase5_plan.md`.

**Development period only.** The final OOS period (from 2024-01-02) was not read. Outer years 2016-2023 were already seen by the Phase 4 agents (Phase 3 pooled 2014-2023 results), so these figures test robustness inside the development period; they are not independent evidence. Agent proposals are treated as pre-registered hypotheses, not discoveries.

## Search budget

64 studies, 2560 trials (2510 complete, 50 failed and kept in the logs). Budget per study: 40 trials, timeout 900 s.

| target | trials | complete | failed | logreg | RF | LightGBM | XGBoost | Pareto points (objective vs ECE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 | 320 | 313 | 7 | 52 | 49 | 130 | 82 | 38 |
| T2 | 320 | 314 | 6 | 100 | 78 | 75 | 61 | 31 |
| T3 | 320 | 319 | 1 | 45 | 54 | 97 | 123 | 36 |
| T4 | 320 | 313 | 7 | 73 | 58 | 110 | 72 | 34 |
| T5 | 320 | 314 | 6 | 58 | 45 | 123 | 88 | 33 |
| T6 | 320 | 315 | 5 | 105 | 96 | 47 | 67 | 33 |
| T7 | 320 | 309 | 11 | 67 | 90 | 75 | 77 | 31 |
| T8 | 320 | 313 | 7 | 36 | 36 | 111 | 130 | 46 |

## Verdicts

Grades follow `docs/phase5_plan.md` section 10. Core = test vs reference survives Holm, PR-AUC above naive (CI), ECE, Brier skill (CI), label permutation.

| result | target | grade | core checks | years > naive | regimes ok | events ok | VIX dependent | direction | feature-selection claim | beats Phase 3 best (CI) |
|---|---|---|---|---:|---|---|---|---|---|---|
| `proc_T1` | close_fixed__h1__up | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=ok, permutation=fail | 7/8 | True | True | False | False | False | True |
| `proc_T2` | barrier_fixed__h3__up | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=ok | 5/8 | True | True | False | False | False | True |
| `proc_T3` | barrier_fixed__h3__down | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=fail, permutation=fail | 6/8 | True | True | False | False | False | True |
| `proc_T4` | barrier_fixed__h3__any | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=fail | 3/8 | True | True | False | None | False | True |
| `proc_T5` | barrier_vol__h3__up | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 6/8 | False | False | False | False | False | False |
| `proc_T6` | barrier_vol__h3__down | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 6/8 | True | False | False | False | True | True |
| `proc_T7` | barrier_vol__h3__any | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 5/8 | True | True | False | None | True | False |
| `proc_T8` | close_fixed__h1__any | **기각** | holm_vs_naive=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=fail | 4/8 | True | True | False | None | False | True |
| `agent_critic-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 6/8 | False | False | False | False | False | False |
| `agent_critic-2` | close_fixed__h1__up | **기각** | holm_vs_rule_vol=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=fail, permutation=fail | 3/8 | True | True | False | False | False | True |
| `agent_quant-1` | barrier_fixed__h3__up | **기각** | holm_vs_logreg_all=ok, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=ok | 5/8 | True | True | False | False | None | True |
| `agent_quant-2` | close_fixed__h1__up | **기각** | holm_vs_logreg_all=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=ok, permutation=fail | 5/8 | True | True | False | False | False | True |
| `agent_regime-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 5/8 | False | False | True | False | False | False |
| `agent_regime-2` | barrier_fixed__h3__down | **기각** | holm_vs_rule_vol=fail, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=fail | 6/8 | True | True | False | False | False | True |
| `agent_technical-1` | barrier_vol__h3__up | **기각** | holm_vs_lightgbm=fail, beats_naive_ci=fail, ece=ok, brier_skill_ci=fail, permutation=fail | 3/8 | False | False | False | False | False | False |
| `agent_technical-3` | barrier_fixed__h3__up | **기각** | holm_vs_logreg_all=ok, beats_naive_ci=fail, ece=fail, brier_skill_ci=ok, permutation=ok | 5/8 | True | True | False | False | True | True |

## Multiple comparisons (Holm family fixed before the run)

29 tests; one-sided block-bootstrap P(Δ PR-AUC ≤ 0), 2000 replicates (block 20), so the smallest reportable p is 0.0005. α = 0.05.

| test | p | Holm | BH | pass |
|---|---:|---:|---:|---|
| proc_T1 vs naive | 0.2905 | 1.0000 | 0.4434 | no |
| proc_T1 vs logreg_all | 0.0085 | 0.1870 | 0.0308 | no |
| proc_T2 vs naive | 0.6250 | 1.0000 | 0.7880 | no |
| proc_T2 vs logreg_all | 0.0020 | 0.0480 | 0.0097 | **yes** |
| proc_T3 vs naive | 0.9625 | 1.0000 | 0.9975 | no |
| proc_T3 vs random_forest | 0.0160 | 0.3200 | 0.0464 | no |
| proc_T4 vs naive | 0.9735 | 1.0000 | 0.9975 | no |
| proc_T4 vs logreg_all | 0.0000 | 0.0000 | 0.0000 | **yes** |
| proc_T5 vs naive | 0.1415 | 1.0000 | 0.2736 | no |
| proc_T5 vs lightgbm | 0.7005 | 1.0000 | 0.8464 | no |
| proc_T6 vs naive | 0.1080 | 1.0000 | 0.2237 | no |
| proc_T6 vs random_forest | 0.0485 | 0.8730 | 0.1172 | no |
| proc_T7 vs naive | 0.2400 | 1.0000 | 0.4094 | no |
| proc_T7 vs logreg_all | 0.0695 | 1.0000 | 0.1550 | no |
| proc_T8 vs naive | 0.9975 | 1.0000 | 0.9975 | no |
| proc_T8 vs logreg_all | 0.0000 | 0.0000 | 0.0000 | **yes** |
| agent_critic-1 vs lightgbm | 0.8455 | 1.0000 | 0.9808 | no |
| agent_critic-2 vs rule_vol | 0.2185 | 1.0000 | 0.3960 | no |
| agent_quant-1 vs logreg_all | 0.0005 | 0.0130 | 0.0029 | **yes** |
| agent_quant-2 vs logreg_all | 0.0030 | 0.0690 | 0.0124 | no |
| agent_regime-1 vs lightgbm | 0.5095 | 1.0000 | 0.7036 | no |
| agent_regime-2 vs rule_vol | 0.0265 | 0.5035 | 0.0699 | no |
| agent_technical-1 vs lightgbm | 0.5700 | 1.0000 | 0.7514 | no |
| agent_technical-3 vs logreg_all | 0.0000 | 0.0000 | 0.0000 | **yes** |
| D1_T1 directional vs any | 0.0005 | 0.0130 | 0.0029 | **yes** |
| D1_T2 directional vs any | 0.0125 | 0.2625 | 0.0403 | no |
| D1_T3 directional vs any | 0.9480 | 1.0000 | 0.9975 | no |
| D1_T5 directional vs any | 0.4025 | 1.0000 | 0.5836 | no |
| D1_T6 directional vs any | 0.2655 | 1.0000 | 0.4278 | no |

## Direction tests

D1: PR-AUC on the directional label of the directional score minus the non-directional (any) score. D2: AUC of the directional score for 'this side' among rows where exactly one side was touched (0.5 = no direction information).

| test | rows | PR-AUC directional | PR-AUC any-score | Δ 90% CI | p | one-sided events | share this side | D2 AUC | D2 90% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| D1_T1 | 2002 | 0.209 | 0.194 | +0.006 .. +0.022 | 0.0005 | 635 | 0.556 | 0.490 | 0.450 .. 0.515 |
| D1_T2 | 2002 | 0.401 | 0.376 | +0.006 .. +0.039 | 0.0125 | 1203 | 0.538 | 0.482 | 0.444 .. 0.502 |
| D1_T3 | 2002 | 0.337 | 0.361 | -0.050 .. +0.000 | 0.9480 | 1203 | 0.462 | 0.517 | 0.491 .. 0.560 |
| D1_T5 | 2002 | 0.053 | 0.050 | -0.013 .. +0.014 | 0.4025 | 239 | 0.452 | 0.448 | 0.383 .. 0.535 |
| D1_T6 | 2002 | 0.082 | 0.072 | -0.013 .. +0.035 | 0.2655 | 239 | 0.548 | 0.479 | 0.420 .. 0.557 |
| agent_critic-1 (agent) | 2002 | 0.050 | 0.050 | -0.014 .. +0.008 | 0.6130 | 239 | 0.452 | 0.432 | 0.335 .. 0.494 |
| agent_critic-2 (agent) | 2002 | 0.198 | 0.194 | -0.009 .. +0.018 | 0.2770 | 635 | 0.556 | 0.489 | 0.447 .. 0.519 |
| agent_quant-1 (agent) | 2002 | 0.411 | 0.376 | +0.016 .. +0.052 | 0.0005 | 1203 | 0.538 | 0.486 | 0.445 .. 0.510 |
| agent_quant-2 (agent) | 2002 | 0.206 | 0.194 | -0.001 .. +0.026 | 0.0660 | 635 | 0.556 | 0.479 | 0.439 .. 0.504 |
| agent_regime-1 (agent) | 2002 | 0.055 | 0.050 | -0.014 .. +0.027 | 0.3535 | 239 | 0.452 | 0.506 | 0.427 .. 0.563 |
| agent_regime-2 (agent) | 2002 | 0.374 | 0.361 | -0.008 .. +0.040 | 0.1395 | 1203 | 0.462 | 0.521 | 0.500 .. 0.560 |
| agent_technical-1 (agent) | 2002 | 0.053 | 0.050 | -0.013 .. +0.018 | 0.3630 | 239 | 0.452 | 0.527 | 0.451 .. 0.618 |
| agent_technical-3 (agent) | 2002 | 0.410 | 0.376 | +0.012 .. +0.052 | 0.0025 | 1203 | 0.538 | 0.490 | 0.451 .. 0.512 |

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
| model | 0.209 | 0.188 .. 0.232 | 0.591 | +0.019 | 0.040 | 0.57 | -0.50 |
| model_raw | 0.202 | 0.182 .. 0.230 | 0.541 | -0.019 | 0.064 | 0.11 | -1.31 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.195 | 0.174 .. 0.216 | 0.548 | +0.003 | 0.051 | 0.63 | -0.31 |
| logreg_all | 0.177 | 0.158 .. 0.202 | 0.508 | -0.106 | 0.098 | 0.03 | -1.49 |

Differences (model = calibrated output): model-logreg_all: 0.011 .. 0.052 (p 0.0085); model-naive: -0.005 .. 0.011 (p 0.2905); model-rule_vol: 0.005 .. 0.027 (p 0.0030). Brier skill 90% CI 0.008 .. 0.029.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.019 | 0.064 | 0.11 |
| platt | +0.019 | 0.041 | 0.60 |
| isotonic | -0.015 | 0.055 | 0.09 |

Alerts: 629 (0.314 of rows), precision 0.223, recall 0.397, F1 0.285, TP 140 / FP 489 / FN 213 / TN 1160, mean lead 1.00 sessions, median max up / down after an alert 0.033 / -0.028.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.115 | 1.12 | 0.097 | 0.129 | xgboost (28 f.) | platt | 0.5 |
| 2017 | 251 | 17 | 0.068 | 0.095 | 1.40 | 0.077 | 0.174 | lightgbm (32 f.) | none | 0.75 |
| 2018 | 251 | 34 | 0.135 | 0.146 | 1.08 | 0.119 | 0.128 | lightgbm (40 f.) | none | 1.5 |
| 2019 | 252 | 48 | 0.190 | 0.274 | 1.44 | 0.192 | 0.194 | lightgbm (22 f.) | platt | 0.75 |
| 2020 | 253 | 66 | 0.261 | 0.269 | 1.03 | 0.252 | 0.255 | lightgbm (22 f.) | platt | 1.5 |
| 2021 | 252 | 50 | 0.198 | 0.222 | 1.12 | 0.193 | 0.180 | lightgbm (10 f.) | platt | 1.5 |
| 2022 | 251 | 66 | 0.263 | 0.269 | 1.02 | 0.250 | 0.262 | lightgbm (31 f.) | platt | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.188 | 0.98 | 0.194 | 0.244 | xgboost (38 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.271 | 1.18 |
| low_vol | 736 | 101 | 0.137 | 0.190 | 1.38 |
| mid_vol | 612 | 102 | 0.167 | 0.198 | 1.19 |
| downtrend | 620 | 150 | 0.242 | 0.280 | 1.16 |
| uptrend | 1382 | 203 | 0.147 | 0.173 | 1.18 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.202, permuted mean 0.163, 95th pct 0.205, p = 0.0980.
- Random feature subsets of the same size (20): real 0.202, random 90th pct 0.214, share at or above real 0.55.
- VIX: not used by this result.

### `proc_T2` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.401 | 0.362 .. 0.441 | 0.581 | +0.030 | 0.070 | 0.54 | -0.12 |
| model_raw | 0.391 | 0.353 .. 0.428 | 0.555 | -0.003 | 0.092 | 0.39 | -0.22 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.385 | 0.344 .. 0.421 | 0.559 | +0.006 | 0.094 | 0.74 | 0.17 |
| logreg_all | 0.347 | 0.315 .. 0.380 | 0.509 | -0.084 | 0.138 | 0.06 | -0.61 |

Differences (model = calibrated output): model-logreg_all: 0.019 .. 0.089 (p 0.0020); model-naive: -0.014 .. 0.009 (p 0.6250); model-rule_vol: 0.003 .. 0.035 (p 0.0190). Brier skill 90% CI 0.010 .. 0.049.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.003 | 0.092 | 0.39 |
| platt | +0.043 | 0.068 | 0.70 |
| isotonic | +0.031 | 0.063 | 0.05 |

Alerts: 876 (0.438 of rows), precision 0.363, recall 0.466, F1 0.408, TP 318 / FP 558 / FN 364 / TN 762, mean lead 1.88 sessions, median max up / down after an alert 0.055 / -0.053.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.224 | 1.07 | 0.213 | 0.274 | random_forest (35 f.) | platt | 1.5 |
| 2017 | 251 | 43 | 0.171 | 0.201 | 1.17 | 0.175 | 0.252 | random_forest (21 f.) | none | 1.5 |
| 2018 | 251 | 71 | 0.283 | 0.251 | 0.89 | 0.258 | 0.281 | logreg (47 f.) | none | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.358 | 0.99 | 0.342 | 0.319 | logreg (10 f.) | none | 1.5 |
| 2020 | 253 | 112 | 0.443 | 0.527 | 1.19 | 0.419 | 0.462 | lightgbm (5 f.) | none | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.374 | 0.95 | 0.379 | 0.362 | lightgbm (10 f.) | platt | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.492 | 1.06 | 0.467 | 0.474 | lightgbm (53 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.426 | 1.05 | 0.416 | 0.450 | lightgbm (47 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.460 | 1.08 |
| low_vol | 736 | 192 | 0.261 | 0.370 | 1.42 |
| mid_vol | 612 | 211 | 0.345 | 0.441 | 1.28 |
| downtrend | 620 | 296 | 0.477 | 0.524 | 1.10 |
| uptrend | 1382 | 386 | 0.279 | 0.340 | 1.22 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.391, permuted mean 0.315, 95th pct 0.375, p = 0.0196.
- Random feature subsets of the same size (20): real 0.391, random 90th pct 0.402, share at or above real 0.35.
- VIX: PR-AUC as is 0.391, lagged one session 0.395 (Δ CI 0.001 .. 0.010), removed 0.392 (Δ CI -0.003 .. 0.005); share of lift above 1 lost without VIX -0.01.

### `proc_T3` — barrier_fixed__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 601, prevalence 0.300.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.337 | 0.304 .. 0.383 | 0.561 | +0.004 | 0.086 | 0.34 | -0.49 |
| model_raw | 0.334 | 0.296 .. 0.378 | 0.528 | -0.029 | 0.089 | 0.12 | -0.71 |
| naive | 0.368 | 0.327 .. 0.420 | 0.596 | +0.000 | 0.113 | 2.06 | 1.76 |
| rule_vol | 0.347 | 0.313 .. 0.396 | 0.568 | +0.008 | 0.086 | 1.09 | 0.48 |
| logreg_all | 0.281 | 0.249 .. 0.321 | 0.486 | -0.137 | 0.160 | -0.07 | -0.93 |
| random_forest | 0.308 | 0.276 .. 0.348 | 0.516 | -0.001 | 0.074 | 0.15 | -0.69 |

Differences (model = calibrated output): model-naive: -0.063 .. -0.002 (p 0.9625); model-random_forest: 0.006 .. 0.057 (p 0.0160); model-rule_vol: -0.040 .. 0.016 (p 0.7580). Brier skill 90% CI -0.017 .. 0.031.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.029 | 0.089 | 0.12 |
| platt | +0.019 | 0.084 | 0.57 |
| isotonic | -0.017 | 0.111 | 0.23 |

Alerts: 969 (0.484 of rows), precision 0.294, recall 0.474, F1 0.363, TP 285 / FP 684 / FN 316 / TN 717, mean lead 1.90 sessions, median max up / down after an alert 0.055 / -0.046.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 41 | 0.163 | 0.121 | 0.74 | 0.178 | 0.157 | lightgbm (24 f.) | platt | 1.5 |
| 2017 | 251 | 32 | 0.127 | 0.187 | 1.46 | 0.150 | 0.169 | lightgbm (14 f.) | none | 1.5 |
| 2018 | 251 | 82 | 0.327 | 0.355 | 1.09 | 0.314 | 0.327 | xgboost (35 f.) | platt | 1.5 |
| 2019 | 252 | 59 | 0.234 | 0.282 | 1.20 | 0.246 | 0.258 | lightgbm (35 f.) | none | 1.5 |
| 2020 | 253 | 84 | 0.332 | 0.311 | 0.94 | 0.327 | 0.316 | xgboost (40 f.) | platt | 1.5 |
| 2021 | 252 | 84 | 0.333 | 0.355 | 1.06 | 0.323 | 0.359 | lightgbm (29 f.) | isotonic | 1.5 |
| 2022 | 251 | 148 | 0.590 | 0.645 | 1.09 | 0.565 | 0.578 | xgboost (24 f.) | platt | 1.5 |
| 2023 | 240 | 71 | 0.296 | 0.345 | 1.16 | 0.312 | 0.346 | xgboost (21 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 260 | 0.398 | 0.430 | 1.08 |
| low_vol | 736 | 179 | 0.243 | 0.315 | 1.29 |
| mid_vol | 612 | 162 | 0.265 | 0.317 | 1.20 |
| downtrend | 620 | 251 | 0.405 | 0.427 | 1.05 |
| uptrend | 1382 | 350 | 0.253 | 0.314 | 1.24 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.334, permuted mean 0.288, 95th pct 0.344, p = 0.1373.
- Random feature subsets of the same size (20): real 0.334, random 90th pct 0.337, share at or above real 0.15.
- VIX: not used by this result.

### `proc_T4` — barrier_fixed__h3__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 1214, prevalence 0.606.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.690 | 0.651 .. 0.738 | 0.617 | +0.061 | 0.113 | 0.12 | 0.39 |
| model_raw | 0.659 | 0.621 .. 0.705 | 0.563 | +0.007 | 0.123 | 0.36 | 0.44 |
| naive | 0.712 | 0.669 .. 0.761 | 0.648 | +0.000 | 0.206 | 3.31 | 1.22 |
| rule_vol | 0.689 | 0.647 .. 0.734 | 0.612 | +0.026 | 0.150 | 1.34 | 0.66 |
| logreg_all | 0.591 | 0.550 .. 0.636 | 0.487 | -0.120 | 0.213 | -0.03 | 0.44 |

Differences (model = calibrated output): model-logreg_all: 0.064 .. 0.141 (p 0.0000); model-naive: -0.040 .. -0.003 (p 0.9735); model-rule_vol: -0.018 .. 0.022 (p 0.4430). Brier skill 90% CI 0.021 .. 0.110.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.007 | 0.123 | 0.36 |
| platt | +0.091 | 0.136 | 0.74 |
| isotonic | +0.070 | 0.124 | 0.11 |

Alerts: 1760 (0.879 of rows), precision 0.609, recall 0.883, F1 0.721, TP 1072 / FP 688 / FN 142 / TN 100, mean lead 1.80 sessions, median max up / down after an alert 0.054 / -0.047.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 94 | 0.373 | 0.293 | 0.79 | 0.344 | 0.354 | random_forest (10 f.) | platt | 1.5 |
| 2017 | 251 | 73 | 0.291 | 0.334 | 1.15 | 0.283 | 0.394 | lightgbm (41 f.) | none | 1.5 |
| 2018 | 251 | 146 | 0.582 | 0.575 | 0.99 | 0.582 | 0.557 | xgboost (40 f.) | none | 1.5 |
| 2019 | 252 | 150 | 0.595 | 0.544 | 0.91 | 0.624 | 0.515 | xgboost (25 f.) | none | 1.5 |
| 2020 | 253 | 180 | 0.711 | 0.700 | 0.98 | 0.672 | 0.696 | logreg (35 f.) | none | 1.5 |
| 2021 | 252 | 175 | 0.694 | 0.709 | 1.02 | 0.668 | 0.658 | lightgbm (45 f.) | isotonic | 0.5 |
| 2022 | 251 | 235 | 0.936 | 0.929 | 0.99 | 0.922 | 0.915 | lightgbm (42 f.) | platt | 1.5 |
| 2023 | 240 | 161 | 0.671 | 0.679 | 1.01 | 0.694 | 0.717 | lightgbm (41 f.) | isotonic | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 494 | 0.755 | 0.828 | 1.10 |
| low_vol | 736 | 362 | 0.492 | 0.636 | 1.29 |
| mid_vol | 612 | 358 | 0.585 | 0.683 | 1.17 |
| downtrend | 620 | 500 | 0.806 | 0.853 | 1.06 |
| uptrend | 1382 | 714 | 0.517 | 0.615 | 1.19 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.659, permuted mean 0.584, 95th pct 0.690, p = 0.1765.
- Random feature subsets of the same size (20): real 0.659, random 90th pct 0.696, share at or above real 0.85.
- VIX: PR-AUC as is 0.659, lagged one session 0.663 (Δ CI -0.001 .. 0.008), removed 0.663 (Δ CI -0.002 .. 0.010); share of lift above 1 lost without VIX -0.08.

### `proc_T5` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.053 | 0.041 .. 0.067 | 0.490 | -0.040 | 0.020 | 0.03 | -2.77 |
| model_raw | 0.050 | 0.039 .. 0.063 | 0.478 | -0.052 | 0.031 | -0.06 | -3.06 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.049 | 0.035 .. 0.061 | 0.463 | -0.003 | 0.019 | -1.16 | -6.20 |
| logreg_all | 0.053 | 0.039 .. 0.078 | 0.465 | -0.091 | 0.040 | -0.04 | -2.99 |
| lightgbm | 0.056 | 0.043 .. 0.071 | 0.504 | -0.038 | 0.038 | 0.01 | -2.83 |

Differences (model = calibrated output): model-lightgbm: -0.013 .. 0.007 (p 0.7005); model-naive: -0.004 .. 0.017 (p 0.1415); model-rule_vol: -0.004 .. 0.016 (p 0.1650). Brier skill 90% CI -0.084 .. -0.009.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.052 | 0.031 | -0.06 |
| platt | -0.009 | 0.021 | -0.37 |
| isotonic | -0.057 | 0.033 | 0.02 |

Alerts: 273 (0.136 of rows), precision 0.051, recall 0.130, F1 0.073, TP 14 / FP 259 / FN 94 / TN 1635, mean lead 2.43 sessions, median max up / down after an alert 0.050 / -0.040.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.050 | 1.14 | 0.036 | 0.051 | logreg (40 f.) | platt | 1.5 |
| 2017 | 251 | 14 | 0.056 | 0.058 | 1.03 | 0.049 | 0.041 | xgboost (21 f.) | none | 0.5 |
| 2018 | 251 | 9 | 0.036 | 0.036 | 0.99 | 0.040 | 0.038 | xgboost (32 f.) | platt | 0.75 |
| 2019 | 252 | 19 | 0.075 | 0.148 | 1.96 | 0.066 | 0.120 | lightgbm (48 f.) | none | 1.5 |
| 2020 | 253 | 9 | 0.036 | 0.059 | 1.66 | 0.041 | 0.078 | lightgbm (45 f.) | none | 1.0 |
| 2021 | 252 | 16 | 0.063 | 0.098 | 1.54 | 0.075 | 0.107 | lightgbm (39 f.) | platt | 0.5 |
| 2022 | 251 | 9 | 0.036 | 0.045 | 1.26 | 0.039 | 0.057 | xgboost (55 f.) | isotonic | 0.5 |
| 2023 | 240 | 21 | 0.087 | 0.064 | 0.73 | 0.082 | 0.074 | lightgbm (45 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.025 | 1.78 |
| low_vol | 736 | 69 | 0.094 | 0.082 | 0.87 |
| mid_vol | 612 | 30 | 0.049 | 0.062 | 1.26 |
| downtrend | 620 | 31 | 0.050 | 0.053 | 1.05 |
| uptrend | 1382 | 77 | 0.056 | 0.055 | 0.99 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.050, permuted mean 0.058, 95th pct 0.076, p = 0.8039.
- Random feature subsets of the same size (20): real 0.050, random 90th pct 0.052, share at or above real 0.45.
- VIX: PR-AUC as is 0.050, lagged one session 0.050 (Δ CI -0.005 .. 0.002), removed 0.051 (Δ CI -0.002 .. 0.004); share of lift above 1 lost without VIX n/a.

### `proc_T6` — barrier_vol__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 132, prevalence 0.066.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.082 | 0.061 .. 0.112 | 0.473 | -0.023 | 0.039 | -0.25 | -3.34 |
| model_raw | 0.079 | 0.058 .. 0.107 | 0.460 | -0.026 | 0.040 | -0.27 | -3.41 |
| naive | 0.065 | 0.049 .. 0.092 | 0.475 | +0.000 | 0.021 | -2.59 | -9.26 |
| rule_vol | 0.060 | 0.046 .. 0.076 | 0.442 | -0.004 | 0.030 | -1.73 | -7.05 |
| logreg_all | 0.063 | 0.050 .. 0.082 | 0.475 | -0.063 | 0.045 | -0.10 | -2.94 |
| random_forest | 0.061 | 0.048 .. 0.078 | 0.479 | -0.028 | 0.034 | -0.10 | -2.89 |

Differences (model = calibrated output): model-naive: -0.005 .. 0.043 (p 0.1080); model-random_forest: 0.000 .. 0.049 (p 0.0485); model-rule_vol: 0.002 .. 0.049 (p 0.0275). Brier skill 90% CI -0.038 .. -0.006.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.026 | 0.040 | -0.27 |
| platt | -0.022 | 0.028 | 0.11 |
| isotonic | -0.071 | 0.044 | 0.08 |

Alerts: 362 (0.181 of rows), precision 0.069, recall 0.189, F1 0.101, TP 25 / FP 337 / FN 107 / TN 1533, mean lead 2.32 sessions, median max up / down after an alert 0.059 / -0.051.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 19 | 0.075 | 0.084 | 1.11 | 0.100 | 0.079 | logreg (34 f.) | none | 1.0 |
| 2017 | 251 | 18 | 0.072 | 0.119 | 1.66 | 0.066 | 0.064 | logreg (41 f.) | none | 1.0 |
| 2018 | 251 | 28 | 0.112 | 0.089 | 0.80 | 0.091 | 0.086 | logreg (48 f.) | none | 1.5 |
| 2019 | 252 | 18 | 0.071 | 0.141 | 1.97 | 0.076 | 0.077 | xgboost (5 f.) | none | 1.5 |
| 2020 | 253 | 17 | 0.067 | 0.065 | 0.97 | 0.070 | 0.062 | random_forest (33 f.) | isotonic | 0.5 |
| 2021 | 252 | 20 | 0.079 | 0.134 | 1.68 | 0.068 | 0.098 | random_forest (23 f.) | none | 0.75 |
| 2022 | 251 | 10 | 0.040 | 0.050 | 1.25 | 0.043 | 0.062 | xgboost (10 f.) | none | 1.5 |
| 2023 | 240 | 2 | 0.008 | 0.030 | 3.59 | 0.007 | 0.020 | logreg (15 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 26 | 0.040 | 0.051 | 1.29 |
| low_vol | 736 | 65 | 0.088 | 0.108 | 1.22 |
| mid_vol | 612 | 41 | 0.067 | 0.103 | 1.54 |
| downtrend (too few events) | 620 | 29 | 0.047 | 0.080 | 1.71 |
| uptrend | 1382 | 103 | 0.075 | 0.090 | 1.21 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.079, permuted mean 0.070, 95th pct 0.091, p = 0.2745.
- Random feature subsets of the same size (20): real 0.079, random 90th pct 0.067, share at or above real 0.00.
- VIX: PR-AUC as is 0.079, lagged one session 0.074 (Δ CI -0.014 .. 0.001), removed 0.077 (Δ CI -0.016 .. 0.017); share of lift above 1 lost without VIX 0.11.

### `proc_T7` — barrier_vol__h3__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 239, prevalence 0.119.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.119 | 0.099 .. 0.145 | 0.499 | -0.010 | 0.028 | 0.04 | -1.91 |
| model_raw | 0.118 | 0.098 .. 0.144 | 0.503 | -0.025 | 0.041 | 0.04 | -1.92 |
| naive | 0.113 | 0.093 .. 0.134 | 0.478 | +0.000 | 0.019 | 0.81 | -0.41 |
| rule_vol | 0.107 | 0.087 .. 0.127 | 0.447 | -0.005 | 0.037 | -1.68 | -5.25 |
| logreg_all | 0.106 | 0.089 .. 0.126 | 0.451 | -0.090 | 0.068 | -0.24 | -2.53 |

Differences (model = calibrated output): model-logreg_all: -0.001 .. 0.032 (p 0.0695); model-naive: -0.011 .. 0.029 (p 0.2400); model-rule_vol: -0.004 .. 0.036 (p 0.1065). Brier skill 90% CI -0.019 .. 0.002.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.025 | 0.041 | 0.04 |
| platt | -0.005 | 0.027 | 0.17 |
| isotonic | -0.014 | 0.033 | 0.07 |

Alerts: 443 (0.221 of rows), precision 0.115, recall 0.213, F1 0.150, TP 51 / FP 392 / FN 188 / TN 1371, mean lead 2.41 sessions, median max up / down after an alert 0.054 / -0.042.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 29 | 0.115 | 0.112 | 0.97 | 0.100 | 0.090 | logreg (22 f.) | none | 1.5 |
| 2017 | 251 | 32 | 0.127 | 0.123 | 0.97 | 0.136 | 0.103 | xgboost (22 f.) | platt | 1.5 |
| 2018 | 251 | 37 | 0.147 | 0.154 | 1.05 | 0.129 | 0.127 | lightgbm (5 f.) | none | 1.5 |
| 2019 | 252 | 37 | 0.147 | 0.185 | 1.26 | 0.143 | 0.119 | lightgbm (5 f.) | none | 1.5 |
| 2020 | 253 | 26 | 0.103 | 0.164 | 1.60 | 0.110 | 0.119 | xgboost (22 f.) | platt | 1.5 |
| 2021 | 252 | 36 | 0.143 | 0.149 | 1.04 | 0.138 | 0.198 | random_forest (22 f.) | none | 1.5 |
| 2022 | 251 | 19 | 0.076 | 0.109 | 1.44 | 0.079 | 0.076 | logreg (12 f.) | none | 1.5 |
| 2023 | 240 | 23 | 0.096 | 0.080 | 0.83 | 0.088 | 0.140 | xgboost (19 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 35 | 0.054 | 0.068 | 1.28 |
| low_vol | 736 | 133 | 0.181 | 0.182 | 1.01 |
| mid_vol | 612 | 71 | 0.116 | 0.121 | 1.04 |
| downtrend | 620 | 60 | 0.097 | 0.099 | 1.03 |
| uptrend | 1382 | 179 | 0.130 | 0.130 | 1.00 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.118, permuted mean 0.122, 95th pct 0.143, p = 0.6275.
- Random feature subsets of the same size (20): real 0.118, random 90th pct 0.115, share at or above real 0.05.
- VIX: PR-AUC as is 0.118, lagged one session 0.117 (Δ CI -0.003 .. -0.000), removed 0.117 (Δ CI -0.003 .. 0.001); share of lift above 1 lost without VIX n/a.

### `proc_T8` — close_fixed__h1__any

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 635, prevalence 0.317.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.353 | 0.324 .. 0.392 | 0.582 | +0.026 | 0.089 | 0.52 | -0.24 |
| model_raw | 0.305 | 0.274 .. 0.341 | 0.509 | -0.075 | 0.151 | 0.07 | -0.67 |
| naive | 0.383 | 0.348 .. 0.427 | 0.596 | +0.000 | 0.123 | 2.11 | 1.88 |
| rule_vol | 0.358 | 0.326 .. 0.397 | 0.568 | +0.010 | 0.087 | 1.07 | 0.53 |
| logreg_all | 0.290 | 0.263 .. 0.326 | 0.469 | -0.143 | 0.160 | -0.12 | -0.89 |

Differences (model = calibrated output): model-logreg_all: 0.038 .. 0.093 (p 0.0000); model-naive: -0.047 .. -0.014 (p 0.9975); model-rule_vol: -0.019 .. 0.012 (p 0.6690). Brier skill 90% CI 0.004 .. 0.051.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.075 | 0.151 | 0.07 |
| platt | +0.029 | 0.092 | 0.57 |
| isotonic | -0.008 | 0.118 | 0.07 |

Alerts: 1072 (0.535 of rows), precision 0.338, recall 0.570, F1 0.424, TP 362 / FP 710 / FN 273 / TN 657, mean lead 1.00 sessions, median max up / down after an alert 0.028 / -0.027.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 46 | 0.183 | 0.213 | 1.17 | 0.165 | 0.194 | xgboost (53 f.) | platt | 1.5 |
| 2017 | 251 | 30 | 0.120 | 0.154 | 1.29 | 0.119 | 0.206 | xgboost (56 f.) | platt | 1.0 |
| 2018 | 251 | 68 | 0.271 | 0.275 | 1.01 | 0.255 | 0.261 | xgboost (62 f.) | platt | 1.5 |
| 2019 | 252 | 75 | 0.298 | 0.288 | 0.97 | 0.331 | 0.253 | xgboost (53 f.) | none | 1.5 |
| 2020 | 253 | 111 | 0.439 | 0.467 | 1.07 | 0.488 | 0.392 | lightgbm (53 f.) | platt | 1.5 |
| 2021 | 252 | 85 | 0.337 | 0.294 | 0.87 | 0.317 | 0.324 | xgboost (38 f.) | platt | 1.5 |
| 2022 | 251 | 140 | 0.558 | 0.516 | 0.93 | 0.579 | 0.498 | xgboost (33 f.) | platt | 1.5 |
| 2023 | 240 | 80 | 0.333 | 0.300 | 0.90 | 0.327 | 0.367 | lightgbm (10 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 288 | 0.440 | 0.518 | 1.18 |
| low_vol | 736 | 172 | 0.234 | 0.290 | 1.24 |
| mid_vol | 612 | 175 | 0.286 | 0.340 | 1.19 |
| downtrend | 620 | 272 | 0.439 | 0.459 | 1.05 |
| uptrend | 1382 | 363 | 0.263 | 0.303 | 1.15 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.305, permuted mean 0.298, 95th pct 0.366, p = 0.5098.
- Random feature subsets of the same size (20): real 0.305, random 90th pct 0.335, share at or above real 1.00.
- VIX: PR-AUC as is 0.305, lagged one session 0.302 (Δ CI -0.009 .. 0.004), removed 0.303 (Δ CI -0.011 .. 0.005); share of lift above 1 lost without VIX n/a.

### `agent_critic-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.050 | 0.038 .. 0.063 | 0.480 | -0.040 | 0.019 | -0.37 | -3.95 |
| model_raw | 0.055 | 0.041 .. 0.075 | 0.489 | -0.038 | 0.016 | -0.38 | -3.97 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.049 | 0.035 .. 0.061 | 0.463 | -0.003 | 0.019 | -1.16 | -6.20 |
| logreg_all | 0.053 | 0.039 .. 0.078 | 0.465 | -0.091 | 0.040 | -0.04 | -2.99 |
| lightgbm | 0.056 | 0.043 .. 0.071 | 0.504 | -0.038 | 0.038 | 0.01 | -2.83 |

Differences (model = calibrated output): model-lightgbm: -0.018 .. 0.004 (p 0.8455); model-naive: -0.008 .. 0.013 (p 0.3100); model-rule_vol: -0.009 .. 0.013 (p 0.3425). Brier skill 90% CI -0.115 .. -0.003.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.038 | 0.016 | -0.38 |
| platt | -0.003 | 0.019 | -0.24 |
| isotonic | -0.025 | 0.020 | 0.00 |

Alerts: 165 (0.082 of rows), precision 0.067, recall 0.102, F1 0.081, TP 11 / FP 154 / FN 97 / TN 1740, mean lead 2.55 sessions, median max up / down after an alert 0.052 / -0.043.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.044 | 1.01 | 0.036 | 0.051 | logreg (8 f.) | platt | 0.75 |
| 2017 | 251 | 14 | 0.056 | 0.058 | 1.05 | 0.049 | 0.041 | logreg (8 f.) | platt | 0.75 |
| 2018 | 251 | 9 | 0.036 | 0.071 | 1.98 | 0.040 | 0.038 | logreg (8 f.) | none | 1.0 |
| 2019 | 252 | 19 | 0.075 | 0.070 | 0.92 | 0.066 | 0.120 | logreg (8 f.) | none | 0.75 |
| 2020 | 253 | 9 | 0.036 | 0.050 | 1.40 | 0.041 | 0.078 | logreg (8 f.) | none | 1.5 |
| 2021 | 252 | 16 | 0.063 | 0.205 | 3.23 | 0.075 | 0.107 | logreg (8 f.) | platt | 1.5 |
| 2022 | 251 | 9 | 0.036 | 0.031 | 0.86 | 0.039 | 0.057 | logreg (8 f.) | platt | 1.5 |
| 2023 | 240 | 21 | 0.087 | 0.335 | 3.82 | 0.082 | 0.074 | logreg (8 f.) | platt | 0.75 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.019 | 1.42 |
| low_vol | 736 | 69 | 0.094 | 0.129 | 1.38 |
| mid_vol | 612 | 30 | 0.049 | 0.045 | 0.92 |
| downtrend | 620 | 31 | 0.050 | 0.040 | 0.81 |
| uptrend | 1382 | 77 | 0.056 | 0.058 | 1.05 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.055, permuted mean 0.056, 95th pct 0.069, p = 0.5098.
- Random feature subsets of the same size (20): real 0.055, random 90th pct 0.056, share at or above real 0.25.
- VIX: PR-AUC as is 0.055, lagged one session 0.054 (Δ CI -0.004 .. 0.001), removed 0.056 (Δ CI -0.006 .. 0.006); share of lift above 1 lost without VIX -1.03.

### `agent_critic-2` — close_fixed__h1__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 353, prevalence 0.176.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.198 | 0.181 .. 0.223 | 0.567 | +0.007 | 0.055 | 0.42 | -0.81 |
| model_raw | 0.196 | 0.174 .. 0.221 | 0.548 | -0.004 | 0.052 | 0.29 | -1.00 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.195 | 0.174 .. 0.216 | 0.548 | +0.003 | 0.051 | 0.63 | -0.31 |
| logreg_all | 0.177 | 0.158 .. 0.202 | 0.508 | -0.106 | 0.098 | 0.03 | -1.49 |

Differences (model = calibrated output): model-logreg_all: 0.009 .. 0.037 (p 0.0055); model-naive: -0.019 .. 0.008 (p 0.7890); model-rule_vol: -0.006 .. 0.020 (p 0.2185). Brier skill 90% CI -0.009 .. 0.021.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.004 | 0.052 | 0.29 |
| platt | +0.012 | 0.057 | 0.50 |
| isotonic | +0.014 | 0.050 | 0.47 |

Alerts: 593 (0.296 of rows), precision 0.192, recall 0.323, F1 0.241, TP 114 / FP 479 / FN 239 / TN 1170, mean lead 1.00 sessions, median max up / down after an alert 0.027 / -0.024.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.089 | 0.87 | 0.097 | 0.129 | logreg (70 f.) | platt | 1.5 |
| 2017 | 251 | 17 | 0.068 | 0.119 | 1.76 | 0.077 | 0.174 | logreg (70 f.) | none | 0.75 |
| 2018 | 251 | 34 | 0.135 | 0.210 | 1.55 | 0.119 | 0.128 | logreg (70 f.) | platt | 1.5 |
| 2019 | 252 | 48 | 0.190 | 0.181 | 0.95 | 0.192 | 0.194 | logreg (70 f.) | none | 1.5 |
| 2020 | 253 | 66 | 0.261 | 0.244 | 0.94 | 0.252 | 0.255 | logreg (70 f.) | none | 1.5 |
| 2021 | 252 | 50 | 0.198 | 0.178 | 0.90 | 0.193 | 0.180 | logreg (70 f.) | isotonic | 0.75 |
| 2022 | 251 | 66 | 0.263 | 0.279 | 1.06 | 0.250 | 0.262 | logreg (70 f.) | platt | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.185 | 0.96 | 0.194 | 0.244 | logreg (70 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.251 | 1.09 |
| low_vol | 736 | 101 | 0.137 | 0.170 | 1.24 |
| mid_vol | 612 | 102 | 0.167 | 0.218 | 1.31 |
| downtrend | 620 | 150 | 0.242 | 0.290 | 1.20 |
| uptrend | 1382 | 203 | 0.147 | 0.171 | 1.16 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.196, permuted mean 0.162, 95th pct 0.210, p = 0.1176.
- Random feature subsets of the same size (20): real 0.196, random 90th pct 0.199, share at or above real 1.00.
- VIX: not used by this result.

### `agent_quant-1` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.411 | 0.370 .. 0.452 | 0.595 | +0.034 | 0.071 | 0.61 | -0.05 |
| model_raw | 0.392 | 0.355 .. 0.429 | 0.565 | +0.005 | 0.092 | 0.38 | -0.24 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.385 | 0.344 .. 0.421 | 0.559 | +0.006 | 0.094 | 0.74 | 0.17 |
| logreg_all | 0.347 | 0.315 .. 0.380 | 0.509 | -0.084 | 0.138 | 0.06 | -0.61 |

Differences (model = calibrated output): model-logreg_all: 0.027 .. 0.101 (p 0.0005); model-naive: -0.004 .. 0.021 (p 0.1410); model-rule_vol: 0.012 .. 0.047 (p 0.0030). Brier skill 90% CI 0.015 .. 0.052.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.005 | 0.092 | 0.38 |
| platt | +0.038 | 0.071 | 0.67 |
| isotonic | +0.036 | 0.070 | 0.48 |

Alerts: 870 (0.435 of rows), precision 0.368, recall 0.469, F1 0.412, TP 320 / FP 550 / FN 362 / TN 770, mean lead 1.86 sessions, median max up / down after an alert 0.057 / -0.050.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.169 | 0.80 | 0.213 | 0.274 | lightgbm (74 f.) | platt | 1.0 |
| 2017 | 251 | 43 | 0.171 | 0.165 | 0.96 | 0.175 | 0.252 | lightgbm (74 f.) | none | 1.5 |
| 2018 | 251 | 71 | 0.283 | 0.296 | 1.05 | 0.258 | 0.281 | lightgbm (74 f.) | platt | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.357 | 0.99 | 0.342 | 0.319 | lightgbm (74 f.) | platt | 1.5 |
| 2020 | 253 | 112 | 0.443 | 0.450 | 1.02 | 0.419 | 0.462 | lightgbm (74 f.) | platt | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.399 | 1.01 | 0.379 | 0.362 | lightgbm (74 f.) | platt | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.497 | 1.08 | 0.467 | 0.474 | lightgbm (74 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.470 | 1.16 | 0.416 | 0.450 | lightgbm (74 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.464 | 1.09 |
| low_vol | 736 | 192 | 0.261 | 0.399 | 1.53 |
| mid_vol | 612 | 211 | 0.345 | 0.434 | 1.26 |
| downtrend | 620 | 296 | 0.477 | 0.556 | 1.16 |
| uptrend | 1382 | 386 | 0.279 | 0.341 | 1.22 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.392, permuted mean 0.326, 95th pct 0.384, p = 0.0392.
- VIX: PR-AUC as is 0.392, lagged one session 0.394 (Δ CI -0.005 .. 0.008), removed 0.388 (Δ CI -0.010 .. 0.003); share of lift above 1 lost without VIX 0.08.

### `agent_quant-2` — close_fixed__h1__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 353, prevalence 0.176.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.206 | 0.185 .. 0.230 | 0.575 | +0.015 | 0.044 | 0.52 | -0.60 |
| model_raw | 0.203 | 0.181 .. 0.229 | 0.561 | +0.002 | 0.048 | 0.51 | -0.55 |
| naive | 0.207 | 0.186 .. 0.229 | 0.571 | +0.000 | 0.068 | 1.72 | 1.92 |
| rule_vol | 0.195 | 0.174 .. 0.216 | 0.548 | +0.003 | 0.051 | 0.63 | -0.31 |
| logreg_all | 0.177 | 0.158 .. 0.202 | 0.508 | -0.106 | 0.098 | 0.03 | -1.49 |

Differences (model = calibrated output): model-logreg_all: 0.011 .. 0.047 (p 0.0030); model-naive: -0.012 .. 0.013 (p 0.5420); model-rule_vol: -0.001 .. 0.028 (p 0.0615). Brier skill 90% CI 0.002 .. 0.026.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.002 | 0.048 | 0.51 |
| platt | +0.017 | 0.051 | 0.60 |
| isotonic | +0.016 | 0.047 | 0.41 |

Alerts: 519 (0.259 of rows), precision 0.181, recall 0.266, F1 0.216, TP 94 / FP 425 / FN 259 / TN 1224, mean lead 1.00 sessions, median max up / down after an alert 0.025 / -0.023.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 26 | 0.103 | 0.103 | 1.00 | 0.097 | 0.129 | logreg (12 f.) | platt | 1.5 |
| 2017 | 251 | 17 | 0.068 | 0.083 | 1.22 | 0.077 | 0.174 | logreg (12 f.) | none | 1.5 |
| 2018 | 251 | 34 | 0.135 | 0.131 | 0.97 | 0.119 | 0.128 | logreg (12 f.) | none | 1.5 |
| 2019 | 252 | 48 | 0.190 | 0.191 | 1.00 | 0.192 | 0.194 | logreg (12 f.) | none | 0.75 |
| 2020 | 253 | 66 | 0.261 | 0.263 | 1.01 | 0.252 | 0.255 | logreg (12 f.) | none | 1.0 |
| 2021 | 252 | 50 | 0.198 | 0.166 | 0.83 | 0.193 | 0.180 | logreg (12 f.) | platt | 1.5 |
| 2022 | 251 | 66 | 0.263 | 0.279 | 1.06 | 0.250 | 0.262 | logreg (12 f.) | platt | 1.5 |
| 2023 | 240 | 46 | 0.192 | 0.164 | 0.86 | 0.194 | 0.244 | logreg (12 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 150 | 0.229 | 0.250 | 1.09 |
| low_vol | 736 | 101 | 0.137 | 0.169 | 1.23 |
| mid_vol | 612 | 102 | 0.167 | 0.251 | 1.51 |
| downtrend | 620 | 150 | 0.242 | 0.272 | 1.12 |
| uptrend | 1382 | 203 | 0.147 | 0.176 | 1.20 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.203, permuted mean 0.164, 95th pct 0.198, p = 0.0588.
- Random feature subsets of the same size (20): real 0.203, random 90th pct 0.214, share at or above real 0.55.
- VIX: PR-AUC as is 0.203, lagged one session 0.203 (Δ CI -0.001 .. 0.001), removed 0.203 (Δ CI -0.003 .. 0.003); share of lift above 1 lost without VIX -0.01.

### `agent_regime-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.055 | 0.041 .. 0.079 | 0.497 | -0.004 | 0.021 | 0.13 | -2.49 |
| model_raw | 0.061 | 0.045 .. 0.082 | 0.506 | -0.011 | 0.023 | 0.12 | -2.50 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.049 | 0.035 .. 0.061 | 0.463 | -0.003 | 0.019 | -1.16 | -6.20 |
| logreg_all | 0.053 | 0.039 .. 0.078 | 0.465 | -0.091 | 0.040 | -0.04 | -2.99 |
| lightgbm | 0.056 | 0.043 .. 0.071 | 0.504 | -0.038 | 0.038 | 0.01 | -2.83 |

Differences (model = calibrated output): model-lightgbm: -0.015 .. 0.021 (p 0.5095); model-naive: -0.004 .. 0.030 (p 0.1305); model-rule_vol: -0.002 .. 0.027 (p 0.1015). Brier skill 90% CI -0.010 .. 0.004.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.011 | 0.023 | 0.12 |
| platt | -0.004 | 0.022 | -0.16 |
| isotonic | -0.006 | 0.020 | 0.09 |

Alerts: 233 (0.116 of rows), precision 0.034, recall 0.074, F1 0.047, TP 8 / FP 225 / FN 100 / TN 1669, mean lead 2.38 sessions, median max up / down after an alert 0.060 / -0.056.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.035 | 0.81 | 0.036 | 0.051 | lightgbm (15 f.) | platt | 0.75 |
| 2017 | 251 | 14 | 0.056 | 0.067 | 1.19 | 0.049 | 0.041 | lightgbm (15 f.) | platt | 1.0 |
| 2018 | 251 | 9 | 0.036 | 0.053 | 1.48 | 0.040 | 0.038 | lightgbm (15 f.) | platt | 1.5 |
| 2019 | 252 | 19 | 0.075 | 0.070 | 0.93 | 0.066 | 0.120 | lightgbm (15 f.) | platt | 1.5 |
| 2020 | 253 | 9 | 0.036 | 0.059 | 1.66 | 0.041 | 0.078 | lightgbm (15 f.) | platt | 1.5 |
| 2021 | 252 | 16 | 0.063 | 0.049 | 0.78 | 0.075 | 0.107 | lightgbm (15 f.) | platt | 1.5 |
| 2022 | 251 | 9 | 0.036 | 0.076 | 2.12 | 0.039 | 0.057 | lightgbm (15 f.) | none | 1.5 |
| 2023 | 240 | 21 | 0.087 | 0.098 | 1.12 | 0.082 | 0.074 | lightgbm (15 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.013 | 0.92 |
| low_vol | 736 | 69 | 0.094 | 0.086 | 0.92 |
| mid_vol | 612 | 30 | 0.049 | 0.076 | 1.55 |
| downtrend | 620 | 31 | 0.050 | 0.064 | 1.29 |
| uptrend | 1382 | 77 | 0.056 | 0.051 | 0.92 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.061, permuted mean 0.059, 95th pct 0.073, p = 0.3922.
- Random feature subsets of the same size (20): real 0.061, random 90th pct 0.066, share at or above real 0.25.
- VIX: PR-AUC as is 0.061, lagged one session 0.053 (Δ CI -0.019 .. 0.000), removed 0.053 (Δ CI -0.019 .. 0.002); share of lift above 1 lost without VIX 1.16.

### `agent_regime-2` — barrier_fixed__h3__down

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 601, prevalence 0.300.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.374 | 0.338 .. 0.426 | 0.633 | +0.021 | 0.100 | 0.75 | 0.10 |
| model_raw | 0.316 | 0.283 .. 0.364 | 0.522 | -0.013 | 0.082 | 0.19 | -0.60 |
| naive | 0.368 | 0.327 .. 0.420 | 0.596 | +0.000 | 0.113 | 2.06 | 1.76 |
| rule_vol | 0.347 | 0.313 .. 0.396 | 0.568 | +0.008 | 0.086 | 1.09 | 0.48 |
| logreg_all | 0.281 | 0.249 .. 0.321 | 0.486 | -0.137 | 0.160 | -0.07 | -0.93 |
| random_forest | 0.308 | 0.276 .. 0.348 | 0.516 | -0.001 | 0.074 | 0.15 | -0.69 |

Differences (model = calibrated output): model-naive: -0.011 .. 0.027 (p 0.2790); model-random_forest: 0.029 .. 0.111 (p 0.0005); model-rule_vol: 0.004 .. 0.052 (p 0.0265). Brier skill 90% CI 0.006 .. 0.040.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.013 | 0.082 | 0.19 |
| platt | +0.020 | 0.101 | 0.74 |
| isotonic | +0.028 | 0.087 | 0.70 |

Alerts: 394 (0.197 of rows), precision 0.414, recall 0.271, F1 0.328, TP 163 / FP 231 / FN 438 / TN 1170, mean lead 1.72 sessions, median max up / down after an alert 0.061 / -0.063.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | random_forest | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 41 | 0.163 | 0.238 | 1.46 | 0.178 | 0.157 | logreg (7 f.) | platt | 1.5 |
| 2017 | 251 | 32 | 0.127 | 0.119 | 0.94 | 0.150 | 0.169 | logreg (7 f.) | platt | 1.5 |
| 2018 | 251 | 82 | 0.327 | 0.529 | 1.62 | 0.314 | 0.327 | logreg (7 f.) | platt | 1.5 |
| 2019 | 252 | 59 | 0.234 | 0.246 | 1.05 | 0.246 | 0.258 | logreg (7 f.) | none | 1.5 |
| 2020 | 253 | 84 | 0.332 | 0.327 | 0.98 | 0.327 | 0.316 | logreg (7 f.) | platt | 1.5 |
| 2021 | 252 | 84 | 0.333 | 0.389 | 1.17 | 0.323 | 0.359 | logreg (7 f.) | platt | 1.5 |
| 2022 | 251 | 148 | 0.590 | 0.611 | 1.04 | 0.565 | 0.578 | logreg (7 f.) | platt | 1.5 |
| 2023 | 240 | 71 | 0.296 | 0.311 | 1.05 | 0.312 | 0.346 | logreg (7 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 260 | 0.398 | 0.553 | 1.39 |
| low_vol | 736 | 179 | 0.243 | 0.321 | 1.32 |
| mid_vol | 612 | 162 | 0.265 | 0.341 | 1.29 |
| downtrend | 620 | 251 | 0.405 | 0.441 | 1.09 |
| uptrend | 1382 | 350 | 0.253 | 0.326 | 1.29 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.316, permuted mean 0.305, 95th pct 0.369, p = 0.4706.
- Random feature subsets of the same size (20): real 0.316, random 90th pct 0.353, share at or above real 0.75.
- VIX: PR-AUC as is 0.316, lagged one session 0.322 (Δ CI -0.002 .. 0.012), removed 0.310 (Δ CI -0.020 .. 0.006); share of lift above 1 lost without VIX 0.41.

### `agent_technical-1` — barrier_vol__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 108, prevalence 0.054.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.053 | 0.043 .. 0.069 | 0.511 | -0.013 | 0.023 | 0.12 | -2.49 |
| model_raw | 0.054 | 0.043 .. 0.070 | 0.509 | -0.018 | 0.025 | 0.03 | -2.75 |
| naive | 0.046 | 0.035 .. 0.059 | 0.424 | +0.000 | 0.017 | 0.88 | -0.30 |
| rule_vol | 0.049 | 0.035 .. 0.061 | 0.463 | -0.003 | 0.019 | -1.16 | -6.20 |
| logreg_all | 0.053 | 0.039 .. 0.078 | 0.465 | -0.091 | 0.040 | -0.04 | -2.99 |
| lightgbm | 0.056 | 0.043 .. 0.071 | 0.504 | -0.038 | 0.038 | 0.01 | -2.83 |

Differences (model = calibrated output): model-lightgbm: -0.011 .. 0.008 (p 0.5700); model-naive: -0.003 .. 0.019 (p 0.1005); model-rule_vol: -0.001 .. 0.017 (p 0.0615). Brier skill 90% CI -0.019 .. -0.003.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | -0.018 | 0.025 | 0.03 |
| platt | -0.010 | 0.024 | -0.28 |
| isotonic | -0.016 | 0.019 | -0.04 |

Alerts: 328 (0.164 of rows), precision 0.027, recall 0.083, F1 0.041, TP 9 / FP 319 / FN 99 / TN 1575, mean lead 2.67 sessions, median max up / down after an alert 0.050 / -0.050.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | lightgbm | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 11 | 0.044 | 0.037 | 0.84 | 0.036 | 0.051 | lightgbm (27 f.) | platt | 0.5 |
| 2017 | 251 | 14 | 0.056 | 0.093 | 1.66 | 0.049 | 0.041 | lightgbm (27 f.) | platt | 0.5 |
| 2018 | 251 | 9 | 0.036 | 0.032 | 0.90 | 0.040 | 0.038 | lightgbm (27 f.) | isotonic | 0.5 |
| 2019 | 252 | 19 | 0.075 | 0.068 | 0.90 | 0.066 | 0.120 | lightgbm (27 f.) | platt | 0.5 |
| 2020 | 253 | 9 | 0.036 | 0.033 | 0.94 | 0.041 | 0.078 | lightgbm (27 f.) | platt | 1.5 |
| 2021 | 252 | 16 | 0.063 | 0.146 | 2.30 | 0.075 | 0.107 | lightgbm (27 f.) | none | 1.5 |
| 2022 | 251 | 9 | 0.036 | 0.057 | 1.58 | 0.039 | 0.057 | lightgbm (27 f.) | none | 1.5 |
| 2023 | 240 | 21 | 0.087 | 0.063 | 0.72 | 0.082 | 0.074 | lightgbm (27 f.) | none | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol (too few events) | 654 | 9 | 0.014 | 0.018 | 1.32 |
| low_vol | 736 | 69 | 0.094 | 0.087 | 0.93 |
| mid_vol | 612 | 30 | 0.049 | 0.053 | 1.07 |
| downtrend | 620 | 31 | 0.050 | 0.057 | 1.14 |
| uptrend | 1382 | 77 | 0.056 | 0.054 | 0.97 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.054, permuted mean 0.058, 95th pct 0.074, p = 0.6471.
- Random feature subsets of the same size (20): real 0.054, random 90th pct 0.070, share at or above real 0.60.
- VIX: not used by this result.

### `agent_technical-3` — barrier_fixed__h3__up

Outer rows 2002 (2016-01-04 .. 2023-12-14), events 682, prevalence 0.341.

| model | PR-AUC | 90% CI | ROC-AUC | Brier skill | ECE | slope | intercept |
|---|---:|---|---:|---:|---:|---:|---:|
| model | 0.410 | 0.371 .. 0.450 | 0.590 | +0.032 | 0.060 | 0.54 | -0.14 |
| model_raw | 0.409 | 0.371 .. 0.447 | 0.587 | +0.019 | 0.086 | 0.65 | 0.04 |
| naive | 0.404 | 0.368 .. 0.439 | 0.602 | +0.000 | 0.117 | 2.29 | 2.03 |
| rule_vol | 0.385 | 0.344 .. 0.421 | 0.559 | +0.006 | 0.094 | 0.74 | 0.17 |
| logreg_all | 0.347 | 0.315 .. 0.380 | 0.509 | -0.084 | 0.138 | 0.06 | -0.61 |

Differences (model = calibrated output): model-logreg_all: 0.030 .. 0.098 (p 0.0000); model-naive: -0.009 .. 0.023 (p 0.2510); model-rule_vol: 0.009 .. 0.045 (p 0.0065). Brier skill 90% CI 0.011 .. 0.051.

Calibration methods on the same outer predictions (information; the procedure used the inner choice):

| method | Brier skill | ECE | slope |
|---|---:|---:|---:|
| none | +0.019 | 0.086 | 0.65 |
| platt | +0.041 | 0.063 | 0.67 |
| isotonic | +0.039 | 0.064 | 0.39 |

Alerts: 1254 (0.626 of rows), precision 0.374, recall 0.688, F1 0.485, TP 469 / FP 785 / FN 213 / TN 535, mean lead 1.86 sessions, median max up / down after an alert 0.057 / -0.052.

| year | rows | events | prevalence | PR-AUC | lift | rule_vol | logreg_all | chosen | calib. | k |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 2016 | 252 | 53 | 0.210 | 0.169 | 0.80 | 0.213 | 0.274 | logreg (20 f.) | platt | 1.5 |
| 2017 | 251 | 43 | 0.171 | 0.232 | 1.35 | 0.175 | 0.252 | logreg (20 f.) | none | 1.5 |
| 2018 | 251 | 71 | 0.283 | 0.271 | 0.96 | 0.258 | 0.281 | logreg (20 f.) | none | 1.5 |
| 2019 | 252 | 91 | 0.361 | 0.349 | 0.97 | 0.342 | 0.319 | logreg (20 f.) | none | 1.5 |
| 2020 | 253 | 112 | 0.443 | 0.448 | 1.01 | 0.419 | 0.462 | logreg (20 f.) | none | 1.5 |
| 2021 | 252 | 99 | 0.393 | 0.410 | 1.04 | 0.379 | 0.362 | logreg (20 f.) | platt | 1.5 |
| 2022 | 251 | 116 | 0.462 | 0.469 | 1.02 | 0.467 | 0.474 | logreg (20 f.) | platt | 1.5 |
| 2023 | 240 | 97 | 0.404 | 0.543 | 1.34 | 0.416 | 0.450 | logreg (20 f.) | platt | 1.5 |

| regime | rows | events | prevalence | PR-AUC | lift |
|---|---:|---:|---:|---:|---:|
| high_vol | 654 | 279 | 0.427 | 0.459 | 1.08 |
| low_vol | 736 | 192 | 0.261 | 0.408 | 1.56 |
| mid_vol | 612 | 211 | 0.345 | 0.431 | 1.25 |
| downtrend | 620 | 296 | 0.477 | 0.525 | 1.10 |
| uptrend | 1382 | 386 | 0.279 | 0.359 | 1.28 |

- Label permutation (50 circular shifts, chosen specs fixed — selection not repeated, so not conservative): real raw PR-AUC 0.409, permuted mean 0.315, 95th pct 0.377, p = 0.0196.
- Random feature subsets of the same size (20): real 0.409, random 90th pct 0.400, share at or above real 0.05.
- VIX: PR-AUC as is 0.409, lagged one session 0.411 (Δ CI 0.000 .. 0.004), removed 0.408 (Δ CI -0.006 .. 0.006); share of lift above 1 lost without VIX 0.01.

