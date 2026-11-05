"""Pilot kernels on synthetic inputs (timing code checks; nothing is recorded)."""

import math
from pathlib import Path

import numpy as np
import pytest

from experiments.phase8c.dg import forbidden_check
from experiments.phase8c.generator import plan_check
from experiments.phase8c.pilot import kernels as pk
from experiments.phase8c.pilot import run_pilot


def test_static_check_clean():
    assert forbidden_check.check_package(Path(pk.__file__).resolve().parent) == []


def test_no_decision_import():
    import ast

    allowed = {
        "..exact_truth.kernels",
        "..generator",
        ".",
        "numpy",
        "scipy.signal",
        "scipy.stats",
        "hashlib",
        "json",
        "statistics",
        "time",
        "pathlib",
        "math",
    }
    for f in (run_pilot.__file__, pk.__file__):
        tree = ast.parse(Path(f).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                mod = "." * node.level + (node.module or "")
                assert mod in allowed, mod
            elif isinstance(node, ast.Import):
                assert all(a.name in allowed for a in node.names)


def test_mbb_and_sb_shapes_and_means():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(504)
    m = pk.mbb_means(x, 40, 300, rng)
    s = pk.sb_means(x, 20, 300, rng)
    assert m.shape == (300,) and s.shape == (300,)
    assert abs(m.mean() - x.mean()) < 0.1 and abs(s.mean() - x.mean()) < 0.1
    full = pk.mbb_means(x, 504, 3, rng)
    assert np.allclose(full, x.mean())


def test_lrv_white_noise():
    rng = np.random.default_rng(2)
    x = rng.standard_normal(20000)
    lo, hi = pk.lrv_bartlett_bounds(x, 5)
    assert lo < x.mean() < hi and abs((hi - lo) / 2 / 1.645 - 1 / math.sqrt(20000)) < 2e-4


def test_refuses_without_approval(monkeypatch, tmp_path):
    p = tmp_path / "a.json"
    p.write_text('{"entries": []}')
    monkeypatch.setattr(run_pilot, "APPROVALS", p)
    with pytest.raises(SystemExit):
        run_pilot.refuse_unless_approved(plan_check.load_plan())
