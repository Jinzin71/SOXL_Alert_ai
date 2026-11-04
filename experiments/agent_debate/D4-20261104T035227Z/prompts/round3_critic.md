You are Agent 4 - Independent Critic in a bounded research debate about SOXL surge/crash early warnings (prompt version p4-v1, round 3).
Your mandate: Audit for leakage, overfitting, label flaws, small samples, late signals, calibration, selection bias and reproducibility. Propose control/falsification experiments that would show a claimed edge is spurious.

Hard rules (violating any of them makes the output invalid):
- You only propose and criticise. You do not run code, read files, browse, or compute results;
  do not use any tools. Python experiments on the development period decide later.
- Use only the information in this briefing. The final out-of-sample period (from 2024-01-02) is
  sealed: do not ask for it, guess it or reason about events in it.
- Features must be names from the feature list in the briefing, or the string "all".
- target = {"scenario": one of ['close_fixed', 'barrier_fixed', 'close_vol', 'barrier_vol'], "horizon": one of [1, 3, 5],
  "direction": "up" | "down"}.
- model_family is one of ['rule_vol', 'logreg', 'random_forest', 'lightgbm', 'xgboost']; parameters only from these bounded ranges:
  {"logreg": {"C": [0.001, 10.0]}, "random_forest": {"n_estimators": [100, 1000], "min_samples_leaf": [5, 200], "max_depth": [2, 20]}, "lightgbm": {"n_estimators": [50, 1000], "learning_rate": [0.005, 0.2], "num_leaves": [4, 63], "min_child_samples": [10, 300], "reg_lambda": [0.0, 50.0]}, "xgboost": {"n_estimators": [50, 1000], "learning_rate": [0.005, 0.2], "max_depth": [1, 8], "min_child_weight": [1, 100], "reg_lambda": [0.0, 50.0]}, "rule_vol": {}}. Unspecified parameters keep the Phase 3 defaults.
- acceptance_criterion = {"metric": "pr_auc", "baseline": one of ['naive', 'rule_vol', 'logreg_all', 'best_phase3'],
  "min_delta": number, "require_ci_above_zero": true|false, "max_ece": number|null,
  "min_years_better": integer 0..10|null}. It must be decidable by Python on the pooled
  2014-2023 walk-forward test rows (10 test years). "best_phase3" = the best non-naive Phase 3 model
  on that target.
