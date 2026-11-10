"""Study S4 driver (decision record 31): comparator alerts, the pass rule, attempt rules, the
pinned configuration, and one end-to-end run on SYNTHETIC data (no market data are read here)."""

from __future__ import annotations

import datetime as dt
import json
import math

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT

from soxl_alert.config import load_config
from soxl_alert.develop import attempts as AT
from soxl_alert.develop import s4
from soxl_alert.features.build import build_features
from soxl_alert.labels import regime as RL
from soxl_alert.study import access_log, approvals, integrity
from soxl_alert.study.config import load_study
from soxl_alert.study.errors import StudyRefused

RULE = {
    "delta_min": 0.03,
    "positive_years_min": 5,
    "of_years": 8,
    "bootstrap": {"block": 20, "block_by_target": {"R1": 20, "R2": 40}, "reps": 300, "seed": 1},
    "ci90_lower_above_zero": True,
}
CONFIG = {
    "label": "R1",
    "families": ["logreg"],
    "groups": [],
    "extra_groups": ["ma_slope", "trend_strength"],
    "objective": "p5_lift",
    "stability_penalty": 0.5,
    "trials": 8,
    "startup_trials": 10,
    "calibration_methods": ["none"],
    "r_star": 0.15,
    "seed": 20261110,
}


class _DS:
    """What the driver uses of a dataset: features, specs and the SOXL OHLCV."""

    def __init__(self, ohlcv):
        self.features, self.specs, _ = build_features(ohlcv)
        self.prices = ohlcv


