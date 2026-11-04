import numpy as np
import pandas as pd
import pytest

from soxl_alert.labels.events import LabelScenario, all_labels, make_labels

FIXED = LabelScenario("f", "close", "fixed", fixed={1: 0.05, 2: 0.05})
BARRIER = LabelScenario("b", "barrier", "fixed", fixed={1: 0.05, 2: 0.05})


def ohlc(close, high=None, low=None):
    idx = pd.bdate_range("2024-01-02", periods=len(close), name="date")
    c = pd.Series(close, index=idx, dtype=float)
    h = pd.Series(high if high is not None else close, index=idx, dtype=float)
    lo = pd.Series(low if low is not None else close, index=idx, dtype=float)
    return pd.DataFrame({"open": c, "high": h, "low": lo, "close": c})


def test_close_to_close_hand_computed():
    lab = make_labels(ohlc([100, 105, 99.75, 100, 100]), FIXED, 1)
    # 100->105 = +5% up; 105->99.75 = -5% down; 99.75->100 normal; 100->100 normal; last unknown
    assert list(lab["cls"].iloc[:4]) == ["up", "down", "normal", "normal"]
    assert np.isnan(lab["up"].iloc[-1]) and pd.isna(lab["cls"].iloc[-1])
    assert lab["t1"].iloc[0] == lab.index[1] and pd.isna(lab["t1"].iloc[-1])


def test_unknown_future_is_never_normal():
    lab = make_labels(ohlc([100.0] * 6), FIXED, 2)
    assert lab["cls"].iloc[-2:].isna().all()
    assert (lab["cls"].iloc[:4] == "normal").all()


def test_barrier_first_touch_and_same_day_ambiguity():
    close = [100, 100, 100, 100, 100, 100]
    high = [100, 106, 100, 100, 104, 100]
    low = [100, 100, 94, 100, 94, 100]
    lab = make_labels(ohlc(close, high, low), BARRIER, 2)
    # t0: day1 high 106 (up first), day2 low 94 (down later) -> up, both touched
    assert lab["cls"].iloc[0] == "up" and lab["up"].iloc[0] == 1 and lab["down"].iloc[0] == 1
    assert lab["first_up"].iloc[0] == 1 and lab["first_down"].iloc[0] == 2
    # t1: day2 low 94 only -> down
    assert lab["cls"].iloc[1] == "down"
    # t2: day4 has high 104 (< 5%) and low 94 -> down at k=2
    assert lab["cls"].iloc[2] == "down" and lab["first_down"].iloc[2] == 2
    close2 = [100, 100, 100]
    lab2 = make_labels(ohlc(close2, [100, 106, 100], [100, 94, 100]), BARRIER, 1)
    assert (
        lab2["cls"].iloc[0] == "ambiguous" and lab2["up"].iloc[0] == 1 and lab2["down"].iloc[0] == 1
    )


def test_label_depends_only_on_its_window():
    rng = np.random.default_rng(3)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.04, 80)))
    base = ohlc(c, c * 1.02, c * 0.98)
    vol = LabelScenario("v", "barrier", "vol", vol_k=1.5, vol_window=10)
    for sc in (FIXED, BARRIER, vol):
        a = make_labels(base, sc, 2)
        shocked = base.copy()
        shocked.iloc[50:] *= 3.0  # rewrite everything from row 50
        b = make_labels(shocked, sc, 2)
        cols = ["up", "down", "cls", "threshold"]
        pd.testing.assert_frame_equal(a.iloc[:48][cols], b.iloc[:48][cols])  # windows end <= row 49


def test_vol_threshold_is_known_at_t():
    rng = np.random.default_rng(5)
    c = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, 60))))
    sc = LabelScenario("v", "close", "vol", vol_k=2.0, vol_window=20)
    full = make_labels(ohlc(c.to_numpy()), sc, 3)["threshold"]
    part = make_labels(ohlc(c.iloc[:40].to_numpy()), sc, 3)["threshold"]
    pd.testing.assert_series_equal(full.iloc[:40], part)
    sigma = np.log(c).diff().iloc[1:21].std(ddof=1)
    assert full.iloc[20] == pytest.approx(2.0 * sigma * np.sqrt(3))


def test_all_labels_columns():
    out = all_labels(ohlc([100.0] * 10), [FIXED, BARRIER], [1, 2])
    assert "f__h1__cls" in out and "b__h2__first_up" in out and "f__h2__t1" in out


def imported_modules(module) -> set[str]:
    import ast

    tree = ast.parse(open(module.__file__, encoding="utf-8").read())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
    return names


def test_label_module_does_not_import_features():
    import soxl_alert.labels.events as ev

    assert not any(m.startswith("soxl_alert.features") for m in imported_modules(ev))
