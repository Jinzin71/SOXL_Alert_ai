"""Decision record 38: the bear alert (dp_indicator_lab A2:minhold10), its message lines, the
signal file and the live-log fields."""

import csv
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from soxl_alert.data import calendar as cal
from soxl_alert.live import bear_alert as BA
from soxl_alert.live import guard, livelog, telegram

FIX = Path(__file__).parent / "fixtures" / "alert_vectors"
ROWS = list(csv.DictReader((FIX / "a2_minhold10_2011_latest.csv").open(encoding="utf-8")))


def _frame(dates, closes):
    df = pd.DataFrame(
        {"close": closes, "close_raw": closes},
        index=pd.DatetimeIndex(pd.to_datetime(dates), name="date"),
    )
    return guard.mark_live(df)


def _vector_frame():
    # the bar of each row is asof_bar_date; the last row's bar is the final one
    return _frame([r["asof_bar_date"] for r in ROWS], [float(r["qqq_close"]) for r in ROWS])


# ----------------------------------------------------------------------------- answer vectors
def test_states_equal_the_answer_vectors():
    st = BA.states(
        [r["asof_bar_date"] for r in ROWS], [float(r["qqq_close"]) for r in ROWS], "2026-12-01"
    )
    # the vectors start in 2011 with 2010 bars behind them; the port starts cold, so compare
    # after the warm-up and one full hold (75 bars): earlier states depend on bars not in the file
    start = BA.LOOKBACK + BA.HOLD
    same = sum(s["state"] == r["state"] for s, r in zip(st[start:], ROWS[start:], strict=True))
    n = len(ROWS) - start
    assert same == n, f"{n - same} of {n} sessions differ"
    for s, r in zip(st[start:], ROWS[start:], strict=True):
        assert s["valid_for_session"] == r["valid_for_session"]
        assert str(s["trigger"]) == r["trigger"] and s["hold_sessions_left"] == int(
            r["hold_sessions_left"]
        )
        assert s["lower_band"] == pytest.approx(float(r["lower_band_sma20x0.95"]), abs=2e-6)
    research = [
        (s["state"] == "ON", r["research_state_on"])
        for s, r in zip(st[start:], ROWS[start:], strict=True)
        if r["research_state_on"]
    ]
    assert all(str(a) == b for a, b in research)


def test_compute_on_dates_equals_the_vectors():
    df = _vector_frame()
    by_bar = {r["asof_bar_date"]: r for r in ROWS}
    for d in [r["asof_bar_date"] for r in ROWS][200::97] + ["2026-11-30"]:
        info = BA.compute(df, dt.date.fromisoformat(d))
        r = by_bar[d]
        assert (
            info["state"] == r["state"] and info["valid_for_session"] == r["valid_for_session"]
        ), d


def test_the_last_vector_day_matches_the_package_example():
    info = BA.compute(_vector_frame(), dt.date(2026, 11, 30))
    assert info["state"] == "ON" and info["since"] == "2026-11-20" and info["days_on"] == 7
    assert info["hold_sessions_left"] == 3 and info["valid_for_session"] == "2026-12-01"
    assert info["margin_pct"] == pytest.approx(0.046674, abs=1e-6)


# ----------------------------------------------------------------------------- lookahead
def _path(n=400, seed=3):
    days = [d.date() for d in cal.sessions(dt.date(2023, 1, 3), dt.date(2026, 11, 30))][:n]
    c = 300 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.02, n)))
    return days, c


def test_prefix_invariance_and_future_change_invariance():
    days, c = _path()
    full = _frame([str(d) for d in days], c)
    for k in (80, 150, 260, 399):
        a = BA.compute(full, days[k])
        b = BA.compute(full.iloc[: k + 1], days[k])
        changed = full.copy()
        changed.iloc[k + 1 :, :] *= 0.5
        e = BA.compute(guard.mark_live(changed), days[k])
        assert a == b == e, k


def test_warmup_unknown_and_hold():
    days, c = _path()
    df = _frame([str(d) for d in days], c)
    assert BA.compute(df, days[40])["state"] == "WARMUP"
    assert BA.compute(df.drop(df.index[200]), days[220])["state"] == "UNKNOWN"  # a missing session
    assert BA.compute(df, days[-1] + dt.timedelta(days=1))["state"] == "UNKNOWN"  # no bar for as_of
    closes = [100.0] * 70 + [90.0] + [100.0] * 15
    st = BA.states([str(d) for d in days[:86]], closes, "x")
    assert [s["state"] for s in st[70:81]] == ["ON"] * 10 + ["OFF"]
    assert st[64]["state"] == "OFF" and st[63]["state"] == "WARMUP"


