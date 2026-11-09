"""Study S3 driver: paired bootstrap, the improvement rule and the attempt-order rules."""

from __future__ import annotations

import numpy as np
import pytest

from soxl_alert.develop import attempts as AT
from soxl_alert.develop import s3
from soxl_alert.develop.wf import FoldOut
from soxl_alert.study.errors import StudyRefused

PLAN = {
    "improvement": {
        "delta_min": 0.03,
        "positive_years_min": 5,
        "of_years": 8,
        "bootstrap": {"block": 20, "reps": 300, "seed": 1},
    },
    "budget": {"max_attempts_per_target": 6},
    "baseline_config": {"groups": ["volatility", "volume"], "note": "x"},
    "targets": {"A": {"label": ["barrier_vol", 3, "any"]}},
}


class _Rows:
    def __init__(self, y):
        self.y = np.asarray(y, int)


def _folds(alerts, years, per):
    out = []
    for i, yr in enumerate(years):
        t = np.arange(i * per, (i + 1) * per)
        a = np.asarray(alerts[t], bool)
        out.append(FoldOut(yr, t, a.astype(float), 0.5, a, 10, {}))
    return out


def test_bootstrap_of_identical_alerts_is_zero():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 500)
    a = rng.random(500) < 0.2
    b = s3.block_bootstrap_diff(y, a, a, 20, 200, 3)
    assert b["lo90"] == b["hi90"] == 0.0
    assert b["reps_used"] + b["reps_without_alerts"] == 200


def test_bootstrap_contains_the_point_difference_and_is_seeded():
    rng = np.random.default_rng(1)
    y = (rng.random(2000) < 0.15).astype(int)
    a0 = rng.random(2000) < 0.15
    a1 = a0 | ((y == 1) & (rng.random(2000) < 0.5))
    p = lambda a: (a & (y == 1)).sum() / a.sum()  # noqa: E731
    d = p(a1) - p(a0)
    b1 = s3.block_bootstrap_diff(y, a1, a0, 20, 500, 7)
    assert b1["lo90"] < d < b1["hi90"] and b1["lo90"] > 0
    assert b1 == s3.block_bootstrap_diff(y, a1, a0, 20, 500, 7)


def test_paired_rule_needs_delta_and_positive_years():
    years = list(range(2016, 2024))
    per = 100
    y = np.zeros(per * 8, int)
    y[::5] = 1  # every 5th row an event
    base = np.zeros_like(y, bool)
    base[::4] = True  # precision 0.2 in every year
    better = base.copy()
    better[::5] = True  # adds hits in every year
    r = s3.paired(_Rows(y), _folds(base, years, per), _folds(better, years, per), PLAN)
    assert r["positive_years"] == 8 and r["delta"] > 0.03 and r["improved"]
    # a gain in only four years is not an improvement even with a large pooled delta
    four = base.copy()
    four[: 4 * per : 5] = True
    r4 = s3.paired(_Rows(y), _folds(base, years, per), _folds(four, years, per), PLAN)
    assert r4["positive_years"] == 4 and not r4["improved"]
    # a year without alerts on either side never counts as positive
    none = better.copy()
    none[:per] = False
    rn = s3.paired(_Rows(y), _folds(base, years, per), _folds(none, years, per), PLAN)
    assert rn["years"]["2016"]["diff"] is None and not rn["years"]["2016"]["positive"]


def test_paired_refuses_different_rows():
    y = np.zeros(200, int)
    a = np.ones(200, bool)
    f0 = _folds(a, [2016, 2017], 100)
    f1 = [FoldOut(2016, np.arange(100, 200), a[:100].astype(float), 0.5, a[:100], 1, {})]
    with pytest.raises(AssertionError):
        s3.paired(_Rows(y), f0, f1, PLAN)


def _log(tmp_path, *entries):
    (tmp_path / "experiments/S3").mkdir(parents=True, exist_ok=True)
    for e in entries:
        AT.append(tmp_path, e, s3.REL)


def _dec(t, n, groups):
    return {"target": t, "n": n, "phase": "declared", "config": {"extra_groups": groups}}


def _res(t, n, improved):
    return {"target": t, "n": n, "phase": "result", "status": "COMPLETE",
            "summary": {"improved": improved, "precision": 0.3}}  # fmt: skip


def test_status_order_and_improved_groups(tmp_path):
    _log(
        tmp_path,
        _dec("A", 1, ["squeeze"]),
        _res("A", 1, True),
        _dec("B", 1, ["squeeze"]),
        _res("B", 1, False),
        _dec("A", 2, ["ohlc_vol"]),
        _res("A", 2, True),
    )
    assert s3.improved_groups(tmp_path, "A") == ["squeeze", "ohlc_vol"]
    assert s3.improved_groups(tmp_path, "B") == []
    assert AT.verify(tmp_path, use_git=False, rel=s3.REL) == 6


def test_status_refuses_a_second_open_declaration(tmp_path):
    _log(tmp_path, _dec("A", 1, ["squeeze"]), _dec("A", 2, ["ohlc_vol"]))
    with pytest.raises(StudyRefused):
        s3.status(tmp_path, "A")


def test_declare_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(s3, "plan", lambda root=None: PLAN)
    monkeypatch.setattr(s3.gitutil, "tree_clean", lambda root: True)
    monkeypatch.setattr(s3, "code_tree", lambda root=None: "tree")
    monkeypatch.setattr(s3.gitutil, "git", lambda *a: type("R", (), {"stdout": "c\n"})())
    _log(tmp_path)
    with pytest.raises(StudyRefused):  # wrong number
        s3.cmd_declare("A", 2, ["squeeze"], "r", tmp_path)
    with pytest.raises(StudyRefused):  # unknown group
        s3.cmd_declare("A", 1, ["volatility"], "r", tmp_path)
    with pytest.raises(StudyRefused):  # combined before two improvements
        s3.cmd_declare("A", 1, ["squeeze", "ohlc_vol"], "r", tmp_path)
    e = s3.cmd_declare("A", 1, ["squeeze"], "r", tmp_path)
    assert e["config"]["extra_groups"] == ["squeeze"] and "note" not in e["config"]
    assert e["config"]["groups"] == ["volatility", "volume"]
    for n in range(2, 7):
        AT.append(tmp_path, _res("A", n - 1, False), s3.REL)
        s3.cmd_declare("A", n, ["money_flow"], "r", tmp_path)
    AT.append(tmp_path, _res("A", 6, False), s3.REL)
    with pytest.raises(StudyRefused):  # budget of six
        s3.cmd_declare("A", 7, ["money_flow"], "r", tmp_path)
