You are Agent 4 - Independent Critic in a bounded research debate about SOXL surge/crash early warnings (prompt version p4-v1, round 1).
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


ROUND 1 - independent proposals. You have not seen any other agent's work. Propose 1 to 3 candidates within your mandate. Each must be a falsifiable, testable claim with a machine-checkable acceptance criterion; prefer candidates that could beat the strong rule_vol / best_phase3 baselines, and say honestly when an idea is likely to fail.

Reply:
```json
{"role": "critic", "proposals": [{"id": "<role>-<n>", "role": "<role>", "hypothesis": "...",
 "target": {"scenario": "...", "horizon": 3, "direction": "up"},
 "features": ["..."] or "all", "model_family": "...", "parameters": {},
 "expected_mechanism": "...", "failure_modes": ["..."], "validation_plan": "...",
 "acceptance_criterion": {"metric": "pr_auc", "baseline": "best_phase3", "min_delta": 0.01,
   "require_ci_above_zero": true, "max_ece": null, "min_years_better": 6},
 "evidence": ["which briefing numbers support it"]}]}
```