def test_the_guard_admits_only_the_named_computation():
    assert BA.NAME in guard.DESCRIPTIVE


# ----------------------------------------------------------------------------- lines and file
def test_lines_and_the_transition_line():
    days, _ = _path(90)
    closes = [100.0] * 70 + [90.0] + [100.0] * 19
    df = _frame([str(d) for d in days], closes)
    on = BA.compute(df, days[70])
    assert on["transition"] == "on" and BA.transition_line(on).startswith("▶ 하락장 경고 켜짐")
    assert BA.line(on).startswith(
        f"하락장 경고({days[71]:%m/%d}): 켜짐 ("
    ) and BA.DISCLAIMER in BA.line(on)
    assert "1거래일째" in BA.line(on) and "최소 유지 9거래일 남음" in BA.line(on)
    off = BA.compute(df, days[80])
    assert (
        off["transition"] == "off"
        and BA.transition_line(off) == "▶ 하락장 경고 해제 (다음 거래일부터)"
    )
    assert "꺼짐 (QQQ 종가 밴드 대비 " in BA.line(off)
    assert BA.transition_line(BA.compute(df, days[75])) is None
    assert "반등" not in BA.line(off) and BA.REBOUND_LINE == "반등 신호: 없음 (검증 통과 신호 없음)"


def test_signal_file_schema_and_no_overwrite(tmp_path):
    info = BA.compute(_vector_frame(), dt.date(2026, 11, 30))
    p = tmp_path / "signals" / "bear_rebound.json"
    assert BA.write_signal(p, info, "2026-12-01T00:00:00+00:00")
    doc = json.loads(p.read_text(encoding="utf-8"))
    schema = json.loads((FIX / "alert_signal_schema.json").read_text(encoding="utf-8"))
    assert set(schema["required"]) <= set(doc) and set(
        schema["properties"]["bear"]["required"]
    ) <= set(doc["bear"])
    assert doc["rebound"] is None and len(doc["history"]) == 10 and doc["bear"]["state"] == "ON"
    try:
        import jsonschema
    except ImportError:
        pass
    else:
        jsonschema.validate(doc, schema)
    before = p.read_bytes()
    assert not BA.write_signal(p, None, "x")  # a failed computation
    assert not BA.write_signal(p, {"state": "UNKNOWN"}, "x")  # an unknown state
    assert p.read_bytes() == before and not list(p.parent.glob("*.tmp"))


# ----------------------------------------------------------------------------- whole brief
def test_a_whole_brief_shows_the_lines_writes_the_file_and_logs(tmp_path):
    import test_live_briefing as T

    from soxl_alert.config import load_config

    root = T.root.__wrapped__(tmp_path)
    sent = []
    res = T.run(root, load_config(), send=True, post=T.ok_post(sent))
    assert res["status"] == "BRIEFED" and res["sent"]
    lines = res["message"].splitlines()
    i = next(k for k, x in enumerate(lines) if x.startswith("하락장 경고"))
    assert lines[i - 1].startswith("스윙 조건: ") and lines[i + 1] == BA.REBOUND_LINE
    assert len(res["message"]) <= telegram.MAX_CHARS
    sig = root / "live" / ".." / BA.SIGNAL_REL
    log = root / livelog.REL
    sig = log.parent.parent / BA.SIGNAL_REL
    assert res["signal_file"] == str(sig) and sig.exists()
    doc = json.loads(sig.read_text(encoding="utf-8"))
    assert doc["asof_session"] == res["as_of"] and doc["rebound"] is None
    b = [e for e in livelog.entries(log) if e["kind"] == "brief"][-1]
    assert b["bear_state"] == doc["bear"]["state"] and b["bear_signal_written"] is True
    out = json.loads(Path(res["json"]).read_text(encoding="utf-8"))
    assert out["bear_alert"]["available"] and out["bear_alert"]["detector"] == BA.DETECTOR
    assert "bear" not in json.dumps(out["llm_input"] or {})  # not in the AI debate input
    rep = livelog.report(log)["bear_alert"]
    assert rep["briefed_with_state"] == 1 and rep["rebound"].startswith("none")


def test_a_dry_run_never_touches_the_published_file(tmp_path):
    import test_live_briefing as T

    from soxl_alert.config import load_config

    root = T.root.__wrapped__(tmp_path)
    pub = root / BA.SIGNAL_REL
    pub.parent.mkdir(parents=True)
    pub.write_text("previous")
    res = T.run(root, load_config(), send=False, signals_path=pub)
    assert res["status"] == "BRIEFED" and pub.read_text() == "previous"
    assert res["signal_file"].endswith("dryrun/bear_rebound.json")