@pytest.fixture(scope="module")
def synthetic():
    """A random walk on business days 2010-03-11 .. 2026-11-03 (not market data)."""
    rng = np.random.default_rng(404)
    idx = pd.bdate_range("2010-03-11", "2026-11-03", name="date")
    n = len(idx)
    close = 20 * np.exp(np.cumsum(rng.normal(0.0003, 0.04, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.03, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.03, n))
    vol = rng.integers(1_000_000, 50_000_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx
    )


@pytest.fixture(scope="module")
def plan():
    return load_study(ROOT, "S4").raw["development_plan"]


@pytest.fixture(scope="module")
def loaded(synthetic, plan):
    cut = synthetic.loc[: plan["roles"]["selection"]["data_last_bar"]]
    cfg = load_config()
    return {t: s4.prepare(_DS(cut), plan, t, "selection", cfg) for t in s4.TARGETS}


# ----------------------------------------------------------------------------- pinned configuration
def test_s4_configuration_matches_the_code_and_the_record(plan):
    cfg = load_study(ROOT, "S4")
    assert integrity.t7_problems(ROOT, cfg) == []
    assert (
        cfg.unblock["decision"] == "D1-B" and str(cfg.unblock["label_outcome_max"]) == "2026-11-03"
    )
    r1, r2 = plan["targets"]["R1"], plan["targets"]["R2"]
    assert (r1["horizon"], r1["confirm"]) == (RL.R1_HORIZON, RL.R1_CONFIRM) == (10, 3)
    assert (r2["horizon"], r2["past"], r2["vol_k"], r2["vol_window"]) == (
        RL.R2_HORIZON,
        RL.R2_PAST,
        RL.R2_VOL_K,
        RL.R2_VOL_WINDOW,
    )
    assert (plan["slope"]["ma"], plan["slope"]["lag"]) == (20, 5)
    assert plan["r_star"] == 0.15 and plan["budget"]["max_attempts_per_target"] == 8
    assert plan["pass_rule"]["delta_min"] == 0.03 and plan["pass_rule"]["positive_years_min"] == 5
    assert plan["pass_rule"]["ci90_lower_above_zero"] is True  # decision record 31 addendum 3
    bs = plan["pass_rule"]["bootstrap"]
    assert bs["block_by_target"] == {"R1": 20, "R2": 40}
    assert (bs["reps"], bs["seed"], bs["interval"]) == (2000, 20261110, 0.9)
    assert bs["kind"] == "non-circular moving block, paired"
    assert s4.pass_rule_for(plan, "R1")["bootstrap"]["block"] == 20
    assert s4.pass_rule_for(plan, "R2")["bootstrap"]["block"] == 40
    assert plan["roles"]["selection"]["outer_years"] == list(range(2016, 2024))
    assert str(plan["roles"]["selection"]["label_outcome_max"]) == "2023-12-29"
    assert plan["roles"]["quasi_independent"]["outer_years"] == [2024, 2025, 2026]
    assert plan["feature_groups"]["extra"] == ["trend_strength", "ma_slope"]
    assert plan["feature_groups"]["companion_only"] == ["mech"]
    assert plan["comparators"]["simple_rules"]["best_rule_min_alert_days"] == 30
    assert plan["targets"]["R1"]["comparator"] == "mechanical"
    assert plan["targets"]["R2"]["comparator"] == "best_of_rules_and_null"  # addendum 3
    assert sorted(plan["comparators"]["random_walk_null"]["scores"]) == sorted(s4.NULL_SCORES)
    assert AT.verify(ROOT, use_git=False, rel=s4.REL) >= 0
    assert access_log.verify(ROOT, "S4", use_git=False) >= 1
    first = json.loads(access_log.log_path(ROOT, "S4").read_text().splitlines()[0])
    assert first["action"] == "development_unblock_recorded"


def test_s4_approvals_and_the_selection_cap():
    """B and F are approved (decision record 31 addendum 3); the firewall still refuses a read past
    the allowed outcome bar, and nothing grants the later approvals."""
    items = {(e["item"], e["decision"]) for e in approvals.entries(ROOT, "S4")}
    assert items == {("B", "approved"), ("F", "approved")}
    for item in "BF":
        approvals.require(ROOT, "S4", item, use_git=False)
    for item in "GHIJKL":
        with pytest.raises(StudyRefused):
            approvals.require(ROOT, "S4", item, use_git=False)
    from soxl_alert.study.context import StudyContext

    with pytest.raises(StudyRefused, match="past it"):
        StudyContext(ROOT, "S4", use_git=False).development_dataset({}, dt.date(2026, 11, 4))


# ----------------------------------------------------------------------------- rows
def test_rows_are_past_the_warmup_known_and_inside_the_cap(loaded, synthetic, plan):
    cap = pd.Timestamp(plan["roles"]["selection"]["label_outcome_max"])
    for target, h in (("R1", 10), ("R2", 20)):
        L = loaded[target]
        rows = L.rows
        assert rows.index[0] == synthetic.index[130]  # warm-up of 130 sessions
        assert set(np.unique(rows.y)) == {0, 1}
        t1 = pd.to_datetime(rows.t1)
        assert (t1 <= cap).all() and t1.max() == synthetic.loc[:cap].index[-1]
        pos = synthetic.index.get_indexer(rows.index)
        assert (synthetic.index[pos + h] == t1.to_numpy()).all()  # t1 is session t+h
        assert len(L.state) == len(rows.y) and L.X.index.equals(rows.index)
        assert L.comp.index.equals(rows.index)
        assert [f.year for f in L.folds] == list(range(2016, 2024))
    assert set(np.unique(loaded["R1"].state)) == {-1.0, 1.0}  # s(t) = 0 is not a sample
    assert list(loaded["R1"].comp.columns) == [
        "rule_cross",
        "rule_div",
        "mech_margin",
        "mech_margin_raw",
        "mech_flip",
    ]
    assert list(loaded["R2"].comp.columns) == [
        "rule_cross",
        "rule_div",
        "r2_null_60",
        "r2_null_252",
    ]


def test_rows_stop_at_the_cap_even_when_later_data_are_present(loaded, synthetic, plan):
    """The selection rows and labels are the same whether or not bars after the cap exist."""
    cfg = load_config()
    cap = dt.date.fromisoformat(str(plan["roles"]["selection"]["label_outcome_max"]))
    lab = RL.regime_labels(synthetic)  # labels that do see 2024-2026
    for target in s4.TARGETS:
        rows, state = s4.rows_for(
            lab, synthetic.index, target, cap, int(cfg["indicators"]["warmup_sessions"])
        )
        cut = loaded[target]
        assert rows.index.equals(cut.rows.index)
        np.testing.assert_array_equal(rows.y, cut.rows.y)
        np.testing.assert_array_equal(state, cut.state)
        assert pd.to_datetime(rows.t1).max() <= pd.Timestamp(cap)


# ----------------------------------------------------------------------------- comparator alerts
def test_score_alert_thresholds_come_from_the_reference_rows_only(loaded):
    L = loaded["R1"]
    score = L.comp["mech_margin"].to_numpy(dtype=float)
    base = s4.score_alerts(score, L.folds, 0.15)
    of = L.folds[3]
    changed = score.copy()
    changed[of.test] = changed[of.test] * 5 + 3  # the outer year itself
    again = s4.score_alerts(changed, L.folds, 0.15)
    assert again[3].threshold == base[3].threshold
    ref = s4.wf.reference_positions(of)
    share = (score[ref] >= base[3].threshold).mean()
    assert 0.10 < share <= 0.15  # at most r* of the reference, by the tie rule
    moved = score.copy()
    moved[ref] += 1.0
    assert s4.score_alerts(moved, L.folds, 0.15)[3].threshold != base[3].threshold
    hole = score.copy()
    hole[of.test[:5]] = np.nan
    assert not s4.score_alerts(hole, L.folds, 0.15)[3].alerts[:5].any()  # NaN never alerts


def test_flag_alerts_are_the_flag_itself(loaded):
    L = loaded["R1"]
    flag = L.comp["mech_flip"].to_numpy(dtype=float)
    out = s4.flag_alerts(flag, L.folds)
    for f in out:
        assert (f.alerts == (flag[f.test] == 1)).all()
    assert 0 < out[0].info["reference_rate"] < 1


def test_the_mechanical_forecast_carries_information_on_a_random_walk(loaded):
    """On a random walk nothing predicts future returns, yet the flat-price projection predicts
    the R1 event: that is why it is the comparator a model has to beat."""
    L = loaded["R1"]
    cf = s4.comparator_folds(L, "R1", 0.15)
    assert set(cf) == {"mech_margin", "mech_margin_raw", "mech_flip", "rule_cross", "rule_div"}
    m = {k: s4.wf.period_metrics(L.rows, v) for k, v in cf.items()}
    assert m["mech_margin"]["precision"] > 1.5 * m["mech_margin"]["base_rate"]
    assert m["mech_flip"]["precision"] > 1.5 * m["mech_flip"]["base_rate"]


def test_the_r2_event_is_predictable_from_known_volatility_on_a_random_walk(loaded):
    """Placebo finding (decision record 31 addendum): the R2 threshold scales with the last 20
    sessions' volatility, so a random walk's event rate depends on known quantities. The
    random-walk null score is the comparator for that arithmetic."""
    L = loaded["R2"]
    cf = s4.comparator_folds(L, "R2", 0.15)
    assert set(cf) == {"rule_cross", "rule_div", "r2_null_60", "r2_null_252"}
    m = {k: s4.wf.period_metrics(L.rows, v) for k, v in cf.items()}
    base = m["rule_cross"]["base_rate"]
    assert max(m[k]["precision"] for k in s4.NULL_SCORES) > base + 0.03
    assert max(m[k]["precision"] for k in s4.NULL_SCORES) > m["rule_cross"]["precision"] + 0.03


def test_pick_comparator():
    def m(p, n):
        return {"precision": p, "alert_days": n}

    r1 = {"mech_margin": m(0.60, 300), "mech_margin_raw": m(0.64, 300), "rule_cross": m(0.9, 300)}
    assert s4.pick_comparator("R1", r1, 30) == "mech_margin_raw"  # the harder mechanical variant
    r1["mech_margin_raw"] = m(0.60, 300)
    assert s4.pick_comparator("R1", r1, 30) == "mech_margin"  # tie: the first listed
    null = {"r2_null_60": m(0.40, 300), "r2_null_252": m(0.45, 20)}
    r2 = {"rule_cross": m(0.30, 280), "rule_div": m(0.50, 12)} | null
    assert s4.pick_comparator("R2", r2, 30) == "rule_cross"  # too few alert days to be eligible
    r2["rule_div"] = m(0.50, 30)
    assert s4.pick_comparator("R2", r2, 30) == "rule_div"
    # the stronger option: the random-walk null scores join the simple rules
    r2["rule_div"] = m(0.35, 30)
    assert s4.pick_comparator("R2", r2, 30, "best_simple_rule") == "rule_div"
    assert s4.pick_comparator("R2", r2, 30, "best_of_rules_and_null") == "r2_null_60"
    with pytest.raises(StudyRefused):
        s4.pick_comparator("R2", r2, 30, "something else")
    with pytest.raises(StudyRefused):
        s4.pick_comparator("R2", {"rule_cross": m(0.3, 5), "rule_div": m(float("nan"), 0)}, 30)


# ----------------------------------------------------------------------------- pass rule
def test_pass_rule_needs_delta_and_positive_years():
    per = 200
    years = np.repeat(np.arange(2016, 2024), per)
    y = np.zeros(per * 8, int)
    y[::5] = 1
    base = np.zeros(per * 8, bool)
    base[::4] = True  # precision 0.2 in every year
    better = base.copy()
    better[::5] = True
    r = s4.paired(y, years, base, better, RULE)
    assert r["positive_years"] == 8 and r["delta"] > 0.03 and r["passed"]
    assert r["ci90"]["lo90"] - 1e-12 <= r["delta"] <= r["ci90"]["hi90"] + 1e-12
    four = base.copy()
    four[: 4 * per : 5] = True  # a large pooled gain in only four years
    r4 = s4.paired(y, years, base, four, RULE)
    assert r4["positive_years"] == 4 and r4["delta"] > 0.03 and not r4["passed"]
    small = base.copy()
    small[5::per] = True  # one more hit a year: positive in every year but below +0.03
    rs = s4.paired(y, years, base, small, RULE)
    assert rs["positive_years"] == 8 and 0 < rs["delta"] < 0.03 and not rs["passed"]
    none = better.copy()
    none[:per] = False  # a year without alerts on one side is never positive
    rn = s4.paired(y, years, base, none, RULE)
    assert rn["years"]["2016"]["diff"] is None and not rn["years"]["2016"]["positive"]
    quiet = base.copy()
    quiet[:per] = False  # ... also when the comparator is the silent side
    rq = s4.paired(y, years, quiet, better, RULE)
    assert rq["years"]["2016"]["diff"] is None and not rq["years"]["2016"]["positive"]
    assert rq["positive_years"] == 7
    silent = s4.paired(y, years, base, np.zeros(per * 8, bool), RULE)
    assert not silent["passed"] and silent["ci90"] is None and math.isnan(silent["delta"])


def test_pass_rule_needs_the_interval_above_zero(monkeypatch):
    """Addendum 3: an otherwise passing attempt fails when the 90% interval reaches 0."""
    per = 200
    years = np.repeat(np.arange(2016, 2024), per)
    y = np.zeros(per * 8, int)
    y[::5] = 1
    base = np.zeros(per * 8, bool)
    base[::4] = True
    better = base | (np.arange(per * 8) % 5 == 0)
    seen = []

    def fake(lo):
        def f(y, a1, a0, block, reps, seed):
            seen.append(block)
            return {"lo90": lo, "hi90": 0.5, "reps_used": reps, "reps_without_alerts": 0}

        return f

    for lo, ok in ((0.001, True), (0.0, False), (-0.01, False)):
        monkeypatch.setattr(s4, "block_bootstrap_diff", fake(lo))
        r = s4.paired(y, years, base, better, RULE)
        assert r["delta"] > 0.03 and r["positive_years"] == 8 and r["passed"] is ok, lo
    off = {**RULE, "ci90_lower_above_zero": False}
    assert s4.paired(y, years, base, better, off)["passed"]  # the old rule, for contrast
    assert seen == [20, 20, 20, 20]
    s4.paired(y, years, base, better, s4.pass_rule_for({"pass_rule": RULE}, "R2"))
    assert seen[-1] == 40  # R2 uses the longer block


def test_by_state_splits_the_rows_without_loss():
    y = np.array([1, 0, 1, 1, 0, 0])
    a = np.array([1, 1, 0, 1, 0, 1], bool)
    state = np.array([1, 1, 1, -1, -1, 0.0])
    out = s4.by_state(y, a, state, "R1")
    assert set(out) == {"up_to_down", "down_to_up"}
    assert out["up_to_down"]["rows"] == 3 and out["up_to_down"]["hits"] == 1
    assert out["down_to_up"]["rows"] == 2 and out["down_to_up"]["precision"] == 1.0
    out2 = s4.by_state(y, a, state, "R2")
    assert set(out2) == {"after_rise", "after_fall"}


def test_rank_correlation_is_taken_within_years():
    years = np.repeat([2016, 2017], 50)
    a = np.concatenate([np.arange(50.0), 1000 + np.arange(50.0)])
    same = s4.rank_corr(a, a.copy(), years)
    assert same["pooled"] == pytest.approx(1.0) and same["by_year"]["2016"] == pytest.approx(1.0)
    b = np.concatenate([np.arange(50.0)[::-1], np.arange(50.0)[::-1]])
    rev = s4.rank_corr(a, b, years)
    assert rev["pooled"] == pytest.approx(-1.0)  # the level shift between years does not count


# ----------------------------------------------------------------------------- attempt rules
def test_validate_config(plan):
    s4.validate_config(CONFIG | {"trials": 40}, plan, "R1")
    bad = [
        {"label": "R2"},  # declared for the other target
        {"extra_groups": ["ma_slope", "mech"]},  # the mechanical group is companion-only
        {"extra_groups": ["squeeze"]},  # an S3 group that is not part of S4
        {"groups": ["volatility", "nope"]},
        {"groups": [], "extra_groups": []},  # no feature group at all
        {"families": ["svm"]},
        {"trials": 41},
        {"startup_trials": 5},
        {"objective": "accuracy"},
        {"r_star": 0.10},
        {"calibration_methods": ["none", "beta"]},
        {"stability_penalty": 0.1},
        {"seed": "x"},
    ]
    for change in bad:
        with pytest.raises(StudyRefused):
            s4.validate_config(CONFIG | change, plan, "R1")


def _log(tmp_path, *entries):
    (tmp_path / "experiments/S4").mkdir(parents=True, exist_ok=True)
    for e in entries:
        AT.append(tmp_path, e, s4.REL)


def _dec(t, n):
    return {"target": t, "n": n, "phase": "declared", "config": CONFIG | {"label": t}}


def _res(t, n, precision, days=200, passed=False, status="COMPLETE"):
    summary = {"precision": precision, "alert_days": days, "passed": passed}
    return {
        "target": t,
        "n": n,
        "phase": "result",
        "status": status,
        "summary": summary if status == "COMPLETE" else None,
    }


def test_status_is_kept_per_target_and_in_order(tmp_path):
    _log(tmp_path, _dec("R1", 1), _res("R1", 1, 0.5), _dec("R2", 1), _res("R2", 1, 0.3))
    assert list(s4.status(tmp_path, "R1")) == [1] and list(s4.status(tmp_path, "R2")) == [1]
    _log(tmp_path, _dec("R1", 2), _dec("R1", 3))  # a second open declaration
    with pytest.raises(StudyRefused):
        s4.status(tmp_path, "R1")


def test_early_stop_after_three_attempts_without_improvement(tmp_path):
    margin = 1.645 * math.sqrt(0.5 * 0.5 / 200)  # about 0.058
    _log(tmp_path, _dec("R1", 1), _res("R1", 1, 0.50))
    _log(tmp_path, _dec("R1", 2), _res("R1", 2, 0.50 + margin - 0.001))  # not enough
    _log(tmp_path, _dec("R1", 3), _res("R1", 3, None, status="FAILED"))  # a failed run counts
    st = s4.early_stop_state(tmp_path, "R1")
    assert st["streak"] == 2 and not st["stopped"] and st["best"][0] == 1
    _log(tmp_path, _dec("R1", 4), _res("R1", 4, 0.50 + margin + 0.001))  # a real improvement
    st = s4.early_stop_state(tmp_path, "R1")
    assert st["streak"] == 0 and st["best"][0] == 4
    for n in (5, 6, 7):
        _log(tmp_path, _dec("R1", n), _res("R1", n, 0.40))
    assert s4.early_stop_state(tmp_path, "R1")["stopped"]
    assert not s4.early_stop_state(tmp_path, "R2")["stopped"]  # the other target is untouched


def _no_git(monkeypatch):
    monkeypatch.setattr(s4.gitutil, "tree_clean", lambda root: True)
    monkeypatch.setattr(s4.gitutil, "committed_and_clean", lambda root, rel: True)
    monkeypatch.setattr(s4.gitutil, "history", lambda root, rel: [])
    monkeypatch.setattr(s4, "code_tree", lambda root=None: "tree")
    monkeypatch.setattr(s4.gitutil, "git", lambda *a: type("R", (), {"stdout": "c\n"})())


def test_declare_rules(tmp_path, monkeypatch, plan):
    monkeypatch.setattr(s4, "plan", lambda root=None: plan)
    _no_git(monkeypatch)
    _log(tmp_path)
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text(json.dumps(CONFIG))
    with pytest.raises(StudyRefused):  # wrong number
        s4.cmd_declare("R1", 2, cfg_file, "r", tmp_path)
    with pytest.raises(StudyRefused):  # the configuration names the other target
        s4.cmd_declare("R2", 1, cfg_file, "r", tmp_path)
    e = s4.cmd_declare("R1", 1, cfg_file, "first", tmp_path)
    assert e["target"] == "R1" and e["config"] == CONFIG and e["reason"] == "first"
    assert e["config_sha256"] == AT.sha(CONFIG)
    with pytest.raises(StudyRefused):  # attempt 1 has no result yet
        s4.cmd_declare("R1", 2, cfg_file, "r", tmp_path)
    prec = 0.3
    for n in range(2, 9):  # each one a real improvement, so no early stop
        AT.append(tmp_path, _res("R1", n - 1, prec, days=100000), s4.REL)
        prec += 0.05
        s4.cmd_declare("R1", n, cfg_file, "r", tmp_path)
    AT.append(tmp_path, _res("R1", 8, 0.9, days=100000), s4.REL)
    with pytest.raises(StudyRefused, match="budget"):
        s4.cmd_declare("R1", 9, cfg_file, "r", tmp_path)


def test_declare_refuses_after_the_early_stop(tmp_path, monkeypatch, plan):
    monkeypatch.setattr(s4, "plan", lambda root=None: plan)
    _no_git(monkeypatch)
    _log(tmp_path, _dec("R1", 1), _res("R1", 1, 0.5))
    for n in (2, 3, 4):
        _log(tmp_path, _dec("R1", n), _res("R1", n, 0.5))
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text(json.dumps(CONFIG))
    with pytest.raises(StudyRefused, match="early stop"):
        s4.cmd_declare("R1", 5, cfg_file, "r", tmp_path)


# ----------------------------------------------------------------------------- end to end
@pytest.mark.parametrize("target", ["R1", "R2"])
def test_end_to_end_on_synthetic_data(tmp_path, monkeypatch, synthetic, plan, target):
    """comparators -> declare -> attempt -> select -> quasi with a tiny search, on a random walk.
    Checks the plumbing and the record files, not any performance figure."""
    monkeypatch.setattr(s4, "plan", lambda root=None: plan)
    _no_git(monkeypatch)
    calls = []

    def fake_dataset(root, cap):
        calls.append(cap)
        return _DS(synthetic.loc[: pd.Timestamp(cap)])

    monkeypatch.setattr(s4, "dataset", fake_dataset)
    _log(tmp_path)
    comp_path = s4.cmd_comparators(target, tmp_path)
    comp = json.loads(comp_path.read_text())
    allowed = s4.MECH_SCORES if target == "R1" else (*s4.RULES, *s4.NULL_SCORES)
    assert comp["pass_comparator"] in allowed
    assert comp["rows"] > 1500 and 0 < comp["base_rate"] < 1
    cfg_file = tmp_path / "c.json"
    cfg_file.write_text(json.dumps(CONFIG | {"label": target}))
    s4.cmd_declare(target, 1, cfg_file, "plumbing", tmp_path)
    entry = s4.cmd_attempt(target, 1, tmp_path)
    assert entry["status"] == "COMPLETE", entry["error"]
    res = json.loads((tmp_path / s4.OUT / "attempts" / f"{target}01" / "result.json").read_text())
    assert res["pass_comparator"] == comp["pass_comparator"]
    assert res["paired"]["attempt"]["rows"] == comp["rows"]
    assert set(res["by_state"]) <= {"up_to_down", "down_to_up", "after_rise", "after_fall"}
    assert entry["summary"]["passed"] == res["paired"]["passed"]
    block = 20 if target == "R1" else 40  # addendum 3
    assert f"90% interval lower end > 0 (block {block})" in res["paired"]["rule"]
    if res["paired"]["passed"]:
        assert res["paired"]["ci90"]["lo90"] > 0
    if target == "R1":
        r1 = res["r1"]
        assert -1 <= r1["rank_corr"]["pooled"] <= 1
        assert {"mech_only", "attempt_plus_mech", "paired"} <= set(r1["increment"])
        assert "increment_over_mech_only" in entry["summary"]
        assert r1["matched_rate"]["model"]["alert_days"] >= 0
        assert not any("mech" in c for f in res["folds"] for c in f["info"]["spec"]["columns"])
    else:
        assert res["r2"]["always_no_reversal"]["accuracy"] == pytest.approx(1 - comp["base_rate"])
        best_null = max(comp["comparators"][k]["precision"] for k in s4.NULL_SCORES)
        assert res["r2"]["delta_vs_random_walk_null"] == pytest.approx(
            res["paired"]["attempt"]["precision"] - best_null
        )
        assert "delta_vs_random_walk_null" in entry["summary"]
    assert all(c == dt.date(2023, 12, 29) for c in calls)  # nothing past the selection cap so far
    with pytest.raises(StudyRefused):  # a second run of the same attempt
        s4.cmd_attempt(target, 1, tmp_path)
    cand = json.loads(s4.cmd_select(target, tmp_path).read_text())
    if not res["paired"]["passed"]:
        assert cand["status"] == "NO_CANDIDATE"
        with pytest.raises(StudyRefused, match="no candidate"):
            s4.cmd_quasi(target, tmp_path)
        assert all(c == dt.date(2023, 12, 29) for c in calls)  # the quasi period was never read
        # force a candidate to exercise the single quasi-independent scoring
        lines = [json.loads(x) for x in AT.lines(tmp_path, s4.REL)]
        (tmp_path / s4.REL).write_text("")
        for e in lines:
            e.pop("utc"), e.pop("prev")
            if e["phase"] == "result":
                e["summary"]["passed"] = True
            AT.append(tmp_path, e, s4.REL)
        cand = json.loads(s4.cmd_select(target, tmp_path).read_text())
    assert cand["status"] == "CANDIDATE" and cand["candidate"]["attempt"] == 1
    assert cand["candidate"]["pass_comparator"] == comp["pass_comparator"]
    q = json.loads(s4.cmd_quasi(target, tmp_path).read_text())
    assert calls[-1] == dt.date(2026, 11, 3)
    assert "fourth use" in q["limitation"]
    assert set(q["candidate"]["by_year"]) == {"2024", "2025", "2026"}
    assert isinstance(q["adoption_recommended"], bool)
    assert q["pass_comparator"] == comp["pass_comparator"]
    with pytest.raises(StudyRefused, match="already"):  # one scoring only
        s4.cmd_quasi(target, tmp_path)
