"""Phase 5: nested walk-forward, calibration, controls and OOS protection (synthetic data)."""

import ast
import datetime as dt

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT
from sklearn.metrics import average_precision_score
from test_features import series_frame

from soxl_alert.features.build import availability_violations, build_features
from soxl_alert.features.dataset import Dataset
from soxl_alert.labels.events import LabelScenario, all_labels
from soxl_alert.optimize import calibration as C
from soxl_alert.optimize import controls as K
from soxl_alert.optimize import nested as N
from soxl_alert.optimize import scoring as S
from soxl_alert.optimize.targets import Target, target_rows
from soxl_alert.research.periods import ResearchPeriods, development_mask
from soxl_alert.validation.splits import leaks

PCFG = {
    "outer_years": [2015],
    "inner_years": 2,
    "optuna": {
        "trials": 3,
        "startup_trials": 2,
        "timeout_s": 300,
        "seed": 1,
        "families": ["logreg"],
        "stability_penalty": 0.5,
    },
    "calibration_methods": ["none", "platt", "isotonic"],
    "alert_rate_multipliers": [0.5, 1.0],
    "bootstrap_reps": 30,
    "bootstrap_block": 10,
    "permutations": 3,
    "permutation_min_shift": 50,
    "random_subsets": 2,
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


def test_fast_ap_equals_sklearn_with_ties():
    rng = np.random.default_rng(0)
    for _ in range(20):
        y = rng.integers(0, 2, 300)
        p = np.round(rng.random(300), 1)  # many ties
        assert S.fast_ap(y, p) == pytest.approx(average_precision_score(y, p), abs=1e-12)


def test_any_target_is_up_or_down_and_stays_in_development(ds):
    up = target_rows(ds, Target("U", "bv", 3, "up"))
    dn = target_rows(ds, Target("D", "bv", 3, "down"))
    an = target_rows(ds, Target("A", "bv", 3, "any"))
    assert (an.index == up.index).all() and (an.index == dn.index).all()
    assert (an.y == np.maximum(up.y, dn.y)).all()
    amb = (an.cls == "ambiguous").to_numpy()
    assert (an.y[amb] == 1).all()
    assert an.index.max() < pd.Timestamp(ds.periods.final_oos_start)


def test_nested_inner_rows_precede_the_outer_year_and_are_purged(ds):
    rows = target_rows(ds, Target("U", "bv", 3, "up"))
    folds = N.nested_folds(rows, [2015], 2)
    of = folds[0]
    first_test = rows.index[of.test[0]]
    assert first_test.year == 2015
    # outer training rows end (label window included) before the outer year starts
    assert (rows.t1.iloc[of.train] < first_test).all()
    idx = rows.index[of.train]
    t1 = rows.t1.loc[idx]
    assert [idx[f.test[0]].year for f in of.inner] == [2013, 2014]
    for f in of.inner:
        assert idx[f.train].max() < idx[f.test[0]]
        assert leaks(idx, t1, f) == 0


def test_calibration_selection_and_ranges():
    rng = np.random.default_rng(1)
    p = rng.random(600)
    y = (rng.random(600) < p**2).astype(int)  # miscalibrated: true rate p^2
    years = np.repeat([2013, 2014, 2015], 200)
    best, scores = C.select(p, y, years)
    assert best in ("platt", "isotonic") and scores[best] < scores["none"]
    for m in C.SIMPLEST_FIRST:
        q = C.Calibrator(m).fit(p, y).transform(p)
        assert q.min() >= 0 and q.max() <= 1
    # identical scores: the simplest method wins
    tied, _ = C.select(np.full(600, 0.3), (rng.random(600) < 0.3).astype(int), years, ("none",))
    assert tied == "none"


def test_holm_and_bh_by_hand():
    assert S.holm([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])
    # BH: sorted 0.01, 0.02, 0.04 -> 0.03, 0.03, 0.04
    assert S.bh([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.03])


def test_lagged_vix_shifts_only_vix_by_one_session():
    idx = pd.bdate_range("2020-01-01", periods=5)
    X = pd.DataFrame({"vix": [1.0, 2, 3, 4, 5], "rsi": [9.0, 8, 7, 6, 5]}, index=idx)
    L = K.lagged_vix(X)
    assert L["vix"].tolist()[1:] == [1.0, 2, 3, 4] and np.isnan(L["vix"].iloc[0])
    assert (L["rsi"] == X["rsi"]).all()


def test_search_is_deterministic_and_logs_every_trial(ds, tmp_path):
    rows = target_rows(ds, Target("U", "bv", 3, "up"))
    of = N.nested_folds(rows, [2015], 2)[0]
    out = []
    for i in range(2):
        spec, ev, info = N.search(
            N.aligned(ds.features, rows), rows.y, of, ds.specs, PCFG, 5, tmp_path / f"t{i}.csv"
        )
        out.append((spec.config, info["best_value"]))
        log = pd.read_csv(tmp_path / f"t{i}.csv")
        assert len(log) == info["n_trials"] == PCFG["optuna"]["trials"]
        assert "state" in log and "pr_auc_2013" in log
    assert out[0] == out[1]


def test_run_target_and_controls_end_to_end(ds):
    rows = target_rows(ds, Target("U", "bv", 3, "up"))
    folds = N.nested_folds(rows, [2015], 2)
    X = N.aligned(ds.features, rows)
    spec = N.ModelSpec(
        "space",
        {
            "family": "logreg",
            "groups": ["rsi"],
            "params": {"C": 1.0},
            "columns": tuple(s.name for s in ds.specs if s.group == "rsi"),
        },
    )

    def choose(of, i):
        return spec, N.inner_eval(spec, X, rows.y, of), {"fixed": True}

    res = N.run_target(rows, X, folds, PCFG, choose, lambda: [])
    f = res["folds"][0]
    assert len(f["raw"]) == len(f["cal"]) == len(folds[0].test)
    assert f["calibration"]["method"] in C.SIMPLEST_FIRST
    # refitting the chosen spec reproduces the stored raw predictions
    again = N.refit_outer(rows, X, folds, res)
    assert np.allclose(again, f["raw"])
    perm = K.permutation(rows, X, folds, res, PCFG, 3)
    assert len(perm["permuted"]) == 3 and 0 < perm["p"] <= 1
    rs = K.random_subsets(rows, X, folds, res, PCFG, 3)
    assert rs["feature_counts_per_fold"] == [len(spec.columns)]
    assert K.vix(rows, X, folds, res, PCFG, 3) is None  # no VIX features used


def test_phase5_never_touches_the_final_evaluation_token():
    for path in (ROOT / "src" / "soxl_alert" / "optimize").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        names |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        assert "FINAL_EVALUATION_TOKEN" not in names, path
        assert "final_oos_rows" not in names, path


def test_phase5_config_is_bounded():
    from soxl_alert.config import load_config

    p = load_config()["phase5"]
    assert p["optuna"]["trials"] <= 40 and p["optuna"]["timeout_s"] <= 900
    assert max(p["outer_years"]) < 2024
    assert p["agent_calls_max"] <= 1
    assert set(p["optuna"]["families"]) <= {"logreg", "random_forest", "lightgbm", "xgboost"}


def test_unaligned_features_are_refused(ds):
    """The bug of run P5-20261104T071706Z: fold positions index the target rows, so passing the
    full feature frame (which starts 130 warm-up sessions earlier) silently shifted features."""
    rows = target_rows(ds, Target("U", "bv", 3, "up"))
    folds = N.nested_folds(rows, [2015], 2)
    assert ds.features.index[0] < rows.index[0]  # the fixture has warm-up rows too
    spec = N.ModelSpec(
        "space", {"family": "logreg", "groups": [], "params": {"C": 1.0}, "columns": ("rsi",)}
    )
    with pytest.raises(ValueError, match="aligned"):
        N.run_target(rows, ds.features, folds, PCFG, lambda of, i: (spec, {}, {}), lambda: [])
    with pytest.raises(ValueError, match="aligned"):
        N.inner_eval(spec, ds.features, rows.y, folds[0])


def test_outer_predictions_equal_a_fit_by_date(ds):
    """Independent check by dates, not positions: the nested outer prediction equals a model
    fitted on the features and labels of the outer training dates."""
    from soxl_alert.models.baselines import LogReg

    rows = target_rows(ds, Target("U", "bv", 3, "up"))
    folds = N.nested_folds(rows, [2015], 2)
    X = N.aligned(ds.features, rows)
    cols = tuple(s.name for s in ds.specs if s.group == "rsi")
    spec = N.ModelSpec(
        "space", {"family": "logreg", "groups": ["rsi"], "params": {"C": 1.0}, "columns": cols}
    )
    res = N.run_target(
        rows,
        X,
        folds,
        PCFG,
        lambda of, i: (spec, N.inner_eval(spec, X, rows.y, of), {}),
        lambda: [],
    )
    of = folds[0]
    train_dates, test_dates = rows.index[of.train], rows.index[of.test]
    y = pd.Series(rows.y, index=rows.index)
    m = LogReg(columns=cols, C=1.0).fit(ds.features.loc[train_dates], y.loc[train_dates])
    direct = m.predict_proba(ds.features.loc[test_dates])
    assert np.allclose(direct, res["folds"][0]["raw"])


@pytest.mark.skipif(
    not (ROOT / "reports" / "phase3_baselines.json").exists()
    or not (ROOT / "data" / "store_manifest.json").exists(),
    reason="store or Phase 3 results not available",
)
def test_nested_outer_step_reproduces_phase3_on_real_data():
    """On the real data the outer step of a fixed logreg_all equals Phase 3's yearly
    walk-forward PR-AUC for every outer year (same folds, same model)."""
    import json

    from soxl_alert.config import load_config
    from soxl_alert.features.dataset import build_dataset
    from soxl_alert.optimize.targets import targets_from_config
    from soxl_alert.validation import metrics as M

    cfg = load_config()
    ds = build_dataset(cfg)
    t = targets_from_config(cfg)["T2"]
    rows = target_rows(ds, t)
    folds = N.nested_folds(rows, cfg["phase5"]["outer_years"], 3)
    X = N.aligned(ds.features, rows)
    spec = N.ModelSpec(
        "space", {"family": "logreg", "groups": [], "params": {"C": 1.0}, "columns": ()}
    )
    raw = N.refit_outer(
        rows,
        X,
        folds,
        {"folds": [{"spec": {"kind": "space", "config": spec.config}} for _ in folds]},
    )
    p3 = json.loads((ROOT / "reports" / "phase3_baselines.json").read_text())["results"]
    start = 0
    for of in folds:
        p = raw[start : start + len(of.test)]
        start += len(of.test)
        expect = p3[t.key]["by_year"][str(of.year)]["logreg_all"]
        assert M.pr_auc(rows.y[of.test], p) == pytest.approx(expect, abs=1e-9)
