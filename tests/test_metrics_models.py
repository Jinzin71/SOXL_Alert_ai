import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import average_precision_score

from soxl_alert.models.baselines import ChartRule, LogReg, NaivePrevalence, VolRule, chart_state
from soxl_alert.validation import metrics as M


def test_pr_auc_matches_sklearn_and_handles_single_class():
    y = np.array([0, 1, 0, 1, 1, 0])
    p = np.array([0.1, 0.9, 0.3, 0.6, 0.2, 0.4])
    assert M.pr_auc(y, p) == pytest.approx(average_precision_score(y, p))
    assert np.isnan(M.pr_auc(np.zeros(4), np.ones(4)))


def test_rate_matched_threshold_uses_training_rate():
    p = np.linspace(0, 1, 101)
    y = np.r_[np.zeros(81), np.ones(20)]
    thr = M.rate_matched_threshold(p, y)
    assert (p >= thr).mean() == pytest.approx(0.2, abs=0.011)
    assert M.rate_matched_threshold(np.full(10, 0.3), np.ones(10)) is None


def test_alert_metrics_counts():
    a = M.alert_metrics([1, 0, 1, 0, 1], [True, True, False, False, True])
    assert (a["tp"], a["fp"], a["fn"], a["tn"]) == (2, 1, 1, 1)
    assert a["precision"] == pytest.approx(2 / 3) and a["recall"] == pytest.approx(2 / 3)
    none = M.alert_metrics([1, 0], [False, False])
    assert none["n_alerts"] == 0 and np.isnan(none["precision"]) and none["f1"] == 0


def test_reliability_ece_zero_when_calibrated():
    p = np.r_[np.full(50, 0.2), np.full(50, 0.8)]
    y = np.r_[np.r_[np.ones(10), np.zeros(40)], np.r_[np.ones(40), np.zeros(10)]]
    _, ece = M.reliability(y, p, bins=2)
    assert ece == pytest.approx(0.0)


def test_excursions_hand_computed():
    idx = pd.bdate_range("2024-01-02", periods=4)
    o = pd.DataFrame(
        {"high": [10, 12, 11, 15.0], "low": [9, 8, 10, 7.0], "close": [10, 11, 10, 9.0]}, index=idx
    )
    e = M.excursions(o, 2)
    assert e["max_up"].iloc[0] == pytest.approx(12 / 10 - 1)
    assert e["max_down"].iloc[0] == pytest.approx(8 / 10 - 1)
    assert e.iloc[-2:].isna().all().all()


def test_bootstrap_deterministic_and_brackets_point():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 400)
    preds = {"naive": np.full(400, 0.5), "good": y * 0.6 + rng.uniform(0, 0.4, 400)}
    a = M.block_bootstrap_ci(y, preds, reps=100, block=10, seed=1, baseline="naive")
    b = M.block_bootstrap_ci(y, preds, reps=100, block=10, seed=1, baseline="naive")
    assert a == b
    assert a["good"]["lo"] <= M.pr_auc(y, preds["good"]) <= a["good"]["hi"]
    assert a["good"]["diff_lo"] > 0


def frame(n=200, seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(
        {
            "rsi": rng.uniform(10, 90, n),
            "dist_e_upper": rng.normal(-0.1, 0.1, n),
            "dist_e_lower": rng.normal(0.1, 0.1, n),
            "rv_20": rng.uniform(0.2, 1.5, n),
            "x": rng.normal(size=n),
        }
    )
    return X


def test_naive_and_state_rates():
    X = frame()
    y = np.r_[np.ones(50), np.zeros(150)]
    assert NaivePrevalence().fit(X, y).predict_proba(X[:3]).tolist() == [0.25] * 3
    m = ChartRule(smoothing=10).fit(X, y)
    s = chart_state(X)
    k = "neutral"
    n_k, e_k = (s == k).sum(), y[(s == k).to_numpy()].sum()
    assert m.rates_[k] == pytest.approx((e_k + 10 * 0.25) / (n_k + 10))


def test_vol_rule_cut_points_come_from_training_only():
    X = frame()
    y = (X["rv_20"] > 1.0).astype(int).to_numpy()
    m = VolRule().fit(X, y)
    cuts = m.cuts_
    shifted = X.assign(rv_20=X["rv_20"] * 10)  # a test period far more volatile
    p = m.predict_proba(shifted)
    assert m.cuts_ == cuts
    assert np.allclose(p, m.rates_["high"])  # everything lands in the training 'high' tercile


def test_logreg_preprocessing_fitted_on_training_rows_only():
    X = frame(300)
    y = (X["x"] > 0).astype(int).to_numpy()
    X.loc[X.index[:10], "x"] = np.nan
    train, test = X.iloc[:200], X.iloc[200:].copy()
    m = LogReg(name="logreg_all").fit(train, y[:200])
    imputer, scaler = m.model_[0], m.model_[1]
    assert imputer.statistics_[list(m.used_).index("x")] == pytest.approx(train["x"].median())
    before = m.predict_proba(train)
    test["x"] = test["x"] * 1000  # wild test data must not change the fitted transform
    m.predict_proba(test)
    assert np.allclose(m.predict_proba(train), before)
    assert scaler.mean_[list(m.used_).index("x")] == pytest.approx(
        train["x"].fillna(train["x"].median()).mean()
    )


def test_logreg_drops_all_nan_columns():
    X = frame()
    X["empty"] = np.nan
    m = LogReg(name="logreg_all").fit(X, (X["x"] > 0).astype(int))
    assert "empty" not in m.used_


@pytest.mark.parametrize("name", ["random_forest", "lightgbm", "xgboost"])
def test_tree_models_deterministic_and_train_only(name):
    from soxl_alert.models.baselines import DEFAULT_TREE_PARAMS, TreeModel

    X = frame(400, seed=3)
    y = ((X["x"] + 0.5 * X["rv_20"]) > 0.6).astype(int).to_numpy()
    X.loc[X.index[:20], "rv_20"] = np.nan  # missing values are handled natively
    params = {**DEFAULT_TREE_PARAMS[name]}
    a = TreeModel(name=name, params=params).fit(X.iloc[:300], y[:300])
    b = TreeModel(name=name, params=params).fit(X.iloc[:300], y[:300])
    assert np.array_equal(a.predict_proba(X.iloc[300:]), b.predict_proba(X.iloc[300:]))
    before = a.predict_proba(X.iloc[:300])
    a.predict_proba(X.iloc[300:] * 50)  # scoring other rows must not change the fitted model
    assert np.array_equal(a.predict_proba(X.iloc[:300]), before)
    imp = a.importances()
    assert imp.sum() == pytest.approx(1.0) and set(imp.index) <= set(X.columns)
