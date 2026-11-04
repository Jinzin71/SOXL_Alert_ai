"""Phase 6-2..6-4: tier thresholds, episodes, paired bootstrap, look-ahead and OOS isolation."""

import ast
import math

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT

from soxl_alert.alerting import episodes as E
from soxl_alert.alerting import tiers as TI
from soxl_alert.features.build import pct_rank

TIERS = {"high_alert": 0.5, "warning": 1.0, "watch": 2.0}


def test_threshold_without_ties_is_exact():
    ref = np.arange(100, dtype=float)
    for q in (0.05, 0.10, 0.15, 0.30):
        t = TI.threshold(ref, q)
        assert (ref >= t).sum() == math.floor(q * 100)
    # 0.15 * 20 is 3.0000000000000004 in floating point: still 3
    assert (np.arange(20.0) >= TI.threshold(np.arange(20.0), 0.15)).sum() == 3


def test_threshold_ties_never_exceed_q_and_max_ties_give_inf():
    ref = np.array([1, 2, 3, 4, 5, 5, 5, 5, 6, 7], float)
    t = TI.threshold(ref, 0.3)  # 3 allowed; >=5 would be 6 rows -> move up to 6
    assert t == 6 and (ref >= t).sum() == 2
    assert TI.threshold(np.array([1, 2, 9, 9, 9], float), 0.4) == math.inf
    assert TI.threshold(np.array([1.0, 2.0]), 0.1) == math.inf  # floor(0.2) = 0 allowed


def test_tiers_are_disjoint_exhaustive_and_alert_rate_is_r_on_reference():
    rng = np.random.default_rng(0)
    ref = rng.normal(size=1000)
    for r in (0.05, 0.10, 0.15):
        thr = TI.thresholds(ref, r, TIERS)
        assert thr["high_alert"] >= thr["warning"] >= thr["watch"]
        tier = TI.assign(ref, thr)
        counts = {c: int((tier == c).sum()) for c in TI.NAMES}
        assert sum(counts.values()) == len(ref)
        assert TI.alert_rate(tier) == pytest.approx(math.floor(r * 1000) / 1000)
        assert counts[TI.HIGH_ALERT] == math.floor(r / 2 * 1000)
        assert (TI.is_alert(tier) == (ref >= thr["warning"])).all()


def test_boundary_goes_up_and_nan_is_abstain_outside_the_denominator():
    thr = {"high_alert": 3.0, "warning": 2.0, "watch": 1.0}
    tier = TI.assign([3.0, 2.0, 1.0, 0.5, np.nan], thr)
    assert tier.tolist() == [TI.HIGH_ALERT, TI.WARNING, TI.WATCH, TI.NORMAL, TI.ABSTAIN]
    assert TI.alert_rate(tier) == pytest.approx(2 / 4)


def test_episodes_hand_example_with_duplicate():
    alert = np.array([1, 1, 0, 1, 0, 0, 1, 1, 1, 0], bool)
    y = np.array([0, 1, 1, 1, 0, 0, 0, 1, 0, 0])
    m = E.episode_metrics(alert, y, np.zeros(10))
    # episodes (0-1), (3), (6-8); clusters (1-3), (7). Episode (3) only re-hits cluster (1-3).
    assert m["episodes"] == 3 and m["clusters"] == 2
    assert m["episode_precision"] == pytest.approx(2 / 3)
    assert m["episode_precision_incl_duplicates"] == 1.0
    assert m["duplicate_episodes"] == 1 and m["cluster_recall"] == 1.0
    assert m["clusters_hit_by_several_episodes"] == 1
    assert m["episode_len_max"] == 3


def test_episodes_split_at_group_boundary():
    alert = np.ones(4, bool)
    assert E.runs(alert, [2016, 2016, 2017, 2017]) == [(0, 1), (2, 3)]
    m = E.episode_metrics(alert, np.array([0, 1, 1, 0]), [2016, 2016, 2017, 2017])
    assert m["episodes"] == 2 and m["clusters"] == 2 and m["episode_precision"] == 1.0


def test_vol_rank_does_not_look_ahead():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(size=400))
    a = pct_rank(x, 252)
    y = x.copy()
    y.iloc[300:] = rng.normal(size=100) * 10
    b = pct_rank(y, 252)
    assert a.iloc[:300].equals(b.iloc[:300])
    assert a.iloc[:251].isna().all() and a.iloc[251:].notna().all()


def test_paired_bootstrap_is_paired():
    from soxl_alert.alerting.rates import Study
    from soxl_alert.optimize.scoring import block_indices

    st = Study.__new__(Study)
    st.p6 = {"bonferroni_m": 6}
    rng = np.random.default_rng(2)
    y = rng.integers(0, 2, 500)
    a = rng.random(500) < 0.1
    idx = block_indices(500, 200, 20, 3)
    b = st.boot(y, {"a": a, "b": a.copy(), "none": np.zeros(500, bool)}, [("a", "b")], idx)
    d = b["diff"]["a-b"]
    assert d["lo"] == d["hi"] == d["lo_bonferroni"] == 0.0
    assert b["replicates_without_alerts"]["none"] == 200
    assert b["precision"]["a"]["lo_bonferroni"] <= b["precision"]["a"]["lo"]


def test_phase6_never_touches_the_final_evaluation_token():
    for path in (ROOT / "src" / "soxl_alert" / "alerting").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        names |= {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        assert "FINAL_EVALUATION_TOKEN" not in names, path
        assert "final_oos_rows" not in names, path


real_data = pytest.mark.skipif(
    not (ROOT / "data" / "store_manifest.json").exists()
    or not list((ROOT / "experiments" / "phase5").glob("P5-20261104T124536Z-*/search/T7.json")),
    reason="store or Phase 5 run not available",
)


@real_data
def test_reference_distribution_precedes_outer_year_and_ignores_outer_data():
    from soxl_alert.alerting.rates import Study, perturb_oos
    from soxl_alert.config import load_config
    from soxl_alert.features.dataset import build_dataset

    cfg = load_config()
    ds = build_dataset(cfg)
    st = Study(ROOT, cfg, ds)
    d = st.target("T7")
    assert d["max_reproduction_diff"] <= 1e-9
    for p in d["per"]:
        assert p["ref_last_date"] < p["first_outer_date"] and p["inner_folds_ok"]
    # thresholds use the reference only: replacing outer scores leaves them unchanged
    _, thr = st.tiers_for(d, "model", 0.10)
    for p in d["per"]:
        p["model"] = np.zeros_like(p["model"])
    _, thr2 = st.tiers_for(d, "model", 0.10)
    assert thr == thr2
    # the perturbed copy keeps development rows (OOS values are not read here)
    pd_ = perturb_oos(ds)
    dev = ds.dev_mask.to_numpy()
    assert pd_.features[dev].equals(ds.features[dev])
    assert pd_.labels[dev].equals(ds.labels[dev])


def test_mid_rank_percentile_handles_ties():
    ref = np.sort(np.array([0.0] * 90 + list(range(1, 11)), float))
    v = np.zeros(5)
    lo, hi = np.searchsorted(ref, v, "left"), np.searchsorted(ref, v, "right")
    # all-zero outer values sit in the middle of the training zeros, not at the bottom
    assert np.median((lo + hi) / 2 / len(ref)) == pytest.approx(0.45)
