"""The live swing line, its log fields and its scoring (decision record 37)."""

import numpy as np
import pandas as pd

from soxl_alert.live import guard, livelog, swing


def bars(n=300, seed=5):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2025-01-02", periods=n, name="date")
    close = 40 * np.exp(np.cumsum(rng.normal(0, 0.04, n)))
    high = close * (1 + rng.uniform(0, 0.03, n))
    low = close * (1 - rng.uniform(0, 0.03, n))
    return pd.DataFrame(
        {"open": close, "high": high, "low": low, "close": close, "volume": 1e6}, index=idx
    )


def test_line_has_the_requested_form():
    info = {
        "conditions": {"swing_c1": False, "swing_c2": True, "swing_c3": True},
        "verdict": "2/3 충족",
        "sma60_distance_pct": 38,
    }
    assert swing.line(info) == (
        "스윙 조건: 2/3 충족 (볼린저 하단 복귀 ✗ · RSI 과매도 교차 ✓ · Sto 침체권 교차 ✓)"
        " · 60일선 +38%"
    )
    info["sma60_distance_pct"] = -4
    assert swing.line(info).endswith("· 60일선 -4%")


def test_compute_respects_the_warm_up_and_the_guard():
    b = bars()
    assert swing.compute(b.iloc[:130]) is None  # inside the 130-session warm-up
    info = swing.compute(guard.mark_live(b.copy()))  # live data: an allowed descriptive name
    assert info["count"] == sum(info["conditions"].values())
    assert info["verdict"] == f"{info['count']}/3 충족"
    assert info["line"].startswith("스윙 조건: ")
    assert swing.NAME in guard.DESCRIPTIVE
    assert swing.log_fields(info)["swing_count"] == info["count"]
    assert swing.log_fields(None) == dict.fromkeys(
        ("swing_c1", "swing_c2", "swing_c3", "swing_count")
    )
    items = swing.llm_items(info)
    assert items[0] == {"name": "스윙 판정", "value": info["verdict"]}
    assert any(x["name"] == "중기 추세선과의 거리" for x in items)


def test_scoring_writes_each_horizon_once(tmp_path):
    log = tmp_path / "log.jsonl"
    b = bars(60)
    d0, d1 = str(b.index[30].date()), str(b.index[50].date())
    livelog.append(log, {"kind": "brief", "date": d0, "swing_count": 2})
    livelog.append(log, {"kind": "brief", "date": d1, "swing_count": 0})
    livelog.append(log, {"kind": "brief", "date": d1, "swing_count": None})  # left out
    added = livelog._score_swing(log, b)
    assert sorted((e["date"], e["horizon"]) for e in added) == [
        (d0, 5),
        (d0, 10),
        (d0, 20),
        (d1, 5),
    ]  # d1 + 10 and + 20 do not exist yet
    e = next(x for x in added if x["date"] == d0 and x["horizon"] == 10)
    c = b["close"]
    assert e["return"] == round(float(c.iloc[40] / c.iloc[30] - 1), 6)
    assert livelog._score_swing(log, b) == []  # once
    rep = livelog._swing_summary(livelog.entries(log))
    assert rep["scored"] == {"h5": 2, "h10": 1, "h20": 1}
    assert rep["by_count"]["2"]["h10"]["days"] == 1
    assert rep["by_count"]["2"]["h10"]["status"] == "서술용"  # under 30 samples
    livelog.verify(log)
