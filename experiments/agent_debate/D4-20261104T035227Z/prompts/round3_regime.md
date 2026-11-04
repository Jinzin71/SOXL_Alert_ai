You are Agent 3 - Regime Analyst in a bounded research debate about SOXL surge/crash early warnings (prompt version p4-v1, round 3).
Your mandate: Study trend/range and high/low-volatility regimes: which targets are predictable in which regime, regime-conditional models or features, and regime-specific failure.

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
CRITIQUES:
```json
[
 {
  "from": "technical",
  "proposal_id": "regime-1",
  "issues": [
   {
    "category": "overfit",
    "severity": "major",
    "detail": "best_phase3 0.125 대비 min_delta 0.01에 CI 조건이 없다. 사건 131건(유효 약 n/3)에서 0.01은 잡음 범위다. best_phase3가 RF와 lightgbm의 동률(0.125)이라 어느 쪽과 연도별로 비교할지도 정해져 있지 않다.",
    "requested_change": "require_ci_above_zero=true로 바꾸거나 min_delta를 0.02로 올린다. baseline 동률일 때 쓸 모델(예: 풀링 ECE가 더 낮은 RF)을 사전에 지정한다."
   },
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "설명한 기제(rv_20이 눌려 있으면 임계값이 작아진다)는 라벨 구성의 분모 효과다. '급등 조기경보'로서의 정보와 구분되지 않는다. critic-1이 같은 타깃에서 바로 이것을 반증 가설로 세웠다.",
    "requested_change": "critic-1의 변동성 전용 logreg를 공식 대조로 묶는다. 국면·추세 Feature가 그 대조 대비 PR-AUC를 얼마나 더하는지를 함께 판정 보고한다. 차트 Feature(예: sto_k, rsi_minus_signal, dist_e_lower) 한두 개를 넣은 변형도 보고해, 방향 정보가 있는지를 확인한다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "max_ece 0.03은 Phase 3 lightgbm의 ECE 0.031과 거의 같아 통과 문턱으로서 정보가 적다. 국면별 유병률(0.09 대 0.02)이 크게 달라 풀링 ECE가 국면 혼합에 좌우된다.",
    "requested_change": "vol 3분위별 ECE(또는 상위 decile의 예측 대비 관측)를 보고 항목으로 고정한다."
   }
  ]
 },
 {
  "from": "technical",
  "proposal_id": "regime-2",
  "issues": [
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "close_vs_ma200과 soxx_vs_ma200은 logreg_all에서 이미 반대 부호(+0.64/-0.77)였고, 둘 다 다시 들어갔다. 선형 모델은 '하락추세 × 고변동'을 표현할 수 없다고 본인이 썼는데, 그 상호작용이 rule_vol 대비 +0.02의 주요 원천이라는 것이 가설의 전제다.",
    "requested_change": "200일선 관련 Feature는 하나(close_vs_ma200)만 남긴다. 상호작용 항을 Feature 목록에 추가할 수 없으므로, 대신 '선형으로 +0.02가 안 되면 RF 0.395와의 차이가 상호작용 때문'이라는 해석 규칙을 사전에 적는다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "2022년처럼 하락추세가 길게 이어지면 국면별 기준율 자체가 학습 기간과 달라진다. 고정 C=0.01 logreg로 ECE 0.05를 넘을 가능성이 크고, 그 원인은 모델이 아니라 유병률 이동이다.",
    "requested_change": "연도별 실제 유병률과 평균 예측값을 나란히 보고해, ECE 실패가 유병률 이동 때문인지 구분한다."
   },
   {
    "category": "sample_size",
    "severity": "minor",
    "detail": "연도별 lift가 1.0~1.6으로 작은 타깃에서 rule_vol 대비 6/10 연도 승리를 요구한다. 연도별 rule_vol PR-AUC는 브리핑에 없어 난이도를 미리 알 수 없다.",
    "requested_change": "연도별 rule_vol PR-AUC를 먼저 계산해 보고하고, 승리를 동률(차이 0.005 이내) 제외로 셀지 사전에 정한다."
   }
  ]
 },
 {
  "from": "technical",
  "proposal_id": "regime-3",
  "issues": [
   {
    "category": "overfit",
    "severity": "major",
    "detail": "best_phase3 0.136 대비 min_delta 0.005에 CI 조건이 없다. 사건 174건에서 본인도 '사실상 잡음'이라고 인정했으므로, 이 기준으로는 통과든 실패든 결론을 내릴 수 없다.",
    "requested_change": "require_ci_above_zero=true로 바꾸거나 min_delta를 0.015 이상으로 올린다. 아니면 이 후보를 '하락추세 국면에서 붕괴하지 않는다'는 진단으로 다시 정의하고, 그 조건을 판정 보고의 필수 항목으로 둔다."
   },
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "기제는 '추세가 꺾일 때'인데 Feature에는 장기 위치(close_vs_ma200, soxx_vs_ma200, qqq_vs_ma50, spy_vs_ma50)만 있다. 단기 추세 전환을 나타내는 Feature(ma5_vs_ma20, e_center_slope_5, close_vs_ma5, rsi_minus_signal)가 하나도 없어서 가설과 모델이 맞지 않는다.",
    "requested_change": "ma5_vs_ma20, e_center_slope_5, close_vs_ma5 중 1-2개를 추가하거나, 기제 설명을 '장기 국면 + 변동성 압축'으로 바꾼다."
   },
   {
    "category": "label",
    "severity": "minor",
    "detail": "핵심 진단(하락추세에서 rule_vol 0.145 유지)이 acceptance_criterion에 들어가 있지 않아, Python 판정은 풀링 PR-AUC만 보게 된다.",
    "requested_change": "국면별 결과는 판정이 아닌 필수 보고 항목임을 명시하고, 하락추세에서 rule_vol보다 낮으면 '국면 붕괴 미해결'로 기록하는 규칙을 사전에 적는다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "regime-1",
  "issues": [
   {
    "category": "selection_bias",
    "severity": "major",
    "detail": "technical-1, critic-1과 타깃이 같고, technical-1과는 파라미터까지 거의 같다(num_leaves 7 vs 8). 한 타깃에 변형 셋을 시험하면 가장 좋은 하나가 우연히 통과할 확률이 커진다.",
    "requested_change": "세 후보를 한 묶음으로 보고하고 다중비교를 보정한다. 파라미터 차이가 의미 없으면 technical-1과 같은 파라미터로 맞춰 Feature 집합만 비교한다."
   },
   {
    "category": "sample_size",
    "severity": "major",
    "detail": "CI 조건 없는 min_delta 0.01은 이벤트 131건에서 부트스트랩 잡음 범위다. 근거로 든 high_vol 국면(유병률 0.02, 약 17건)의 PR-AUC 0.014 vs 0.146은 표본이 너무 작아 추론 근거가 되지 못한다.",
    "requested_change": "require_ci_above_zero를 true로 바꾸거나 min_delta를 0.02로 올린다. 국면별 결과는 이벤트 수와 부트스트랩 구간을 함께 보고하고 진단으로만 쓴다."
   },
   {
    "category": "calibration",
    "severity": "minor",
    "detail": "유병률 5%에서 ECE ≤ 0.03은 약한 기준이다. Phase 3 lightgbm의 BSS는 -0.010으로 음수였다.",
    "requested_change": "BSS > 0(naive 대비)을 보조 조건으로 보고한다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "regime-2",
  "issues": [
   {
    "category": "other",
    "severity": "minor",
    "detail": "rule_vol을 넘더라도 random_forest(0.395)보다 크게 낮으면 실용적 후보가 되지 못한다. 기준을 rule_vol로 잡은 것은 정직하지만, 통과를 '채택'으로 읽을 위험이 있다.",
    "requested_change": "best_phase3 대비 차이와 CI를 보조 지표로 판정 보고서에 넣고, best_phase3보다 0.02 넘게 낮으면 '해석용 기준 모델'로만 분류한다고 미리 적는다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "C=0.01이면 예측이 기준율 쪽으로 강하게 압축된다. 국면 간 기준율 차이(0.23 vs 0.38)를 재현하지 못하면 ECE와 PR-AUC가 함께 나빠질 수 있다.",
    "requested_change": "국면별 평균 예측과 관측 유병률 표를 함께 보고해, 정규화가 국면 기준율 재현을 막지 않는지 확인한다."
   },
   {
    "category": "sample_size",
    "severity": "minor",
    "detail": "2022년처럼 하락추세가 길게 이어진 해에는 학습 기간의 국면 기준율과 달라져 절편이 틀어진다. 연도 조건 6/10에서 2022-2023이 약할 가능성이 크다.",
    "requested_change": "연도별 차이와 함께 연도별 평균 예측 대 관측 유병률을 보고한다."
   }
  ]
 },
 {
  "from": "quant",
  "proposal_id": "regime-3",
  "issues": [
   {
    "category": "sample_size",
    "severity": "major",
    "detail": "이벤트 174건에서 CI 없는 +0.005는 제안자 스스로 말하듯 잡음 범위라, 통과·실패 모두 의미가 거의 없다. 핵심 주장인 '하락추세에서 붕괴 없음'은 그 국면의 이벤트가 약 30건뿐이라 pooled 기준으로는 판정되지 않는다.",
    "requested_change": "require_ci_above_zero를 true로 바꾸거나 min_delta를 0.02로 올린다. 하락추세 국면 PR-AUC를 rule_vol과 비교한 결과는 이벤트 수와 CI와 함께 보조 판정으로 미리 등록한다."
   },
   {
    "category": "reproducibility",
    "severity": "minor",
    "detail": "Phase 3 RF의 기본값(max_depth, min_samples_leaf)이 적혀 있지 않다. 제안 파라미터(깊이 5, 리프 80)가 실제로 얼마나 더 강한 제한인지 알 수 없다.",
    "requested_change": "Phase 3 RF 기본값을 명시하고, 같은 Feature 집합에서 Phase 3 파라미터로 돌린 대조를 추가해 Feature 축소 효과와 규제 효과를 분리한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "메커니즘(200일선 위에서 변동성이 눌린 뒤 추세가 꺾임)은 상승추세 국면의 이벤트를 설명하는데, 가설은 하락추세 국면의 안정성이다. 둘이 맞물리지 않는다.",
    "requested_change": "어느 국면에서 이득이 나야 가설이 지지되는지 사전에 하나로 정한다."
   }
  ]
 },
 {
  "from": "critic",
  "proposal_id": "regime-1",
  "issues": [
   {
    "category": "sample_size",
    "severity": "blocking",
    "detail": "best_phase3 대비 +0.01을 CI 없이 판정한다. 131건에서 0.01은 제안서 스스로 '잡음 범위'라고 적었다.",
    "requested_change": "require_ci_above_zero=true로 바꾸거나 부트스트랩 표준오차 기반으로 min_delta를 재설정한다."
   },
   {
    "category": "selection_bias",
    "severity": "major",
    "detail": "technical-1과 같은 타깃·같은 메커니즘(변동성 압축)이고, 국면 근거가 pooled 테스트 행의 국면표다. 둘 중 하나라도 통과하면 채택되는 구조는 다중 비교를 키운다.",
    "requested_change": "technical-1과 합치거나 두 제안 모두 Holm 보정 대상에 넣고, 무작위 Feature 부분집합 대조를 추가한다."
   },
   {
    "category": "sample_size",
    "severity": "major",
    "detail": "high_vol 구간 유병률 0.02(이벤트 십수 건)에서 rule_vol 0.014 vs lightgbm 0.146 비교는 신뢰할 수 없다. 이를 진단 근거로 쓰면 과잉 해석이다.",
    "requested_change": "국면별 PR-AUC에는 이벤트 수와 부트스트랩 구간을 붙이고, 이벤트 30건 미만 국면은 판정에 쓰지 않는다."
   },
   {
    "category": "label",
    "severity": "major",
    "detail": "'VIX 높고 SOXL 변동성 낮음 → 따라잡기 급등'은 σ20이 낮을 때 임계값이 낮아지는 라벨 효과와 구분되지 않는다.",
    "requested_change": "반증: 같은 설정의 barrier_vol h3 down 런, 그리고 vix·vix_rank_252·vix_chg_5를 뺀 ablation으로 VIX 괴리 주장의 기여를 분리한다."
   },
   {
    "category": "leakage",
    "severity": "minor",
    "detail": "VIX 종가는 16:15 ET 기준이라 주식 종가보다 15분 늦다. 경보 시점이 그 뒤라면 문제없지만 명시되지 않았다.",
    "requested_change": "경보 생성 시각을 16:15 ET 이후로 명시하거나, vix를 1일 지연한 민감도 런을 보고한다."
   }
  ]
 },
 {
  "from": "critic",
  "proposal_id": "regime-2",
  "issues": [
   {
    "category": "mechanism",
    "severity": "major",
    "detail": "주장은 '국면별 기준율을 잘 내놓는 단순 모델이 최선'인데, 그렇다면 로지스틱 회귀가 아니라 국면 칸별 경험적 이벤트율 자체가 대조가 되어야 한다.",
    "requested_change": "학습 fold에서 vol 3분위×추세(위/아래) 칸별 이벤트율을 예측값으로 쓰는 비모수 대조를 추가하고, 제안 모델이 이를 넘는지 함께 보고한다."
   },
   {
    "category": "calibration",
    "severity": "major",
    "detail": "고정 임계값 라벨은 변동성 수준에 따라 유병률이 해마다 크게 달라져 학습-테스트 기준율 차이로 보정이 흔들린다. 강한 L2(C=0.01)는 이를 키울 수 있다.",
    "requested_change": "연도별 평균 예측 대 실측과 신뢰도 곡선을 보고하고, ECE는 분위수 10구간으로 정의한다."
   },
   {
    "category": "late_signal",
    "severity": "minor",
    "detail": "barrier 하락은 t+1 시가 갭으로 충족될 수 있어 종가 경보가 실행 가능한 경고가 아닐 수 있다.",
    "requested_change": "갭만으로 충족된 이벤트 비율과 이를 뺀 PR-AUC를 보고한다."
   },
   {
    "category": "reproducibility",
    "severity": "minor",
    "detail": "rule_vol 정의와 부트스트랩 블록 길이, 252일 창 Feature의 초기 처리 방식이 명시되지 않았다.",
    "requested_change": "세 가지를 실행 전에 기록한다."
   }
  ]
 },
 {
  "from": "critic",
  "proposal_id": "regime-3",
  "issues": [
   {
    "category": "sample_size",
    "severity": "blocking",
    "detail": "best_phase3(0.136) 대비 +0.005를 CI 없이 판정한다. 제안서 스스로 '사실상 잡음 범위'라고 적었다.",
    "requested_change": "require_ci_above_zero=true로 바꾸거나, 주장을 '하락추세에서 rule_vol 수준을 유지하는 RF'로 바꾸고 그 국면 비교를 CI로 판정한다."
   },
   {
    "category": "sample_size",
    "severity": "major",
    "detail": "downtrend 국면의 이벤트는 수십 건 수준이라 'lightgbm 0.063 붕괴 vs rule_vol 0.145'는 우연일 수 있다. 가설 전체가 이 비교에 기대고 있다.",
    "requested_change": "국면별 비교에 이벤트 수와 부트스트랩 구간을 붙인다. 구간이 겹치면 '붕괴' 주장을 철회한다."
   },
   {
    "category": "label",
    "severity": "major",
    "detail": "barrier_vol 하락 라벨은 장중 Low 대 종가 σ20 임계값이라 atr14_pct/rv_20 같은 변동성 구성 차이가 기계적으로 이벤트를 설명한다.",
    "requested_change": "반증: 같은 설정으로 close_vol h3 down을 돌려 이득이 barrier에서만 나오는지 확인한다."
   },
   {
    "category": "mechanism",
    "severity": "minor",
    "detail": "qqq_vs_ma50 +0.96과 spy_vs_ma50 -0.96처럼 거의 같은 변수의 반대 부호 계수를 'QQQ 강·SPY 약' 조건으로 해석하는 것은 공선성 산물일 수 있다.",
    "requested_change": "두 변수의 차이(qqq_vs_ma50 - spy_vs_ma50)의 단변량 이벤트율을 학습 fold에서 확인한 뒤에만 메커니즘으로 쓴다."
   },
   {
    "category": "selection_bias",
    "severity": "major",
    "detail": "Feature와 국면 근거가 pooled 테스트 행에서 나왔다.",
    "requested_change": "Holm 보정과 무작위 Feature 부분집합 대조를 적용한다."
   }
  ]
 }
]
```

Reply:
```json
{"role": "regime", "revisions": [{"proposal_id": "...", "status": "revised", "responses": [{"from": "...", "issue": "...", "response": "..."}], "proposal": {...full proposal...}}]}
```
