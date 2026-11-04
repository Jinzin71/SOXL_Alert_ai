"""End-to-end Phase 3 evaluation on synthetic data (real pipeline, no real prices)."""

import datetime as dt
import json

import pandas as pd
import pytest
from test_features import series_frame

from soxl_alert.features.build import availability_violations, build_features
from soxl_alert.features.dataset import Dataset
from soxl_alert.labels.events import LabelScenario, all_labels
from soxl_alert.research.periods import ResearchPeriods, development_mask
from soxl_alert.validation.evaluate import evaluate_target
from soxl_alert.validation.splits import walk_forward_years

CFG = {
    "test_years": [2014, 2015],
    "logreg_C": 1.0,
    "bootstrap_reps": 30,
    "bootstrap_block": 10,
    "seed": 7,
}


@pytest.fixture(scope="module")
def ds():
    idx = pd.bdate_range("2011-01-03", "2016-12-30", name="date")
    soxl = series_frame(idx, 11, vol=0.04)
    feats, specs, disabled = build_features(soxl)
    sc = [LabelScenario("bv", "barrier", "vol", vol_k=1.5, vol_window=20)]
    labels = all_labels(soxl, sc, [1, 3])
    periods = ResearchPeriods(dt.date(2016, 6, 1), embargo_sessions=3, warmup_sessions=130)
    dev = development_mask(feats.index, labels["bv__h3__t1"], periods)
    return Dataset(
        feats,
        specs,
        disabled,
        labels,
        dev,
        sc,
        [1, 3],
        availability_violations(feats.index, {}, specs),
        periods,
        {},
        soxl,
    )


def test_evaluate_runs_and_stays_in_development(ds):
    r = evaluate_target(ds, "bv", 3, "up", CFG)
    assert r["test_period"][1] < "2016-01-01"
    assert set(r["models"]) == {
        "naive",
        "rule_chart",
        "rule_vol",
        "logreg_chart",
        "logreg_all",
        "random_forest",
        "lightgbm",
        "xgboost",
    }
    for f in r["folds"]:
        assert f["purged"] == 3 and f["train"][1] < f["test"][0]
    m = r["models"]["naive"]
    assert m["alerts"]["n_alerts"] == 0  # a constant predictor cannot rank, so it never alerts
    assert r["n_test"] == sum(f["n_test"] for f in r["folds"])


def test_evaluate_is_deterministic(ds):
    a = evaluate_target(ds, "bv", 1, "down", CFG)
    b = evaluate_target(ds, "bv", 1, "down", CFG)
    # JSON so that NaN (e.g. precision with no alerts) compares equal to itself
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def test_test_year_inside_oos_is_refused(ds):
    late = Dataset(**{**ds.__dict__, "periods": ResearchPeriods(dt.date(2015, 6, 1), 3, 130)})
    late.dev_mask = pd.Series(True, index=ds.features.index)  # pretend the mask was bypassed
    late.dev_mask.iloc[:130] = False
    with pytest.raises(AssertionError, match="final OOS"):
        evaluate_target(late, "bv", 1, "up", CFG)


def test_walk_forward_years_purges_and_orders():
    idx = pd.bdate_range("2012-01-02", "2015-12-31")
    t1 = pd.Series(idx, index=idx).shift(-5).dropna()
    idx = idx[: len(t1)]
    folds = walk_forward_years(idx, t1, [2014, 2015])
    for f in folds:
        assert f.train.max() < f.test.min() and f.test.min() - len(f.train) == 5
    with pytest.raises(ValueError):
        walk_forward_years(idx, t1, [2030])


def test_adjudication_checks_its_criterion(ds):
    from soxl_alert.agents.adjudicate import adjudicate_one, candidate_model

    p3 = {
        "bv__h3__up": {
            "models": {
                "naive": {"pr_auc": 0.1},
                "rule_vol": {"pr_auc": 0.2},
                "logreg_all": {"pr_auc": 0.3},
                "lightgbm": {"pr_auc": 0.25},
            }
        }
    }
    cfg = {**CFG, "tree_params": None}
    p = {
        "id": "quant-1",
        "role": "quant",
        "target": {"scenario": "bv", "horizon": 3, "direction": "up"},
        "features": ["rsi", "rv_20"],
        "model_family": "logreg",
        "parameters": {"C": 0.5},
        "acceptance_criterion": {
            "metric": "pr_auc",
            "baseline": "best_phase3",
            "min_delta": -1.0,
            "require_ci_above_zero": False,
            "max_ece": None,
            "min_years_better": None,
        },
    }
    m = candidate_model(p)
    assert m.columns == ("rsi", "rv_20") and m.C == 0.5
    r = adjudicate_one(ds, cfg, p3, p)
    assert r["baseline"] == "logreg_all" and r["checks"]["min_delta"] and r["passed"]
    assert r["test_rows_end"] < "2016-01-01"
    strict = {**p, "acceptance_criterion": {**p["acceptance_criterion"], "min_delta": 5.0}}
    assert adjudicate_one(ds, cfg, p3, strict)["passed"] is False