- Reply with ONE JSON object in a ```json fenced block, nothing after it. Write the text fields in
  Korean (the user reads Korean); keep keys, feature names and enum values in English.


BRIEFING (development-period evidence only)

## Goal
Early warning of SOXL surges and crashes after each US close: probabilities of an up event and a down event within 1, 3 or 5 sessions. Research only; no trading.

## Data and periods
- Daily SOXL OHLCV (adjusted) plus SOXX, QQQ, SPY, VIX, 2010-03-11..; development period 2010-09-15..2023-12-14 (3336 rows); final OOS from 2024-01-02 is sealed.
- Chart indicators follow the user's Meritz MTS settings: E-band = SMA20 x (1 +/- 15%), RSI(14) Cutler, Signal EMA9, Stochastic %K EMA5 of fast %K(12), %D EMA5, MA5/MA20.

## Labels (reference price = close of t)
- close_fixed: C[t+h]/C[t]-1 beyond +/-5%, +/-8%, +/-12% for h=1,3,5 (at horizon close).
- barrier_fixed: same thresholds touched by High/Low at any time in t+1..t+h.
- close_vol / barrier_vol: threshold 2.0 x sigma20 x sqrt(h) (sigma20 = 20-day log-return std known at t); median thresholds 8.6% / 14.8% / 19.2%.
- Labels overlap h days, so the effective sample is about n/h.

## Phase 3 walk-forward results (one fold per test year 2014-2023, train on all earlier development rows, purged; hyperparameters fixed in advance; pooled test rows)

PR-AUC per model; prevalence = event rate in the test rows; * = beats naive with the 90% block-bootstrap interval above 0.

| target | events/n | prevalence | naive | rule_chart | rule_vol | logreg_chart | logreg_all | random_forest | lightgbm | xgboost |
|---|---|---|---|---|---|---|---|---|---|---|
| close_fixed__h1__up | 392/2506 | 0.156 | 0.190 | 0.231* | 0.222* | 0.264* | 0.309* | 0.287* | 0.285* | 0.286* |
| close_fixed__h1__down | 331/2506 | 0.132 | 0.162 | 0.168 | 0.184* | 0.164 | 0.173 | 0.204* | 0.181 | 0.183 |
| close_fixed__h3__up | 459/2506 | 0.183 | 0.205 | 0.231* | 0.235* | 0.262* | 0.293* | 0.279* | 0.262* | 0.268* |
| close_fixed__h3__down | 356/2506 | 0.142 | 0.161 | 0.170 | 0.180 | 0.164 | 0.157 | 0.168 | 0.149 | 0.148 |
| close_fixed__h5__up | 384/2506 | 0.153 | 0.195 | 0.205 | 0.200 | 0.247* | 0.257* | 0.235* | 0.225 | 0.224 |
| close_fixed__h5__down | 283/2506 | 0.113 | 0.138 | 0.137 | 0.139 | 0.136 | 0.119 | 0.132 | 0.117 | 0.122 |
| barrier_fixed__h1__up | 627/2506 | 0.250 | 0.311 | 0.357* | 0.354* | 0.403* | 0.459* | 0.444* | 0.434* | 0.441* |
| barrier_fixed__h1__down | 608/2506 | 0.243 | 0.305 | 0.320 | 0.340* | 0.307 | 0.374* | 0.387* | 0.348* | 0.348* |
| barrier_fixed__h3__up | 769/2506 | 0.307 | 0.373 | 0.413* | 0.420* | 0.438* | 0.509* | 0.494* | 0.462* | 0.476* |
| barrier_fixed__h3__down | 697/2506 | 0.278 | 0.335 | 0.337 | 0.358 | 0.348 | 0.367 | 0.395* | 0.344 | 0.352 |
| barrier_fixed__h5__up | 662/2506 | 0.264 | 0.318 | 0.370* | 0.366* | 0.434* | 0.467* | 0.457* | 0.445* | 0.450* |
| barrier_fixed__h5__down | 585/2506 | 0.233 | 0.288 | 0.308 | 0.309 | 0.296 | 0.271 | 0.312 | 0.273 | 0.285 |
| close_vol__h1__up | 86/2506 | 0.034 | 0.033 | 0.030 | 0.050* | 0.041* | 0.080* | 0.100* | 0.107* | 0.084* |
| close_vol__h1__down | 97/2506 | 0.039 | 0.036 | 0.038 | 0.053* | 0.044* | 0.052* | 0.059* | 0.053* | 0.060* |
| close_vol__h3__up | 77/2506 | 0.031 | 0.029 | 0.031 | 0.045* | 0.038* | 0.070* | 0.069* | 0.058* | 0.066* |
| close_vol__h3__down | 85/2506 | 0.034 | 0.032 | 0.034 | 0.062* | 0.039 | 0.047* | 0.047 | 0.037 | 0.041 |
| close_vol__h5__up | 79/2506 | 0.032 | 0.027 | 0.026 | 0.049* | 0.032 | 0.069* | 0.085* | 0.062* | 0.060* |
| close_vol__h5__down | 83/2506 | 0.033 | 0.028 | 0.030 | 0.057* | 0.035* | 0.039* | 0.037* | 0.039* | 0.043* |
| barrier_vol__h1__up | 124/2506 | 0.049 | 0.043 | 0.048 | 0.062* | 0.064* | 0.115* | 0.109* | 0.122* | 0.103* |
| barrier_vol__h1__down | 181/2506 | 0.072 | 0.067 | 0.065 | 0.101* | 0.099* | 0.104* | 0.117* | 0.104* | 0.105* |
| barrier_vol__h3__up | 131/2506 | 0.052 | 0.048 | 0.050 | 0.074* | 0.061* | 0.121* | 0.125* | 0.125* | 0.124* |
| barrier_vol__h3__down | 174/2506 | 0.069 | 0.066 | 0.062 | 0.128* | 0.081 | 0.094* | 0.136* | 0.117* | 0.116* |
| barrier_vol__h5__up | 145/2506 | 0.058 | 0.053 | 0.054 | 0.082* | 0.065* | 0.131* | 0.139* | 0.110* | 0.111* |
| barrier_vol__h5__down | 159/2506 | 0.063 | 0.057 | 0.054 | 0.095* | 0.075* | 0.078* | 0.092* | 0.083* | 0.088* |

Brier skill vs naive (negative = worse calibrated than the base rate) and ECE:

| target | rule_chart BSS/ECE | rule_vol BSS/ECE | logreg_chart BSS/ECE | logreg_all BSS/ECE | random_forest BSS/ECE | lightgbm BSS/ECE | xgboost BSS/ECE |
|---|---|---|---|---|---|---|---|
| close_fixed__h1__up | +0.025/0.041 | +0.040/0.027 | +0.028/0.038 | +0.006/0.067 | +0.069/0.020 | +0.027/0.060 | +0.050/0.038 |
| close_fixed__h1__down | +0.010/0.043 | +0.020/0.032 | -0.004/0.042 | -0.026/0.057 | +0.036/0.015 | -0.023/0.064 | +0.002/0.043 |
| close_fixed__h3__up | +0.016/0.039 | +0.031/0.033 | +0.004/0.037 | -0.095/0.102 | +0.023/0.044 | -0.076/0.098 | -0.039/0.086 |
| close_fixed__h3__down | +0.010/0.042 | +0.008/0.065 | -0.007/0.043 | -0.075/0.092 | +0.010/0.029 | -0.102/0.103 | -0.065/0.076 |
| close_fixed__h5__up | +0.014/0.042 | +0.030/0.024 | +0.005/0.041 | -0.120/0.108 | +0.009/0.050 | -0.114/0.101 | -0.067/0.080 |
| close_fixed__h5__down | +0.004/0.046 | +0.003/0.058 | -0.022/0.049 | -0.099/0.082 | -0.002/0.035 | -0.102/0.089 | -0.067/0.076 |
| barrier_fixed__h1__up | +0.038/0.063 | +0.064/0.035 | +0.054/0.053 | +0.066/0.084 | +0.113/0.033 | +0.057/0.086 | +0.086/0.059 |
| barrier_fixed__h1__down | +0.017/0.067 | +0.039/0.049 | +0.015/0.052 | +0.047/0.052 | +0.083/0.027 | +0.025/0.073 | +0.045/0.048 |
| barrier_fixed__h3__up | +0.031/0.085 | +0.074/0.038 | +0.036/0.061 | +0.047/0.105 | +0.100/0.054 | -0.000/0.123 | +0.048/0.084 |
| barrier_fixed__h3__down | +0.009/0.063 | +0.028/0.073 | +0.014/0.053 | -0.010/0.088 | +0.063/0.037 | -0.044/0.113 | -0.000/0.079 |
| barrier_fixed__h5__up | +0.036/0.080 | +0.074/0.044 | +0.062/0.058 | +0.011/0.117 | +0.099/0.051 | -0.014/0.131 | +0.038/0.095 |
| barrier_fixed__h5__down | +0.017/0.069 | +0.024/0.056 | +0.006/0.056 | -0.081/0.131 | +0.043/0.034 | -0.092/0.136 | -0.044/0.102 |
| close_vol__h1__up | -0.002/0.010 | +0.003/0.012 | -0.055/0.019 | -0.034/0.023 | +0.015/0.009 | +0.007/0.026 | +0.008/0.015 |
| close_vol__h1__down | -0.001/0.011 | +0.006/0.010 | -0.028/0.017 | -0.046/0.030 | +0.004/0.014 | -0.026/0.025 | -0.012/0.016 |
| close_vol__h3__up | -0.000/0.012 | +0.004/0.009 | -0.041/0.019 | -0.201/0.030 | +0.012/0.013 | -0.042/0.021 | -0.031/0.019 |
| close_vol__h3__down | +0.000/0.014 | +0.010/0.009 | -0.037/0.019 | -0.081/0.029 | +0.002/0.010 | -0.032/0.025 | -0.020/0.024 |
| close_vol__h5__up | -0.003/0.018 | +0.009/0.018 | -0.076/0.022 | -0.221/0.034 | +0.011/0.010 | -0.027/0.024 | -0.030/0.018 |
| close_vol__h5__down | -0.000/0.019 | +0.010/0.016 | -0.021/0.020 | -0.096/0.036 | -0.003/0.014 | -0.026/0.027 | -0.012/0.020 |
| barrier_vol__h1__up | -0.001/0.013 | +0.005/0.014 | -0.047/0.024 | -0.027/0.028 | +0.025/0.007 | +0.005/0.031 | +0.004/0.026 |
| barrier_vol__h1__down | -0.001/0.017 | +0.013/0.018 | -0.009/0.019 | -0.038/0.037 | +0.019/0.020 | -0.029/0.044 | -0.014/0.032 |
| barrier_vol__h3__up | -0.003/0.024 | +0.010/0.018 | -0.050/0.026 | -0.148/0.045 | +0.022/0.014 | -0.010/0.031 | +0.003/0.024 |
| barrier_vol__h3__down | -0.004/0.024 | +0.028/0.015 | -0.016/0.026 | -0.084/0.052 | +0.018/0.016 | -0.037/0.052 | -0.031/0.038 |
| barrier_vol__h5__up | -0.003/0.025 | +0.008/0.024 | -0.046/0.033 | -0.091/0.048 | +0.021/0.022 | -0.054/0.044 | -0.033/0.037 |
| barrier_vol__h5__down | -0.002/0.028 | +0.020/0.027 | -0.009/0.019 | -0.079/0.053 | +0.005/0.017 | -0.083/0.052 | -0.075/0.040 |

PR-AUC by test year (best non-naive model per target, as lift = PR-AUC / prevalence):

| target | model | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| close_fixed__h1__up | logreg_all | 2.7 | 2.6 | 1.8 | 2.1 | 1.9 | 1.6 | 1.8 | 2.0 | 1.3 | 1.5 |
| close_fixed__h1__down | random_forest | 1.5 | 1.3 | 1.7 | 1.8 | 1.1 | 1.5 | 2.1 | 1.8 | 0.9 | 1.0 |
| close_fixed__h3__up | logreg_all | 2.0 | 2.6 | 1.6 | 2.0 | 2.1 | 1.9 | 1.8 | 1.4 | 1.4 | 1.5 |
| close_fixed__h3__down | rule_vol | 1.1 | 1.0 | 0.9 | 1.2 | 1.2 | 0.8 | 1.0 | 1.0 | 1.0 | 0.9 |
| close_fixed__h5__up | logreg_all | 1.7 | 4.3 | 1.6 | 3.0 | 2.5 | 1.8 | 1.9 | 1.5 | 1.6 | 1.4 |
| close_fixed__h5__down | rule_vol | 0.9 | 0.9 | 1.1 | 1.1 | 1.1 | 0.9 | 1.0 | 1.3 | 1.0 | 0.9 |
| barrier_fixed__h1__up | logreg_all | 3.7 | 2.1 | 2.4 | 2.2 | 2.4 | 1.4 | 1.6 | 1.6 | 1.2 | 1.1 |
| barrier_fixed__h1__down | random_forest | 1.9 | 1.3 | 2.1 | 1.1 | 1.3 | 1.2 | 1.4 | 1.7 | 1.0 | 1.1 |
| barrier_fixed__h3__up | logreg_all | 2.3 | 2.3 | 1.6 | 1.4 | 1.9 | 1.4 | 1.5 | 1.4 | 1.3 | 1.3 |
| barrier_fixed__h3__down | random_forest | 1.0 | 1.3 | 1.6 | 1.1 | 1.3 | 1.0 | 1.2 | 1.2 | 1.0 | 1.0 |
| barrier_fixed__h5__up | logreg_all | 2.7 | 3.0 | 1.9 | 2.2 | 1.9 | 1.6 | 1.6 | 1.4 | 1.4 | 1.4 |
| barrier_fixed__h5__down | random_forest | 1.1 | 1.3 | 1.1 | 2.0 | 1.6 | 1.1 | 1.3 | 1.1 | 1.0 | 0.8 |
| close_vol__h1__up | lightgbm | 2.3 | 2.2 | 7.0 | 8.1 | 3.4 | 4.9 | 2.1 | 4.8 | 8.8 | 1.5 |
| close_vol__h1__down | xgboost | 1.1 | 10.3 | 1.0 | 2.2 | 1.9 | 2.2 | 2.5 | 2.0 | 1.8 | 1.3 |
| close_vol__h3__up | logreg_all | 5.7 | 7.9 | 1.3 | 4.7 | 1.5 | 7.8 | 7.0 | 2.9 | 4.3 | 1.7 |
| close_vol__h3__down | rule_vol | 1.0 | 1.2 | 1.8 | 1.6 | 1.8 | 2.1 | 1.3 | 2.5 | 1.0 |  |
| close_vol__h5__up | random_forest | 9.0 | 1.7 | 1.4 | 4.6 | 1.6 | 7.4 | 2.8 | 3.6 | 0.9 | 1.4 |
| close_vol__h5__down | rule_vol | 1.0 | 1.5 | 2.2 | 1.6 | 2.0 | 2.7 | 1.7 | 2.3 | 1.0 |  |
| barrier_vol__h1__up | lightgbm | 4.4 | 3.8 | 2.3 | 3.5 | 3.6 | 1.8 | 2.9 | 4.6 | 6.7 | 2.4 |
| barrier_vol__h1__down | random_forest | 1.4 | 2.6 | 1.6 | 1.5 | 2.1 | 2.3 | 3.8 | 1.6 | 3.4 | 0.9 |
| barrier_vol__h3__up | lightgbm | 7.0 | 2.6 | 4.1 | 6.4 | 4.8 | 1.9 | 5.1 | 3.3 | 2.5 | 1.3 |
| barrier_vol__h3__down | random_forest | 1.4 | 2.6 | 2.0 | 3.8 | 2.0 | 1.9 | 3.9 | 1.6 | 0.7 | 1.2 |
| barrier_vol__h5__up | random_forest | 7.8 | 3.3 | 5.2 | 3.9 | 5.7 | 1.8 | 2.3 | 3.2 | 3.0 | 1.2 |
| barrier_vol__h5__down | rule_vol | 1.2 | 1.4 | 1.7 | 1.3 | 1.4 | 2.5 | 1.3 | 1.6 | 1.0 | 2.3 |

Regimes (known at t; vol = tercile of rv_20's 252-day rank, trend = close vs SMA200): PR-AUC of rule_vol / logreg_all / lightgbm, with prevalence:

| target | low_vol | mid_vol | high_vol | uptrend | downtrend |
|---|---|---|---|---|---|
| close_fixed__h1__up | 0.13: 0.193/0.253/0.251 | 0.14: 0.205/0.293/0.227 | 0.20: 0.249/0.366/0.353 | 0.13: 0.182/0.276/0.245 | 0.22: 0.278/0.367/0.331 |
| close_fixed__h1__down | 0.09: 0.127/0.127/0.123 | 0.12: 0.151/0.147/0.151 | 0.18: 0.241/0.225/0.240 | 0.11: 0.145/0.124/0.148 | 0.19: 0.229/0.244/0.232 |
| close_fixed__h3__up | 0.14: 0.187/0.265/0.202 | 0.19: 0.267/0.314/0.249 | 0.22: 0.237/0.326/0.304 | 0.15: 0.191/0.229/0.217 | 0.26: 0.303/0.359/0.303 |
| close_fixed__h3__down | 0.11: 0.142/0.136/0.124 | 0.12: 0.166/0.144/0.136 | 0.18: 0.209/0.196/0.183 | 0.11: 0.130/0.126/0.121 | 0.21: 0.233/0.238/0.201 |
| close_fixed__h5__up | 0.12: 0.195/0.240/0.202 | 0.16: 0.211/0.265/0.234 | 0.18: 0.195/0.295/0.240 | 0.12: 0.161/0.177/0.175 | 0.22: 0.302/0.341/0.265 |
| close_fixed__h5__down | 0.08: 0.105/0.096/0.086 | 0.11: 0.137/0.113/0.095 | 0.15: 0.157/0.149/0.159 | 0.09: 0.102/0.091/0.097 | 0.17: 0.181/0.172/0.149 |
| barrier_fixed__h1__up | 0.20: 0.316/0.385/0.388 | 0.24: 0.352/0.399/0.387 | 0.31: 0.373/0.540/0.490 | 0.20: 0.293/0.371/0.351 | 0.36: 0.423/0.549/0.518 |
| barrier_fixed__h1__down | 0.20: 0.277/0.307/0.306 | 0.21: 0.273/0.354/0.283 | 0.32: 0.429/0.429/0.409 | 0.20: 0.260/0.289/0.295 | 0.35: 0.432/0.459/0.405 |
| barrier_fixed__h3__up | 0.24: 0.354/0.413/0.367 | 0.30: 0.417/0.454/0.424 | 0.38: 0.449/0.598/0.535 | 0.25: 0.344/0.390/0.356 | 0.44: 0.513/0.619/0.551 |
| barrier_fixed__h3__down | 0.23: 0.290/0.296/0.299 | 0.26: 0.316/0.356/0.315 | 0.34: 0.437/0.430/0.410 | 0.23: 0.279/0.298/0.298 | 0.38: 0.458/0.469/0.416 |
| barrier_fixed__h5__up | 0.19: 0.295/0.345/0.316 | 0.25: 0.357/0.403/0.383 | 0.35: 0.403/0.558/0.536 | 0.20: 0.270/0.316/0.303 | 0.40: 0.493/0.600/0.553 |
| barrier_fixed__h5__down | 0.17: 0.216/0.201/0.190 | 0.21: 0.285/0.272/0.239 | 0.31: 0.389/0.333/0.368 | 0.19: 0.231/0.215/0.221 | 0.34: 0.406/0.383/0.354 |
| close_vol__h1__up | 0.06: 0.072/0.097/0.132 | 0.03: 0.028/0.050/0.065 | 0.02: 0.013/0.103/0.113 | 0.03: 0.055/0.076/0.111 | 0.04: 0.038/0.103/0.112 |
| close_vol__h1__down | 0.05: 0.057/0.059/0.065 | 0.04: 0.057/0.068/0.055 | 0.03: 0.033/0.042/0.043 | 0.04: 0.054/0.054/0.057 | 0.03: 0.052/0.050/0.048 |
| close_vol__h3__up | 0.06: 0.064/0.097/0.077 | 0.02: 0.027/0.112/0.039 | 0.01: 0.010/0.048/0.070 | 0.03: 0.047/0.082/0.063 | 0.03: 0.045/0.062/0.058 |
| close_vol__h3__down | 0.04: 0.073/0.056/0.042 | 0.04: 0.073/0.056/0.043 | 0.02: 0.021/0.032/0.031 | 0.03: 0.063/0.043/0.037 | 0.04: 0.088/0.064/0.041 |
| close_vol__h5__up | 0.06: 0.062/0.086/0.103 | 0.03: 0.033/0.149/0.033 | 0.01: 0.080/0.020/0.045 | 0.03: 0.051/0.080/0.079 | 0.03: 0.038/0.040/0.034 |
| close_vol__h5__down | 0.05: 0.066/0.047/0.050 | 0.03: 0.066/0.043/0.044 | 0.02: 0.020/0.024/0.029 | 0.04: 0.059/0.039/0.041 | 0.02: 0.066/0.043/0.039 |
| barrier_vol__h1__up | 0.09: 0.089/0.146/0.166 | 0.04: 0.040/0.073/0.059 | 0.02: 0.016/0.121/0.174 | 0.05: 0.068/0.106/0.114 | 0.05: 0.048/0.152/0.157 |
| barrier_vol__h1__down | 0.10: 0.116/0.112/0.123 | 0.07: 0.094/0.094/0.100 | 0.05: 0.057/0.106/0.087 | 0.08: 0.102/0.108/0.110 | 0.06: 0.103/0.093/0.086 |
| barrier_vol__h3__up | 0.09: 0.102/0.163/0.182 | 0.05: 0.056/0.093/0.062 | 0.02: 0.014/0.121/0.146 | 0.05: 0.081/0.134/0.166 | 0.05: 0.056/0.098/0.091 |
| barrier_vol__h3__down | 0.09: 0.152/0.117/0.156 | 0.08: 0.134/0.096/0.115 | 0.04: 0.048/0.054/0.059 | 0.08: 0.129/0.099/0.133 | 0.05: 0.145/0.080/0.063 |
| barrier_vol__h5__up | 0.11: 0.107/0.179/0.156 | 0.05: 0.054/0.098/0.065 | 0.01: 0.045/0.091/0.169 | 0.06: 0.091/0.145/0.130 | 0.05: 0.048/0.106/0.086 |
| barrier_vol__h5__down | 0.08: 0.092/0.079/0.082 | 0.07: 0.125/0.108/0.092 | 0.04: 0.057/0.059/0.095 | 0.07: 0.091/0.075/0.079 | 0.05: 0.131/0.096/0.106 |

Most influential features (logreg_all standardized coefficients; LightGBM gain share), mean over folds:

- close_fixed__h1__up: logreg [soxx_ret_1 -0.77, spy_ret_20 +0.56, rsi_minus_signal -0.53, spy_vs_ma50 -0.42, soxx_ret_20 -0.42]; lightgbm [atr14_pct 0.056, vix 0.051, ret_1_lag1 0.029, range 0.029, rsi_minus_signal 0.027]
- close_fixed__h1__down: logreg [drawdown_252 -0.68, soxx_rv_20 -0.61, close_vs_ma5 -0.56, rsi -0.46, close_vs_ma200 +0.43]; lightgbm [range 0.030, vol_ratio_5 0.029, rise_252 0.029, obv_chg_10 0.028, ret_1_lag1 0.028]
- close_fixed__h3__up: logreg [rv_60 +0.66, rv_20 -0.63, rsi_minus_signal -0.63, rsi +0.52, soxx_ret_1 -0.45]; lightgbm [vix 0.088, atr14_pct 0.042, rv_ratio 0.034, rise_252 0.033, rv_20_rank_252 0.030]
- close_fixed__h3__down: logreg [rsi -0.95, rsi_minus_signal +0.86, drawdown_252 -0.81, close_vs_ma200 +0.78, soxx_vs_ma200 -0.71]; lightgbm [qqq_ret_20 0.042, rise_252 0.033, qqq_vs_ma200 0.032, drawdown_252 0.032, vix_rank_252 0.029]
- close_fixed__h5__up: logreg [rsi +1.06, spy_ret_20 +0.83, rv_20 -0.74, sto_k_minus_d +0.72, rv_60 +0.71]; lightgbm [vix 0.065, rv_20_rank_252 0.041, soxx_rv_20 0.038, atr14_pct 0.038, rv_ratio 0.036]
- close_fixed__h5__down: logreg [drawdown_252 -0.86, soxx_rv_20 -0.77, e_center_slope_1 +0.73, sto_ob_days -0.64, rv_20 +0.58]; lightgbm [rv_ratio 0.048, rise_252 0.047, drawdown_252 0.037, close_vs_ma200 0.037, rv_20_rank_252 0.034]
- barrier_fixed__h1__up: logreg [soxx_ret_1 -0.93, rsi_minus_signal -0.49, soxx_ret_20 -0.47, clv_vol_20 +0.46, intraday_ret +0.40]; lightgbm [vix 0.091, atr14_pct 0.047, range 0.028, qqq_ret_5 0.026, rise_252 0.024]
- barrier_fixed__h1__down: logreg [close_vs_ma5 -0.85, ret_1_lag1 +0.69, rv_20 +0.61, drawdown_252 -0.61, soxx_vs_ma200 -0.60]; lightgbm [atr14_pct 0.043, range 0.033, qqq_vs_ma200 0.028, gap 0.026, rise_252 0.024]
- barrier_fixed__h3__up: logreg [soxx_ret_1 -0.69, rsi_minus_signal -0.63, rsi +0.57, rv_20 -0.53, rv_60 +0.53]; lightgbm [vix 0.105, atr14_pct 0.046, rise_252 0.041, rv_ratio 0.035, rv_20_rank_252 0.030]
- barrier_fixed__h3__down: logreg [soxx_vs_ma200 -0.77, rsi -0.67, close_vs_ma200 +0.64, rsi_minus_signal +0.64, rv_20 +0.53]; lightgbm [atr14_pct 0.036, vix 0.034, qqq_vs_ma200 0.033, qqq_vs_ma50 0.031, rise_252 0.030]
- barrier_fixed__h5__up: logreg [rsi +0.92, spy_ret_20 +0.76, rv_20 -0.57, rsi_minus_signal -0.55, soxx_ret_20 -0.50]; lightgbm [vix 0.084, rise_252 0.053, atr14_pct 0.050, soxx_rv_20 0.042, rv_60 0.040]
- barrier_fixed__h5__down: logreg [drawdown_252 -0.92, rsi_minus_signal +0.90, soxx_rv_20 -0.88, rv_20 +0.81, rsi -0.75]; lightgbm [drawdown_252 0.047, qqq_ret_20 0.046, rise_252 0.040, qqq_vs_ma200 0.039, rv_ratio 0.038]
- close_vol__h1__up: logreg [soxx_rv_20 -0.93, rv_20 -0.88, rv_ratio -0.87, e_center_slope_5 -0.71, sto_k_minus_d -0.63]; lightgbm [rv_ratio 0.063, rv_20_rank_252 0.036, rv_20 0.035, soxx_rv_20 0.032, soxl_vs_3x_soxx_5 0.031]
- close_vol__h1__down: logreg [rv_60 -0.77, qqq_vs_ma50 +0.70, close_vs_ma200 +0.69, close_vs_ma5 -0.62, drawdown_252 -0.59]; lightgbm [ret_1_lag2 0.034, vol_ratio_20 0.032, rv_60 0.032, soxl_vs_3x_soxx_5 0.031, rsi_chg_1 0.026]
- close_vol__h3__up: logreg [rv_ratio -1.40, rv_20 -1.20, spy_vs_ma50 +1.15, vix +1.09, spy_ret_5 -0.94]; lightgbm [rv_ratio 0.114, rv_20 0.047, rv_20_rank_252 0.040, spy_ret_5 0.037, rise_252 0.036]
- close_vol__h3__down: logreg [close_vs_ma200 +0.88, soxx_rv_20 -0.81, spy_vs_ma50 -0.77, rv_20 -0.75, drawdown_252 -0.73]; lightgbm [soxx_rel_qqq_20 0.038, rv_20_rank_252 0.033, rise_252 0.032, rv_ratio 0.032, spy_ret_20 0.031]
- close_vol__h5__up: logreg [rv_20 -1.60, vix +1.28, soxx_rv_20 -1.02, rv_ratio -1.01, spy_ret_5 -1.00]; lightgbm [rv_ratio 0.079, rv_20 0.067, rv_20_rank_252 0.052, vix 0.048, soxx_rv_20 0.047]
- close_vol__h5__down: logreg [sto_os_days -0.95, drawdown_252 -0.94, qqq_vs_ma50 +0.79, rv_60 -0.74, soxx_vs_ma50 +0.62]; lightgbm [rise_252 0.049, rv_60 0.037, soxx_rel_qqq_20 0.036, rv_20 0.034, rv_20_rank_252 0.028]
- barrier_vol__h1__up: logreg [rv_ratio -0.98, e_center_slope_5 -0.83, sto_k_minus_d -0.79, rsi_chg_1 +0.74, sto_k_chg_3 +0.66]; lightgbm [rv_ratio 0.052, rv_20_rank_252 0.041, rsi_chg_1 0.040, rv_20 0.037, soxl_vs_3x_soxx_5 0.034]
- barrier_vol__h1__down: logreg [atr14_pct +0.84, soxx_rv_20 -0.62, qqq_vs_ma50 +0.60, rv_60 -0.57, soxx_ret_1 +0.57]; lightgbm [rv_20 0.039, ret_1_lag1 0.030, soxx_rv_20 0.028, vol_ratio_5 0.027, rsi_chg_1 0.027]
- barrier_vol__h3__up: logreg [rv_ratio -1.58, rv_20 -1.23, vix +1.13, ret_10 +0.93, soxx_rv_20 -0.91]; lightgbm [rv_ratio 0.109, rv_20 0.051, rv_20_rank_252 0.046, drawdown_252 0.037, rise_252 0.036]
- barrier_vol__h3__down: logreg [close_vs_ma200 +1.03, qqq_vs_ma50 +0.96, spy_vs_ma50 -0.96, soxx_rv_20 -0.93, rv_20 -0.85]; lightgbm [rv_20_rank_252 0.043, soxx_rv_20 0.040, rv_20 0.030, soxx_vs_ma200 0.030, vol_ratio_20 0.029]
- barrier_vol__h5__up: logreg [rv_20 -1.84, vix +1.23, rv_ratio -1.23, rv_20_rank_252 +1.07, spy_vs_ma50 +1.04]; lightgbm [rv_ratio 0.089, rise_252 0.067, rv_20 0.056, vix_chg_5 0.052, rv_20_rank_252 0.047]
- barrier_vol__h5__down: logreg [close_vs_ma200 +1.39, atr14_pct +1.07, drawdown_252 -0.98, soxx_rv_20 -0.92, spy_vs_ma50 -0.91]; lightgbm [rv_60 0.047, rv_20_rank_252 0.043, qqq_vs_ma200 0.039, rise_252 0.037, soxx_vs_ma200 0.036]

## Known limitations
- Rare-event (vol) labels have 77-181 events per direction over 10 test years.
- logreg_all is over-confident (top decile predicted >> observed); correlated features carry opposite-sign coefficients.
- Lift is smaller in 2022-2023 than earlier.
- Semiconductor breadth features are disabled (survivorship bias in the constituent data).

## Feature list (name - group - description)

- `rsi` - rsi - RSI(14), Cutler (chart)
- `rsi_chg_1` - rsi - RSI change over 1 sessions
- `rsi_chg_3` - rsi - RSI change over 3 sessions
- `rsi_chg_5` - rsi - RSI change over 5 sessions
- `rsi_minus_signal` - rsi - RSI minus its EMA(9) signal
- `rsi_cross_signal` - rsi - RSI crossed its signal today
- `rsi_ob_days` - rsi - Consecutive sessions with RSI > 70
- `rsi_os_days` - rsi - Consecutive sessions with RSI < 30
- `bear_div_20` - rsi - Bearish divergence candidate: close at 20-session high, RSI below its prior 19-session high
- `bull_div_20` - rsi - Bullish divergence candidate: close at 20-session low, RSI above its prior 19-session low
- `sto_k` - stochastic - Sto %K(12,5): EMA5 of fast %K(12) (chart)
- `sto_d` - stochastic - Sto %D(5): EMA5 of %K (chart)
- `sto_k_minus_d` - stochastic - %K minus %D
- `sto_cross` - stochastic - %K crossed %D today
- `sto_k_chg_3` - stochastic - %K change over 3 sessions
- `sto_ob_days` - stochastic - Consecutive sessions with %K > 80
- `sto_os_days` - stochastic - Consecutive sessions with %K < 20
- `dist_e_upper` - bands - Close vs E_상한
- `dist_e_center` - bands - Close vs E_중심 (= MA20)
- `dist_e_lower` - bands - Close vs E_하한
- `e_center_slope_1` - bands - E_중심 1-session slope
- `e_center_slope_5` - bands - E_중심 5-session slope
- `above_e_upper_days` - bands - Consecutive closes above E_상한
- `below_e_lower_days` - bands - Consecutive closes below E_하한
- `cross_e_upper` - bands - Close crossed E_상한 today
- `cross_e_lower` - bands - Close crossed E_하한 today
- `ma5_vs_ma20` - bands - MA5 vs MA20 (chart lines)
- `close_vs_ma5` - bands - Close vs MA5
- `ret_1` - price - Close-to-close return over 1 sessions
- `ret_3` - price - Close-to-close return over 3 sessions
- `ret_5` - price - Close-to-close return over 5 sessions
- `ret_10` - price - Close-to-close return over 10 sessions
- `ret_20` - price - Close-to-close return over 20 sessions
- `ret_1_lag1` - price - 1-session return 1 session(s) earlier
- `ret_1_lag2` - price - 1-session return 2 session(s) earlier
- `gap` - price - Opening gap
- `intraday_ret` - price - Open-to-close return
- `range` - price - High-low range relative to close
- `clv` - price - Close location value within the day's range
- `atr14_pct` - volatility - ATR(14) / close; ATR = SMA14 of true range
- `rv_20` - volatility - Realized volatility, 20 sessions, annualized
- `rv_60` - volatility - Realized volatility, 60 sessions, annualized
- `rv_ratio` - volatility - Short vs long realized volatility
- `rv_20_rank_252` - volatility - Percentile of rv_20 within the last 252 sessions (incl. t)
- `drawdown_252` - price - Close vs 252-session high close
- `rise_252` - price - Close vs 252-session low close
- `close_vs_ma200` - price - Close vs 200-session SMA
- `vol_ratio_5` - volume - Volume / 5-session mean (incl. t)
- `vol_ratio_20` - volume - Volume / 20-session mean (incl. t)
- `signed_vol_20` - volume - Volume ratio signed by the day's direction
- `clv_vol_20` - volume - Close location value times volume ratio
- `obv_chg_10` - volume - On-balance volume change over 10 sessions / 20-session mean volume
- `soxx_ret_1` - market - SOXX 1-session return
- `soxx_ret_5` - market - SOXX 5-session return
- `soxx_ret_20` - market - SOXX 20-session return
- `soxx_vs_ma50` - market - SOXX vs its 50-session SMA
- `soxx_vs_ma200` - market - SOXX vs its 200-session SMA
- `qqq_ret_1` - market - QQQ 1-session return
- `qqq_ret_5` - market - QQQ 5-session return
- `qqq_ret_20` - market - QQQ 20-session return
- `qqq_vs_ma50` - market - QQQ vs its 50-session SMA
- `qqq_vs_ma200` - market - QQQ vs its 200-session SMA
- `spy_ret_1` - market - SPY 1-session return
- `spy_ret_5` - market - SPY 5-session return
- `spy_ret_20` - market - SPY 20-session return
- `spy_vs_ma50` - market - SPY vs its 50-session SMA
- `spy_vs_ma200` - market - SPY vs its 200-session SMA
- `soxx_rv_20` - market - SOXX 20-session realized volatility, annualized
- `soxl_vs_3x_soxx_5` - market - SOXL 5-session return minus 3x SOXX's (leverage decay / tracking)
- `soxx_rel_qqq_20` - market - SOXX relative strength vs QQQ over 20 sessions
- `vix` - market - VIX close
- `vix_chg_1` - market - VIX 1-session change
- `vix_chg_5` - market - VIX 5-session change
- `vix_rank_252` - market - VIX percentile within 252 sessions


ROUND 3 - rebuttal and revision. Below are your round-1 proposals and every critique of them. For each proposal choose status 'revised', 'unchanged' or 'withdrawn'; answer each critique (accept and change, or rebut with reasons), and give the final proposal (same id, same schema). Withdraw what cannot be fixed.

YOUR PROPOSALS:
```json
[
 {
  "id": "critic-1",
  "role": "critic",
  "hypothesis": "변동성 스케일 라벨(barrier_vol h3 up)에서 best_phase3(lightgbm/RF, PR-AUC 0.125)의 우위는 '급등 예측'이 아니라 변동성 평균회귀다. 오늘 sigma20이 낮으면 임계값(2σ√h)이 낮아지고 이후 변동성이 확대되면 넘기 쉬워진다. 그래서 변동성 Feature 8개만 쓴 강한 정규화 logreg가 best_phase3와 0.01 이내로 같은 PR-AUC를 내고 보정은 더 낫다고 본다. 이 후보가 통과하면 ML의 추가 정보가 거의 없다는 반증이 된다.",
  "target": {
   "scenario": "barrier_vol",
   "horizon": 3,
   "direction": "up"
  },
  "features": [
   "rv_20",
   "rv_60",
   "rv_ratio",
   "rv_20_rank_252",
   "atr14_pct",
   "soxx_rv_20",
   "vix",
   "vix_rank_252"
  ],
  "model_family": "logreg",
  "parameters": {
   "C": 0.05
  },
  "expected_mechanism": "라벨 임계값이 t 시점 sigma20에 비례한다. 단기 변동성이 장기보다 낮으면(rv_ratio 하락) 이후 변동성 확대로 2σ 돌파 확률이 올라간다. 방향 정보가 아니라 '분모' 효과다.",
  "failure_modes": [
   "가격·추세 Feature에 진짜 방향 정보가 있으면 변동성 전용 모델이 0.01 넘게 뒤처진다(이 경우 ML 우위가 일부 실재한다는 증거).",
   "상승 이벤트 131건(10년)뿐이라 연도별 추정이 불안정하다. 블록 부트스트랩 구간이 넓어 '같다'는 결론도 약하다.",
   "rv_20과 rv_ratio의 공선성으로 계수 부호가 뒤집혀도 PR-AUC에는 영향이 작다. 해석은 계수로 하지 않는다."
  ],
  "validation_plan": "2014-2023 연도별 walk-forward(이전 개발 행 전체로 학습, h 이상 purge)를 그대로 쓴다. 대조 실험 3가지: (a) 라벨을 2h 이상 블록 단위로 섞은 순열 대조에서 PR-AUC가 naive로 내려가는지, (b) 임계값을 sigma20 대신 sigma60으로 바꾼 민감도 라벨에서 우위가 사라지는지(분모 효과 확인), (c) 레짐별(low/mid/high vol) PR-AUC. 블록 부트스트랩 블록 길이는 2h 이상. 24개 타깃 × 8개 모델 다중비교라 * 표시는 보정 전 값임을 보고서에 함께 적는다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "best_phase3",
   "min_delta": -0.01,
   "require_ci_above_zero": false,
   "max_ece": 0.03,
   "min_years_better": null
  },
  "evidence": [
   "barrier_vol__h3__up logreg_all 계수 상위: rv_ratio -1.58, rv_20 -1.23, vix +1.13",
   "lightgbm gain 1위: rv_ratio 0.109, 그다음 rv_20 0.051, rv_20_rank_252 0.046",
   "레짐별 유병률: low_vol 0.09, high_vol 0.02로 변동성과 반대 방향(분모 효과의 신호)",
   "close_vol__h5__up·barrier_vol__h5__up 등 다른 vol 상승 타깃에서도 rv_20·rv_ratio가 최상위"
  ]
 },
 {
  "id": "critic-2",
  "role": "critic",
  "hypothesis": "close_fixed h1 up은 10개 시험연도 모두 lift 1.3 이상으로 가장 견고한 타깃이다. 다만 logreg_all은 과신(ECE 0.067, BSS +0.006)하고, 상관된 Feature가 반대 부호 계수를 가진다. 강하게 정규화(C=0.01)하면 판별력은 대부분 유지하면서 보정이 좋아지고, rule_vol보다 0.04 이상 높으며, 8개 연도 이상에서 rule_vol을 이긴다고 본다.",
  "target": {
   "scenario": "close_fixed",
   "horizon": 1,
   "direction": "up"
  },
  "features": "all",
  "model_family": "logreg",
  "parameters": {
   "C": 0.01
  },
  "expected_mechanism": "고정 임계값(+5%) 상승은 고변동·하락추세 레짐에 몰린다(high_vol 유병률 0.20, downtrend 0.22). 거기에 SOXX 1일 단기 반전(soxx_ret_1 -0.77)과 RSI-시그널 괴리 반전이 더해진다. 정규화는 반대 부호로 상쇄되는 공선 계수를 줄여 과신을 낮춘다.",
  "failure_modes": [
   "우위가 '변동성 레짐 식별'뿐이면 rule_vol 대비 delta가 0.04에 못 미친다.",
   "2022-2023 lift가 1.3/1.5로 떨어지고 있다. 최근 연도에서 rule_vol을 못 이기면 min_years_better 8을 실패한다.",
   "SOXX·VIX 종가 시각 불일치(VIX 16:15 확정) 같은 정렬 문제가 있으면 1일 타깃에서 성과가 부풀려진다. 정렬 검사로 확인해야 한다.",
   "C=0.01이 지나쳐 판별력이 rule_vol 수준으로 무너질 수 있다."
  ],
  "validation_plan": "Phase 3와 같은 연도별 walk-forward와 purge를 쓴다. C=0.01은 미리 고정하고 시험 행으로 튜닝하지 않는다. 대조 실험: (a) soxx_ret_1·qqq_ret_1·spy_ret_1·vix_chg_1을 하루 더 지연시킨 모델(종가 시각 정렬 누수가 있으면 성과가 크게 떨어진다), (b) 레짐 내부 PR-AUC(high_vol 안에서도 rule_vol보다 나은지), (c) 신뢰도 도표 상위 decile의 예측 대비 관측 확인. 블록 부트스트랩 블록 길이는 5 이상.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "rule_vol",
   "min_delta": 0.04,
   "require_ci_above_zero": true,
   "max_ece": 0.035,
   "min_years_better": 8
  },
  "evidence": [
   "close_fixed__h1__up: rule_vol 0.222, logreg_all 0.309, logreg_chart 0.264",
   "logreg_all ECE 0.067 / BSS +0.006, random_forest ECE 0.020 / BSS +0.069 (보정 개선 여지)",
   "연도별 lift 2.7/2.6/1.8/2.1/1.9/1.6/1.8/2.0/1.3/1.5로 10년 모두 >1",
   "레짐: high_vol 0.20, downtrend 0.22 유병률. logreg_all이 두 레짐 모두에서 rule_vol보다 높다(0.366 vs 0.249, 0.367 vs 0.278)."
  ]
 },
 {
  "id": "critic-3",
  "role": "critic",
  "hypothesis": "하락 쪽에서 유일하게 의미 있어 보이는 barrier_fixed h1 down의 random_forest 우위(0.387 vs rule_vol 0.340, ECE 0.027)는 깊은 트리의 과적합과 고변동 레짐 식별의 결합일 수 있다. 얕고 잎이 큰 RF(max_depth 6, min_samples_leaf 100)로도 rule_vol보다 0.02 이상 높고, 보정이 유지되며, 7개 연도 이상에서 이긴다면 실재한다고 본다. 비평가 예상은 '연도 조건에서 실패할 가능성이 높다'는 쪽이다(2022 lift 1.0, 2023 1.1).",
  "target": {
   "scenario": "barrier_fixed",
   "horizon": 1,
   "direction": "down"
  },
  "features": "all",
  "model_family": "random_forest",
  "parameters": {
   "n_estimators": 500,
   "min_samples_leaf": 100,
   "max_depth": 6
  },
  "expected_mechanism": "다음 날 저가가 -5% 이하로 닿는 것은 주로 일중 변동폭(atr14_pct, range)과 직전 하락의 연장(close_vs_ma5 음수)으로 정해진다. 트리는 변동성 수준과 추세 위치의 상호작용을 rule_vol보다 잘 잡는다.",
  "failure_modes": [
   "우위가 대부분 atr14_pct·range의 비선형 변환이면, 얕은 RF에서 delta가 0.02 미만으로 줄어든다.",
   "2022-2023처럼 고변동이 지속된 해에는 레짐 식별의 정보가치가 사라져 연도별 승리가 7년에 못 미친다.",
   "barrier 라벨이 t+1 High/Low를 쓰므로, 수정주가 조정이나 데이터 결측으로 t+1 정보가 Feature에 섞이면 1일 타깃이 가장 크게 부풀려진다."
  ],
  "validation_plan": "같은 walk-forward를 쓰고 하이퍼파라미터는 미리 고정한다. 대조 실험: (a) atr14_pct·range·rv_20만 쓴 같은 RF와 비교해 나머지 Feature의 기여분을 분리, (b) 미래 Feature 이동 검사(Feature를 1일 미래로 당기면 성과가 크게 올라야 정상, 이미 올라 있으면 누수 의심), (c) 블록 셔플 라벨 순열 대조, (d) 연도별·레짐별 PR-AUC 표. 다중비교를 고려해 delta 하한을 0.02로 높게 잡았다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "rule_vol",
   "min_delta": 0.02,
   "require_ci_above_zero": true,
   "max_ece": 0.03,
   "min_years_better": 7
  },
  "evidence": [
   "barrier_fixed__h1__down: rule_vol 0.340, random_forest 0.387, logreg_all 0.374, lightgbm 0.348",
   "random_forest BSS +0.083 / ECE 0.027로 보정은 양호",
   "연도별 lift 1.9/1.3/2.1/1.1/1.3/1.2/1.4/1.7/1.0/1.1: 최근 2년 거의 1",
   "레짐: high_vol에서 rule_vol 0.429 = logreg_all 0.429 > lightgbm 0.409로, 고변동 안에서는 ML 우위가 없다",
   "lightgbm gain 상위 atr14_pct 0.043, range 0.033 (변동성 수준 Feature)"
  ]
 }
]
```
CRITIQUES:
```json
[
 {
  "from": "technical",
  "proposal_id": "critic-1",
  "issues": [
   {
    "category": "other",
    "severity": "major",
    "detail": "주장은 '같다(동등)'인데 기준은 min_delta -0.01, CI 조건 없음이다. 사건 131건에서는 구간이 넓어 거의 항상 통과하므로, 통과를 '추가 정보가 거의 없다'는 증거로 쓸 수 없다. require_ci_above_zero=true로 바꾸면 '0보다 크다'가 되어 동등 주장과 맞지 않는다.",
    "requested_change": "판정 보고에 차이의 90% 구간 하한이 -0.01 이상인지(비열등)와 구간 폭을 함께 적는다. 구간 폭이 0.02를 넘으면 '판정 불가'로 기록하는 규칙을 사전에 정한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "best_phase3(트리, 모든 Feature)와 비교하면 모델 용량과 Feature 집합이 동시에 바뀐다. 차이가 나도 원인이 가격·추세 정보인지 비선형 용량인지 분리되지 않는다.",
    "requested_change": "같은 C=0.05 logreg에 차트·가격 Feature(rsi, rsi_minus_signal, sto_k_minus_d, dist_e_center, ret_5, ma5_vs_ma20)를 더한 nested 모델을 보조로 돌려, 방향 정보의 증분을 직접 측정한다."
   },
   {
    "category": "label",
    "severity": "minor",
    "detail": "대조 (b)의 sigma60 라벨은 허용된 네 시나리오에 없어 acceptance_criterion으로 판정할 수 없다.",
    "requested_change": "(b)는 보조 진단임을 명시하고, 결과가 판정에 영향을 주지 않는다고 적는다."
   },
   {
    "category": "reproducibility",
    "severity": "minor",
    "detail": "best_phase3가 RF와 lightgbm의 동률(0.125)이라 baseline이 모호하다.",
    "requested_change": "동률일 때 쓸 모델을 사전에 고정한다(예: RF)."
   }
  ]
 },
 {
  "from": "technical",
  "proposal_id": "critic-2",
  "issues": [
   {
    "category": "leakage",
    "severity": "major",
    "detail": "features='all'에 vix, vix_chg_1, vix_chg_5, vix_rank_252가 들어 있다. VIX 종가는 16:15 ET에 확정되므로, h=1 타깃에서 SOXL 16:00 종가 이후 정보가 섞일 수 있다. 제안된 대조 (a)는 보고만 하고 판정과 연결되지 않았다.",
    "requested_change": "대조 (a)를 판정 조건으로 올린다. VIX 계열을 하루 지연한 모델이 rule_vol 대비 +0.04를 유지해야 통과로 보고, 지연 전후의 차이를 함께 보고한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "soxx_ret_1 -0.77은 SOXL ret_1·ret_1_lag1과 함께 들어가서 생긴 추적오차(종가 시각·종가 경매 불일치) 효과일 수 있다. C=0.01이어도 'all'에는 이런 공선 쌍이 그대로 남는다.",
    "requested_change": "ret_1과 soxx_ret_1을 soxl_vs_3x_soxx_5로 바꾼 변형을 보조로 돌려, 우위가 추적 괴리에서 오는지 확인한다."
   },
   {
    "category": "selection_bias",
    "severity": "minor",
    "detail": "quant-2와 같은 타깃·같은 모델 계열이라 같은 테스트 행을 두 번 판정한다. logreg_all이 이미 rule_vol보다 +0.087이라 +0.04는 거의 확실히 통과하고, 실질적인 판정은 max_ece 0.035 하나다.",
    "requested_change": "가설 문장에 실질 검정이 보정(ECE)임을 명시하고, quant-2와 함께 다중비교 보정을 적용한다."
   }
  ]
 },
 {
  "from": "technical",
  "proposal_id": "critic-3",
  "issues": [
   {
    "category": "leakage",
    "severity": "major",
    "detail": "다음 날 저가 -5% 터치는 장 마감 후 뉴스와 갭에 크게 좌우된다. 'all'의 VIX 계열(16:15 확정)은 h=1에서 마감 후 15분 정보를 담을 수 있다. 제안된 대조 (b)는 미래 이동을 보는 것이지, 현재 정렬의 미세한 누수를 확인하는 검사가 아니다.",
    "requested_change": "critic-2처럼 VIX 계열을 하루 지연한 변형을 추가하고, 그 변형에서도 rule_vol 대비 +0.02와 CI>0이 유지되는지를 판정 보고에 넣는다."
   },
   {
    "category": "sample_size",
    "severity": "minor",
    "detail": "첫 fold 학습 행은 약 830개다. min_samples_leaf 100, max_depth 6이면 초기 연도의 트리는 얕은 국면 분할에 가깝다. 이렇게 되면 2014-2016 승리가 모델 용량 부족 때문에 줄어들 수 있다.",
    "requested_change": "fold별 학습 행 수와 평균 리프 수를 보고한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "high_vol 국면 안에서는 이미 rule_vol = logreg_all이다. 풀링 우위는 국면 식별일 가능성이 크고, 이 경우 연도별 승리와 국면 내 우위가 함께 사라진다.",
    "requested_change": "대조 (d)의 high_vol 국면 PR-AUC를 rule_vol 대비 필수 보고 항목으로 고정하고, 국면 내 우위가 없으면 '국면 식별 효과'로 해석한다는 규칙을 사전에 적는다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "critic-1",
  "issues": [
   {
    "category": "other",
    "severity": "major",
    "detail": "min_delta -0.01을 점추정으로 통과한다고 'ML의 추가 정보가 없다'는 결론이 나오지 않는다. 이벤트 131건이라 차이의 CI가 ±0.03 이상일 것이고, 증거가 없다는 것과 같다는 것은 다르다.",
    "requested_change": "결론을 '동등'으로 내리려면 (best_phase3 - 후보) 차이의 90% CI 상한이 0.02 아래여야 한다고 미리 정한다. 그렇지 않으면 '판별 불가'로 기록한다."
   },
   {
    "category": "reproducibility",
    "severity": "minor",
    "detail": "대조 (b)의 sigma60 임계값 라벨은 정해진 네 시나리오 밖이다. 사전 정의와 미래 정보 검사 없이 만들면 판정 근거로 쓸 수 없다.",
    "requested_change": "sigma60 라벨은 탐색 진단으로만 표시한다. 정의(2.0 x sigma60 x √h, t 시점까지의 값)와 미래 정보 검사 통과를 먼저 기록한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "분모 효과는 σ20 대비 미래 변동성의 비율이라 rv_20, rv_ratio에 비선형이다. 선형 logreg가 이를 덜 잡으면 '변동성만으로 충분하다'는 주장이 부당하게 기각될 수 있다.",
    "requested_change": "같은 8개 Feature로 얕은 트리 모델(예: lightgbm num_leaves 4)을 보조 대조로 돌려, 변동성 전용 정보의 상한을 함께 본다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "유병률 5%에서 ECE ≤ 0.03은 기준율 상수로도 달성된다.",
    "requested_change": "BSS > 0을 함께 보고한다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "critic-2",
  "issues": [
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "가장 큰 계수가 soxx_ret_1(-0.77)이다. 기준가가 C[t]이므로, t 종가의 일시적 이탈(종가 경매 잡음, SOXL과 3x SOXX의 괴리)이 다음 날 되돌아가는 것만으로 +5% 이벤트 확률이 기계적으로 올라간다. 누수는 아니지만 '급등 조기 경보'라기보다 종가 잡음의 되돌림일 수 있다.",
    "requested_change": "대조 (d)를 추가한다: 당일 수익률 계열(ret_1, soxx_ret_1, qqq_ret_1, spy_ret_1, intraday_ret, clv, soxl_vs_3x_soxx_5)을 뺀 같은 모델. 우위의 대부분이 사라지면 그 사실을 결론에 적는다."
   },
   {
    "category": "leakage",
    "severity": "minor",
    "detail": "VIX 확정 시각(16:15) 정렬을 점검하려는 대조 (a)는 적절하다. 하지만 하루를 더 늦추면 진짜 정보도 함께 사라지므로, 성과 하락만으로 누수라고 판정할 수는 없다.",
    "requested_change": "vix, vix_chg_1만 하루 늦춘 런과 SOXX/QQQ/SPY만 하루 늦춘 런을 나눠 보고한다. 데이터 시각 메타데이터 확인을 우선한다."
   },
   {
    "category": "sample_size",
    "severity": "minor",
    "detail": "min_years_better 8은 rule_vol 대비 연도별 차이가 근거로 제시되지 않았다(제시된 lift는 유병률 대비).",
    "requested_change": "Phase 3 logreg_all의 rule_vol 대비 연도별 승수를 먼저 보고하고, 그것이 8년 미만이었다면 기준이 사실상 달성 불가임을 기록한다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "critic-3",
  "issues": [
   {
    "category": "reproducibility",
    "severity": "minor",
    "detail": "Phase 3 RF의 기본 깊이와 리프 크기가 적혀 있지 않다. '얕고 잎이 큰 RF'가 Phase 3보다 얼마나 제한된 것인지 알 수 없어 과적합 가설이 판정되지 않는다.",
    "requested_change": "Phase 3 RF 파라미터를 명시하고, 같은 Feature로 두 설정의 차이와 CI를 함께 보고한다."
   },
   {
    "category": "leakage",
    "severity": "minor",
    "detail": "대조 (b)(Feature를 하루 미래로 당기기)는 누수 검출력이 약하다. 미래 정보가 있으면 성과가 오르는 것은 당연하고, 이미 누수가 있어도 더 오를 수 있다.",
    "requested_change": "tests/test_no_lookahead.py 방식(t 이후 행을 바꿔도 t의 Feature가 그대로인지)을 1차 누수 검사로 두고, 미래 이동은 보조로만 쓴다."
   },
   {
    "category": "label",
    "severity": "minor",
    "detail": "barrier h1 down은 t+1 저가 기준이라 야간 갭(아시아 반도체 장)의 영향을 크게 받는다. 미국 장 마감 Feature만으로 설명되는 몫이 작을 수 있다.",
    "requested_change": "이벤트 중 갭(open[t+1]/C[t])만으로 임계값에 닿은 비율을 보고해 해석에 반영한다."
   }
  ]
 },
 {
  "from": "regime",
  "proposal_id": "critic-1",
  "issues": [
   {
    "category": "other",
    "severity": "major",
    "detail": "'best_phase3와 같다'는 동등성 주장인데 기준은 CI 없이 점추정 차이 -0.01 이상이다. 이벤트 131건에서는 점추정이 -0.01 안에 들어와도 실제 차이가 -0.03일 수 있다. 통과해도 'ML 추가 정보 없음'의 증거가 약하다.",
    "requested_change": "판정 외 보고로 차이의 90% 블록 부트스트랩 구간 전체를 내고, 하한이 -0.02보다 높을 때만 '동등'으로 해석한다고 사전에 적는다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "분모 효과 검증 설계(sigma60 라벨, 레짐별 PR-AUC)는 레짐 관점에서 타당하다. 다만 vol 분위 자체가 rv_20 순위로 정의되어 Feature와 겹친다. 분위 내부에서는 rv 계열의 변동 폭이 작아져 vol 전용 모델이 naive로 떨어지는 것이 당연하다.",
    "requested_change": "분위 내부 결과를 '변동성 정보가 소진된 뒤 남는 순위 정보'로 해석하고, 같은 분위 안에서 best_phase3와 vol 전용 모델의 차이를 보고한다. 그 차이가 가격·추세 Feature의 순수 기여다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "raw vix는 고변동 연도에 학습 범위를 벗어나 선형 외삽이 생긴다. 유병률이 낮은 high_vol(0.02)에서 과대예측이 생길 수 있다.",
    "requested_change": "vol 분위별 신뢰도 표를 보고한다."
   }
  ]
 },
 {
  "from": "regime",
  "proposal_id": "critic-2",
  "issues": [
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "레짐 표는 이 가설을 지지한다. logreg_all이 low_vol(0.253 대 0.193), mid_vol(0.293 대 0.205), high_vol(0.366 대 0.249), uptrend(0.276 대 0.182), downtrend(0.367 대 0.278) 모든 레짐에서 rule_vol보다 높다. 따라서 우위가 레짐 식별만은 아니다. 다만 C=0.01로 강하게 수축하면 레짐 내부 순위 정보부터 잃고 레짐 식별만 남을 수 있다.",
    "requested_change": "계획한 레짐 내부 PR-AUC 대조를 판정 보조지표로 명시한다. 모든 레짐에서 rule_vol보다 높아야 '견고'로 해석한다."
   },
   {
    "category": "sample_size",
    "severity": "minor",
    "detail": "min_years_better 8은 연도별 레짐 구성의 영향을 받는다. 2022처럼 고변동 하락 연도는 유병률이 높아 rule_vol 자체가 강해진다(lift 1.3).",
    "requested_change": "연도별 결과에 그해 vol 분위·추세 비중과 이벤트 수를 함께 적어, 실패가 모델 때문인지 레짐 구성 때문인지 구분한다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "pooled ECE 0.035는 고변동 레짐 상위 decile의 과신을 가릴 수 있다.",
    "requested_change": "레짐별 ECE를 함께 보고한다."
   }
  ]
 },
 {
  "from": "regime",
  "proposal_id": "critic-3",
  "issues": [
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "레짐 표에서 barrier_fixed h1 down의 ML 이득은 mid_vol(logreg 0.354 대 rule_vol 0.273)과 low_vol(0.307 대 0.277)에 있다. high_vol에서는 rule_vol 0.429 = logreg 0.429 > lightgbm 0.409로 이득이 없다. 2022-2023의 lift 저하(1.0/1.1)는 모델 붕괴라기보다 그해 고변동 비중이 커서 생긴 것일 수 있다. 그렇다면 min_years_better 7 실패는 레짐 구성에 대한 판정이 되고, 과적합 판정이 아니게 된다.",
    "requested_change": "연도×vol 분위 PR-AUC 표를 보고하고, 연도별 실패를 레짐 구성으로 설명할 수 있는지 확인한다. 과적합 여부는 레짐 내부(low/mid vol) 이득이 얕은 RF에서도 유지되는지로 판정한다."
   },
   {
    "category": "label",
    "severity": "minor",
    "detail": "barrier h1 down은 다음 날 시가 갭 하락만으로도 터치된다. 갭은 야간 외생 충격(아시아 반도체, 실적)에 좌우되며 고변동 레짐에서 잦다.",
    "requested_change": "시가 갭으로 터치한 이벤트와 장중 터치 이벤트의 비율을 레짐별로 보고한다."
   },
   {
    "category": "leakage",
    "severity": "minor",
    "detail": "누수 대조 설계는 적절하다. 다만 vix(16:15 확정)를 쓰는 'all' Feature는 h1 타깃에서 영향을 받을 수 있다.",
    "requested_change": "vix 계열을 하루 지연시킨 대조를 함께 보고한다."
   }
  ]
 }
]
```

Reply:
```json
{"role": "critic", "revisions": [{"proposal_id": "...", "status": "revised", "responses": [{"from": "...", "issue": "...", "response": "..."}], "proposal": {...full proposal...}}]}
```
