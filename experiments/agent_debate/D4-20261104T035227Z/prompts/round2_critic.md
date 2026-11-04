You are Agent 4 - Independent Critic in a bounded research debate about SOXL surge/crash early warnings (prompt version p4-v1, round 2).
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


ROUND 2 - critique. Review EVERY proposal below from the other roles. For each, list concrete issues (category one of ['leakage', 'overfit', 'label', 'sample_size', 'late_signal', 'calibration', 'selection_bias', 'reproducibility', 'mechanism', 'other'], severity one of ['blocking', 'major', 'minor']) and the change that would fix it. 'blocking' = the test would be invalid or meaningless as specified.

PROPOSALS:
```json
[
 {
  "id": "technical-1",
  "role": "technical",
  "hypothesis": "변동성 수축(rv_ratio 낮음) 상태에서 차트 모멘텀이 막 돌아서는 신호(Sto %K-%D 교차 직전·RSI 1일 변화 양전환, E밴드 중심 기울기 둔화)와 거래량 증가가 겹치면 변동성 조정 급등(barrier_vol h3 up) 확률이 높아진다. 차트·변동성·거래량만으로 구성한 강하게 규제된 LightGBM은 전체 Feature를 쓴 Phase 3 최고 모델과 대등 이상의 PR-AUC를 내고 보정도 유지한다.",
  "target": {
   "scenario": "barrier_vol",
   "horizon": 3,
   "direction": "up"
  },
  "features": [
   "rv_ratio",
   "rv_20",
   "rv_60",
   "rv_20_rank_252",
   "atr14_pct",
   "range",
   "e_center_slope_1",
   "e_center_slope_5",
   "dist_e_upper",
   "dist_e_center",
   "dist_e_lower",
   "ma5_vs_ma20",
   "close_vs_ma5",
   "rsi",
   "rsi_chg_1",
   "rsi_minus_signal",
   "sto_k",
   "sto_k_minus_d",
   "sto_k_chg_3",
   "sto_cross",
   "vol_ratio_5",
   "vol_ratio_20",
   "clv_vol_20",
   "ret_1",
   "ret_10",
   "drawdown_252",
   "rise_252",
   "vix"
  ],
  "model_family": "lightgbm",
  "parameters": {
   "n_estimators": 400,
   "learning_rate": 0.02,
   "num_leaves": 7,
   "min_child_samples": 120,
   "reg_lambda": 10.0
  },
  "expected_mechanism": "vol 라벨은 임계값이 2σ20√h라 σ20이 낮을 때 임계값도 낮아진다. 수축 구간 뒤의 변동성 확장(스퀴즈 돌파)은 차트에서 밴드 중심 기울기 정체 후 오실레이터 반전으로 먼저 보이고, rv_ratio·rv_20의 강한 음의 계수(-1.58, -1.23)와 LightGBM gain 1위(rv_ratio 0.109)가 이를 뒷받침한다. 잎을 작게 하고 min_child_samples를 키우면 77~181개 희소 이벤트에서 과적합을 줄인다.",
  "failure_modes": [
   "이벤트가 131건뿐이라 0.005 수준의 차이는 부트스트랩 잡음 안에 있을 가능성이 크다",
   "VIX·SPY 등 시장 Feature를 빼면서 정보 손실이 규제 이득보다 클 수 있다 (logreg 계수에 vix +1.13)",
   "2022-2023 lift 하락(2.5, 1.3)이 이어지면 최근 연도에서 기준을 못 넘는다",
   "high_vol 구간 유병률 0.02로 이 구간 예측이 사실상 불가능"
  ],
  "validation_plan": "Phase 3와 같은 연도별 walk-forward(2014-2023 테스트, 이전 개발 행 학습, purge h=3) 그대로. 하이퍼파라미터는 사전 고정, 튜닝 없음. pooled PR-AUC와 90% 블록 부트스트랩 차이 구간, 연도별 PR-AUC를 best_phase3(lightgbm/random_forest 0.125)와 비교하고 ECE를 함께 보고한다. 규제 효과 분리를 위해 같은 파라미터로 features=all 런을 대조로 추가한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "best_phase3",
   "min_delta": 0.005,
   "require_ci_above_zero": false,
   "max_ece": 0.03,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_vol__h3__up: lightgbm/random_forest 0.125, rule_vol 0.074, 유병률 0.052",
   "logreg_all 계수 rv_ratio -1.58, rv_20 -1.23; LightGBM gain rv_ratio 0.109 1위",
   "barrier_vol__h1__up logreg에서 e_center_slope_5 -0.83, sto_k_minus_d -0.79, rsi_chg_1 +0.74, sto_k_chg_3 +0.66 (차트 반전 신호 기여)",
   "lightgbm ECE 0.031, random_forest 0.014 → 보정 기준 0.03은 달성 가능 범위",
   "연도별 lift 2014 7.0 → 2023 1.3 (최근 약화)"
  ]
 },
 {
  "id": "technical-2",
  "role": "technical",
  "hypothesis": "과열 소진 패턴(RSI가 Signal 위에서 꺾임, Sto 과매수 지속일, E밴드 상한 위 연속 마감, 20일 고점의 약세 다이버전스)과 MA5 대비 이격이 함께 나타나면 3일 종가 기준 급락(close_fixed h3 down) 확률이 오른다. 현재 어떤 모델도 naive를 유의하게 넘지 못한 이 타깃에서, 얕고 잎이 큰 랜덤포레스트가 rule_vol을 넘는다.",
  "target": {
   "scenario": "close_fixed",
   "horizon": 3,
   "direction": "down"
  },
  "features": [
   "rsi",
   "rsi_chg_3",
   "rsi_minus_signal",
   "rsi_ob_days",
   "bear_div_20",
   "sto_k",
   "sto_k_minus_d",
   "sto_ob_days",
   "dist_e_upper",
   "dist_e_center",
   "above_e_upper_days",
   "ma5_vs_ma20",
   "close_vs_ma5",
   "ret_1_lag1",
   "ret_5",
   "ret_20",
   "drawdown_252",
   "close_vs_ma200",
   "rv_20",
   "atr14_pct",
   "vol_ratio_5",
   "obv_chg_10",
   "soxx_vs_ma200"
  ],
  "model_family": "random_forest",
  "parameters": {
   "n_estimators": 600,
   "min_samples_leaf": 100,
   "max_depth": 4
  },
  "expected_mechanism": "3배 레버리지 ETF는 단기 과열 후 되돌림이 크다. logreg 계수에서 rsi -0.95와 rsi_minus_signal +0.86이 반대 부호인 것은 'RSI 수준은 높지 않은데 Signal보다 높게 꺾이는' 형태, 즉 반등 후 모멘텀 소진을 가리킨다. 선형 모델은 이 상호작용을 상쇄해 버리지만 얕은 트리는 조건부 분기로 잡을 수 있다.",
  "failure_modes": [
   "이 타깃은 rule_vol(0.180)을 포함해 모든 모델이 naive(0.161) 대비 유의하지 않음 → 신호 자체가 없을 가능성이 높다. 실패 가능성이 크다고 솔직히 본다",
   "급락은 시장 충격(외생)에 좌우되어 차트 소진 패턴과 무관할 수 있다",
   "연도별 lift가 0.8~1.2로 평평해 연도 기준 6/10 달성이 어렵다",
   "downtrend 유병률 0.21 vs uptrend 0.11 → 모델이 결국 추세·변동성 수준만 학습해 rule_vol과 같아질 수 있다"
  ],
  "validation_plan": "Phase 3와 동일한 walk-forward, purge h=3, 파라미터 사전 고정. rule_vol 대비 pooled PR-AUC 차이와 90% 블록 부트스트랩 구간, 연도별 승수를 계산. 차트 소진 Feature의 순수 기여를 보기 위해 rv_20·atr14_pct·drawdown_252만 넣은 같은 RF를 대조로 돌리고, 차트 Feature 추가분이 차이를 만드는지 확인한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "rule_vol",
   "min_delta": 0.01,
   "require_ci_above_zero": true,
   "max_ece": 0.05,
   "min_years_better": 6
  },
  "evidence": [
   "close_fixed__h3__down: naive 0.161, rule_vol 0.180(비유의), random_forest 0.168, lightgbm 0.149",
   "logreg_all 계수 rsi -0.95, rsi_minus_signal +0.86, drawdown_252 -0.81, close_vs_ma200 +0.78",
   "random_forest는 down 타깃에서 BSS 양수·ECE 0.029로 가장 잘 보정됨",
   "rule_vol 연도별 lift 0.8~1.2",
   "high_vol 구간 rule_vol 0.209 vs 유병률 0.18"
  ]
 },
 {
  "id": "technical-3",
  "role": "technical",
  "hypothesis": "barrier_fixed h3 up의 판별력은 소수의 차트 반전 신호(RSI<Signal, SOXX 당일 하락 후 반등, E밴드 하단 근접, Sto 저점)에 집중되어 있으며, 상관된 Feature를 걷어낸 강한 규제 로지스틱 회귀는 logreg_all의 PR-AUC를 유지하면서 과신(ECE 0.105)을 크게 줄인다.",
  "target": {
   "scenario": "barrier_fixed",
   "horizon": 3,
   "direction": "up"
  },
  "features": [
   "rsi",
   "rsi_minus_signal",
   "rsi_chg_1",
   "sto_k",
   "sto_k_minus_d",
   "dist_e_lower",
   "dist_e_center",
   "e_center_slope_5",
   "close_vs_ma5",
   "ma5_vs_ma20",
   "ret_1",
   "ret_1_lag1",
   "soxx_ret_1",
   "soxx_ret_20",
   "spy_ret_20",
   "intraday_ret",
   "clv_vol_20",
   "atr14_pct",
   "rv_20",
   "rv_60",
   "vix"
  ],
  "model_family": "logreg",
  "parameters": {
   "C": 0.05
  },
  "expected_mechanism": "상승 배리어 터치는 변동성 수준(atr14_pct, vix)과 단기 평균회귀(soxx_ret_1 -0.69, rsi_minus_signal -0.63)가 대부분을 설명한다. 같은 정보를 담은 다수의 상관 Feature가 반대 부호 계수로 서로 상쇄되며 과신을 만든다는 점이 알려진 한계이므로, 대표 Feature만 남기고 C를 낮추면 확률이 덜 극단적이 된다.",
  "failure_modes": [
   "Feature 축소로 PR-AUC가 0.509에서 0.48~0.49로 떨어질 수 있다(logreg_chart 0.438과 logreg_all 사이의 차이 0.07은 시장 Feature 몫)",
   "규제를 세게 하면 보정은 좋아져도 판별력이 random_forest(0.494) 아래로 내려갈 수 있다",
   "2022-2023 lift 1.3으로 최근 연도 우위가 작다",
   "min_delta 0은 '대등'을 뜻하므로 개선이라기보다 보정 개선 주장임"
  ],
  "validation_plan": "Phase 3와 같은 walk-forward, purge h=3, 표준화는 각 fold 학습 행에서만 적합. logreg_all 대비 pooled PR-AUC 차이·부트스트랩 구간과 ECE, BSS, 상위 decile 예측 대 실측을 함께 보고. C 값은 사전 고정(0.05)이며 OOS나 테스트 행으로 조정하지 않는다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "logreg_all",
   "min_delta": 0.0,
   "require_ci_above_zero": false,
   "max_ece": 0.06,
   "min_years_better": 5
  },
  "evidence": [
   "barrier_fixed__h3__up: logreg_all 0.509(최고), random_forest 0.494, logreg_chart 0.438, naive 0.373",
   "logreg_all ECE 0.105, BSS +0.047; random_forest ECE 0.054",
   "logreg 계수 soxx_ret_1 -0.69, rsi_minus_signal -0.63, rsi +0.57, rv_20 -0.53, rv_60 +0.53 (상관 Feature 반대 부호)",
   "LightGBM gain vix 0.105, atr14_pct 0.046",
   "알려진 한계: logreg_all 과신, 상관 Feature 반대 부호 계수"
  ]
 },
 {
  "id": "quant-1",
  "role": "quant",
  "hypothesis": "barrier_fixed h3 up에서 기본 LightGBM(PR-AUC 0.462, ECE 0.123)은 과적합이다. 잎 수를 줄이고 최소 표본·L2를 크게 한 LightGBM을 변동성·추세·시장 Feature 16개로 학습하면 PR-AUC가 best_phase3(logreg_all 0.509)를 넘고, ECE는 0.06 이하로 떨어진다.",
  "target": {
   "scenario": "barrier_fixed",
   "horizon": 3,
   "direction": "up"
  },
  "features": [
   "vix",
   "vix_rank_252",
   "atr14_pct",
   "rv_20",
   "rv_60",
   "rv_ratio",
   "rv_20_rank_252",
   "rise_252",
   "drawdown_252",
   "close_vs_ma200",
   "rsi",
   "rsi_minus_signal",
   "soxx_ret_1",
   "soxx_ret_20",
   "spy_ret_20",
   "qqq_vs_ma200"
  ],
  "model_family": "lightgbm",
  "parameters": {
   "n_estimators": 400,
   "learning_rate": 0.02,
   "num_leaves": 7,
   "min_child_samples": 150,
   "reg_lambda": 20.0
  },
  "expected_mechanism": "고가 터치 확률은 주로 변동성 수준(vix, atr14_pct)과 추세 위치(rise_252, close_vs_ma200)로 정해지고, 단기 평균회귀 신호(soxx_ret_1, rsi_minus_signal)가 그 위에 더해진다. 얕은 트리와 강한 정규화는 logreg가 못 잡는 변동성×추세 상호작용(high_vol·downtrend에서 logreg_all 0.598/0.619)을 잡으면서 기본 LightGBM의 과신을 줄인다.",
  "failure_modes": [
   "정규화 후에도 logreg_all의 0.509를 넘지 못하고 동률이나 열세에 그칠 수 있다(이 목표에서는 선형모형이 이미 강하다).",
   "2022-2023 lift가 1.3으로 낮아 최근 연도에서 기준선보다 나은 연도 수가 6에 미달할 수 있다.",
   "Feature를 Phase 3 중요도 표에서 골랐으므로 같은 풀링 테스트 행을 다시 본 것이고, 선택 편향이 남는다."
  ],
  "validation_plan": "Phase 3와 같은 연도별 walk-forward(2014-2023, 이전 개발 행 전체로 학습, purge h=3)로 실행한다. 파라미터는 위 값으로 고정하고 조정하지 않는다. 풀링 PR-AUC, 90% 블록 부트스트랩 구간, ECE, 연도별 PR-AUC를 logreg_all과 비교한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "best_phase3",
   "min_delta": 0.005,
   "require_ci_above_zero": false,
   "max_ece": 0.06,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_fixed__h3__up: logreg_all 0.509*, random_forest 0.494*(ECE 0.054), lightgbm 0.462(ECE 0.123, BSS -0.000)",
   "LightGBM gain 상위: vix 0.105, atr14_pct 0.046, rise_252 0.041, rv_ratio 0.035, rv_20_rank_252 0.030",
   "logreg 계수 상위: soxx_ret_1 -0.69, rsi_minus_signal -0.63, rsi +0.57, rv_20 -0.53, rv_60 +0.53",
   "regime: high_vol 0.598, downtrend 0.619(logreg_all)에서 상호작용 여지"
  ]
 },
 {
  "id": "quant-2",
  "role": "quant",
  "hypothesis": "close_fixed h1 up에서 logreg_all은 PR-AUC 최고(0.309)지만 ECE 0.067로 과신한다. 상관된 Feature를 걷어낸 18개 Feature와 강한 L2(C=0.02)를 쓰면 PR-AUC를 거의 잃지 않고(-0.005 이내가 아니라 기준선 이상) ECE를 0.035 이하로 낮출 수 있다. 이 후보의 핵심 주장은 보정 개선이고, PR-AUC 개선은 기대하지 않는다.",
  "target": {
   "scenario": "close_fixed",
   "horizon": 1,
   "direction": "up"
  },
  "features": [
   "soxx_ret_1",
   "spy_ret_20",
   "rsi_minus_signal",
   "spy_vs_ma50",
   "soxx_ret_20",
   "rsi",
   "ret_1",
   "ret_1_lag1",
   "intraday_ret",
   "range",
   "atr14_pct",
   "rv_ratio",
   "vix",
   "vix_chg_1",
   "drawdown_252",
   "close_vs_ma200",
   "clv_vol_20",
   "sto_k_minus_d"
  ],
  "model_family": "logreg",
  "parameters": {
   "C": 0.02
  },
  "expected_mechanism": "전일 SOXX 급락 뒤 반등(soxx_ret_1 -0.77)과 RSI의 signal 이탈(rsi_minus_signal -0.53)이 다음날 +5% 이상 상승 확률을 높이고, 변동성(atr14_pct, vix)이 진폭을 키운다. 서로 상관된 rv_20/rv_60/soxx_rv_20 쌍을 빼고 강하게 수축하면 반대 부호 계수가 사라져 상위 분위의 과신이 준다.",
  "failure_modes": [
   "수축 때문에 순위 정보가 줄어 PR-AUC가 0.309 아래로 떨어지면 기준을 통과하지 못한다(가능성 높음).",
   "ECE 개선이 주로 확률 축소에서 오고 순위는 그대로라면 실용적 이득은 제한적이다.",
   "2022-2023 lift 1.3/1.5로 최근 연도 우위가 약하다."
  ],
  "validation_plan": "Phase 3와 같은 walk-forward(purge h=1)로 C=0.02 고정 실행. 풀링 PR-AUC, ECE, Brier skill, 상위 10% 예측 대비 실제 비율을 logreg_all과 비교한다. C를 테스트 행에서 고르지 않는다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "logreg_all",
   "min_delta": 0.0,
   "require_ci_above_zero": false,
   "max_ece": 0.035,
   "min_years_better": 5
  },
  "evidence": [
   "close_fixed__h1__up: logreg_all 0.309*(BSS +0.006, ECE 0.067), random_forest 0.287*(ECE 0.020), rule_vol 0.222*(ECE 0.027)",
   "logreg_all이 10개 연도 모두 lift 1.3 이상(2014 2.7 ~ 2023 1.5)",
   "Known limitations: logreg_all 과신, 상관 Feature의 반대 부호 계수"
  ]
 },
 {
  "id": "quant-3",
  "role": "quant",
  "hypothesis": "barrier_vol h5 down에서는 rule_vol(0.095)이 모든 ML을 이긴다. 깊이를 제한하고 잎 최소 표본을 크게 한 random forest를 변동성 순위·추세·시장 체제 Feature 11개로 학습하면 rule_vol을 PR-AUC 0.01 이상 넘는다. 사건이 159건뿐이라 실패 가능성이 높다고 본다.",
  "target": {
   "scenario": "barrier_vol",
   "horizon": 5,
   "direction": "down"
  },
  "features": [
   "rv_20",
   "rv_60",
   "rv_ratio",
   "rv_20_rank_252",
   "atr14_pct",
   "close_vs_ma200",
   "drawdown_252",
   "soxx_vs_ma200",
   "qqq_vs_ma200",
   "spy_vs_ma50",
   "vix_rank_252"
  ],
  "model_family": "random_forest",
  "parameters": {
   "n_estimators": 600,
   "min_samples_leaf": 120,
   "max_depth": 4
  },
  "expected_mechanism": "변동성 정규화 하락 사건은 현재 변동성이 장기 대비 낮고(rv_ratio, rv_20_rank_252) 가격이 장기 추세 위에 있을 때(close_vs_ma200 +1.39) 상대적으로 잦다. rule_vol은 변동성 축 하나만 쓰므로, 추세·시장 체제 축을 얕게 결합하면 순위가 개선될 수 있다. 큰 잎 크기는 희소 사건에서 분산을 줄인다.",
  "failure_modes": [
   "159건, 유효 표본 약 n/5로 부트스트랩 구간이 넓어 개선이 있어도 검출되지 않을 수 있다.",
   "regime 표에서 downtrend의 rule_vol 0.131 대비 logreg_all 0.096, lightgbm 0.106으로 ML이 체계적으로 약하다. RF도 같은 이유로 실패할 수 있다.",
   "2022 lift 1.0으로 특정 연도에서 신호가 사라진다."
  ],
  "validation_plan": "Phase 3와 같은 walk-forward(purge h=5) 고정 파라미터 실행. 풀링 PR-AUC, 블록 부트스트랩(블록 길이 h 이상) 차이 구간, ECE, 연도별 PR-AUC를 rule_vol과 비교하고 vol 3분위·추세별 PR-AUC도 보고한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "rule_vol",
   "min_delta": 0.01,
   "require_ci_above_zero": true,
   "max_ece": 0.03,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_vol__h5__down: rule_vol 0.095*(BSS +0.020, ECE 0.027), random_forest 0.092*, xgboost 0.088*, lightgbm 0.083*, logreg_all 0.078*",
   "logreg 계수 상위: close_vs_ma200 +1.39, atr14_pct +1.07, drawdown_252 -0.98, soxx_rv_20 -0.92, spy_vs_ma50 -0.91",
   "LightGBM gain 상위: rv_60 0.047, rv_20_rank_252 0.043, qqq_vs_ma200 0.039, soxx_vs_ma200 0.036",
   "random_forest가 BSS/ECE에서 가장 안정적(+0.005/0.017)"
  ]
 },
 {
  "id": "regime-1",
  "role": "regime",
  "hypothesis": "변동성 스케일 상승 이벤트(barrier_vol h3 up)는 '변동성 압축(rv_ratio 낮음, rv_20 낮음) + 시장 공포(vix 높음)' 국면에서 집중 발생한다. 변동성 국면·추세 국면을 직접 나타내는 소수 Feature만 쓰고 강하게 정규화한 LightGBM은 전체 Feature를 쓴 Phase 3 최고 모델(PR-AUC 0.125)보다 PR-AUC가 0.01 이상 높고, 10개 테스트 연도 중 6개 이상에서 더 낫다.",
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
   "vix_rank_252",
   "vix_chg_5",
   "close_vs_ma200",
   "drawdown_252",
   "rise_252",
   "spy_vs_ma50",
   "qqq_vs_ma200",
   "ret_10"
  ],
  "model_family": "lightgbm",
  "parameters": {
   "n_estimators": 400,
   "learning_rate": 0.02,
   "num_leaves": 8,
   "min_child_samples": 120,
   "reg_lambda": 10.0
  },
  "expected_mechanism": "임계값이 2.0 x sigma20 x sqrt(h)라서, 직전 20일 변동성이 장기(rv_60)보다 낮게 눌려 있을 때 임계값이 작아지고 변동성 확장(평균회귀)이 곧바로 이벤트가 된다. VIX가 높은데 SOXL 자체 변동성이 낮은 괴리는 따라잡기 급등의 전조로 보인다. 고변동성 국면에서는 임계값이 커서 rule_vol이 오히려 반대로 작동(PR-AUC 0.014 < 유병률 0.02)하므로, 국면 Feature의 비선형 상호작용을 트리가 잡으면 이득이 난다. Feature 수를 줄이고 리프 최소 표본을 키우면 소표본(이벤트 131건)에서의 과적합과 연도별 편차가 줄어든다.",
  "failure_modes": [
   "이벤트 131건(유효 표본은 약 n/3)이라 0.01 차이는 부트스트랩 잡음 범위일 가능성이 크다",
   "Phase 3 lightgbm/random_forest가 이미 같은 rv_ratio·rv_20 신호를 쓰고 있어서, Feature를 줄여도 정보가 늘지 않고 성능이 같거나 조금 떨어질 수 있다",
   "2022~2023년 lift가 1.3~2.5로 낮아진 것처럼 국면 구조 자체가 바뀌었으면 연도 조건(6/10)을 못 채운다",
   "변동성 압축 신호는 상승·하락 양쪽 확장을 예고할 뿐 방향 정보는 약할 수 있다"
  ],
  "validation_plan": "Phase 3과 같은 연 단위 walk-forward(2014~2023, 이전 개발 구간 전체로 학습, purge 적용)로 돌리고, 하이퍼파라미터는 위 값으로 고정한다(튜닝 없음). 합친 테스트 행에서 best_phase3(0.125) 대비 PR-AUC 차이와 90% 블록 부트스트랩 구간, 연도별 승수, ECE를 계산한다. 보조로 low/mid/high_vol 국면별 PR-AUC를 보고해, 특히 high_vol에서 rule_vol(0.014)보다 확실히 나은지 확인한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "best_phase3",
   "min_delta": 0.01,
   "require_ci_above_zero": false,
   "max_ece": 0.03,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_vol__h3__up: rule_vol 0.074, RF 0.125, lightgbm 0.125, 유병률 0.052",
   "국면별: low_vol 유병률 0.09 (lightgbm 0.182) vs high_vol 0.02 (rule_vol 0.014, lightgbm 0.146) — 압축 국면에 이벤트 집중, 고변동성에서는 rule_vol이 유병률보다 낮다",
   "logreg 계수: rv_ratio -1.58, rv_20 -1.23, vix +1.13; LightGBM gain 1위 rv_ratio 0.109",
   "close_vol/barrier_vol 상승 목표 전반에서 같은 패턴(barrier_vol__h5__up high_vol: rule_vol 0.045 vs lightgbm 0.169)"
  ]
 },
 {
  "id": "regime-2",
  "role": "regime",
  "hypothesis": "고정 임계값 하락 터치(barrier_fixed h3 down)의 예측력은 대부분 '어느 국면에 있는가'(변동성 순위·200일선 위/아래·낙폭)에서 나온다. 국면 Feature만 쓴 강정규화 로지스틱 회귀는 rule_vol(0.358)보다 PR-AUC가 0.02 이상 높고(CI > 0) 보정도 좋으며(ECE ≤ 0.05), 전체 Feature logreg_all(0.367, 과신)보다 안정적이다.",
  "target": {
   "scenario": "barrier_fixed",
   "horizon": 3,
   "direction": "down"
  },
  "features": [
   "rv_20",
   "rv_20_rank_252",
   "atr14_pct",
   "close_vs_ma200",
   "soxx_vs_ma200",
   "qqq_vs_ma200",
   "drawdown_252",
   "vix",
   "vix_rank_252"
  ],
  "model_family": "logreg",
  "parameters": {
   "C": 0.01
  },
  "expected_mechanism": "하락 이벤트의 유병률은 하락추세 0.38 vs 상승추세 0.23, 고변동성 0.34 vs 저변동성 0.23으로 국면에 따라 크게 달라진다. 반면 같은 국면 안에서는 어떤 모델도 기준율보다 크게 낫지 않다(하락추세 rule_vol 0.458 vs 유병률 0.38). 따라서 국면별 기준율을 잘 보정해 내놓는 단순 모델이 최선에 가깝고, 변동성 하나만 보는 rule_vol보다 추세·낙폭 정보를 더하면 이득이 있다. 강한 L2 정규화로 상관 Feature의 부호 뒤집힘과 과신을 막는다.",
  "failure_modes": [
   "random_forest(0.395)가 이미 국면 상호작용을 잡고 있어 이 모델은 rule_vol은 넘어도 best_phase3에는 못 미칠 가능성이 높다(그래서 기준을 rule_vol로 둔다)",
   "선형 모델은 '하락추세 x 고변동성' 상호작용을 표현하지 못해 rule_vol 대비 이득이 0.02보다 작을 수 있다",
   "2022년(lift 1.0)처럼 장기 하락장에서 국면 기준율 자체가 학습 기간과 달라지면 연도 조건을 못 채운다"
  ],
  "validation_plan": "Phase 3과 같은 연 단위 walk-forward, Feature는 학습 fold 통계로 표준화, C=0.01 고정. 합친 테스트 행에서 rule_vol 대비 PR-AUC 차이·90% 블록 부트스트랩 구간·연도별 승수·ECE를 계산하고, uptrend/downtrend 및 vol 3분위별 PR-AUC와 신뢰도 곡선(상위 10분위 예측 vs 관측)을 함께 보고한다. best_phase3(RF 0.395)와의 차이도 참고로 기록한다.",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "rule_vol",
   "min_delta": 0.02,
   "require_ci_above_zero": true,
   "max_ece": 0.05,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_fixed__h3__down: rule_vol 0.358 (ECE 0.073), logreg_all 0.367 (BSS -0.010, ECE 0.088), RF 0.395 (ECE 0.037), 유병률 0.278",
   "국면별 유병률: downtrend 0.38 / uptrend 0.23, high_vol 0.34 / low_vol 0.23",
   "국면 안 이득 작음: downtrend rule_vol 0.458 / logreg_all 0.469 vs 유병률 0.38; uptrend 0.279/0.298 vs 0.23",
   "logreg 상위 계수가 국면 변수: soxx_vs_ma200 -0.77, close_vs_ma200 +0.64; LightGBM gain에 qqq_vs_ma200, vix, atr14_pct",
   "random_forest 연도별 lift 1.0~1.6으로 안정적이나 작음"
  ]
 },
 {
  "id": "regime-3",
  "role": "regime",
  "hypothesis": "변동성 스케일 하락 터치(barrier_vol h3 down)에서 부스팅 모델은 하락추세 국면에서 실패한다(lightgbm 0.063 vs rule_vol 0.145). 변동성·추세 국면 Feature만 쓰고 큰 리프·얕은 깊이로 제한한 random_forest는 국면별 성능 붕괴 없이 best_phase3(RF 0.136)를 PR-AUC 0.005 이상 넘고, ECE ≤ 0.03, 10년 중 6년 이상에서 낫다. 실패할 가능성이 상당하다고 본다.",
  "target": {
   "scenario": "barrier_vol",
   "horizon": 3,
   "direction": "down"
  },
  "features": [
   "rv_20",
   "rv_60",
   "rv_ratio",
   "rv_20_rank_252",
   "soxx_rv_20",
   "atr14_pct",
   "close_vs_ma200",
   "soxx_vs_ma200",
   "qqq_vs_ma50",
   "spy_vs_ma50",
   "drawdown_252",
   "vix_rank_252",
   "vol_ratio_20"
  ],
  "model_family": "random_forest",
  "parameters": {
   "n_estimators": 600,
   "min_samples_leaf": 80,
   "max_depth": 5
  },
  "expected_mechanism": "하락 이벤트 임계값이 sigma20에 비례하므로, 이벤트는 '변동성이 낮게 눌린 상태에서 추세가 꺾일 때'(rv_20 낮음, 200일선 위, QQQ는 50일선 위인데 SPY는 약함) 생긴다. 이것은 소수 국면 변수의 단순한 조건 조합이라 얕은 트리로 충분하고, 리프를 크게 잡으면 하락추세 구간처럼 표본이 적은 국면에서 과적합된 분기(lightgbm이 실패한 원인으로 추정)를 피할 수 있다.",
  "failure_modes": [
   "이벤트 174건, 유효 표본 약 58개 블록이라 +0.005는 사실상 잡음 범위다",
   "rule_vol이 하락추세에서 이미 0.145로 강해서, 국면별로 rule_vol을 넘지 못하면 전체 이득도 사라진다",
   "2022년(lift 0.7)·2023년(1.2)의 약세가 반복되면 연도 조건 6/10이 어렵다",
   "Feature를 줄이면 RF가 쓰던 보조 신호(soxx_rv_20 외)가 빠져 오히려 하락할 수 있다"
  ],
  "validation_plan": "Phase 3 동일 walk-forward, 하이퍼파라미터 고정. 합친 테스트 행에서 best_phase3(0.136) 대비 PR-AUC 차이·부트스트랩 구간·연도별 승수·ECE를 계산하고, uptrend/downtrend 각각에서 rule_vol 대비 PR-AUC를 따로 보고한다(하락추세에서 rule_vol의 0.145 이상을 유지하는지가 핵심 진단).",
  "acceptance_criterion": {
   "metric": "pr_auc",
   "baseline": "best_phase3",
   "min_delta": 0.005,
   "require_ci_above_zero": false,
   "max_ece": 0.03,
   "min_years_better": 6
  },
  "evidence": [
   "barrier_vol__h3__down: rule_vol 0.128, RF 0.136 (ECE 0.016), lightgbm 0.117, 유병률 0.069",
   "국면별: downtrend rule_vol 0.145 / logreg_all 0.080 / lightgbm 0.063 — 부스팅·선형이 하락추세에서 붕괴; uptrend lightgbm 0.133 ≈ rule_vol 0.129",
   "logreg 계수: close_vs_ma200 +1.03, qqq_vs_ma50 +0.96, spy_vs_ma50 -0.96, soxx_rv_20 -0.93, rv_20 -0.85",
   "RF 연도별 lift: 2022년 0.7, 2023년 1.2로 최근 약화"
  ]
 }
]
```

Reply:
```json
{"role": "critic", "critiques": [{"proposal_id": "...", "issues": [{"category": "...", "severity": "...", "detail": "...", "requested_change": "..."}]}]}
```
