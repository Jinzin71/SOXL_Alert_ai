"""The '20-day line arithmetic' line of the live briefing (decision record 32): the S4 R1 flat-price
projection reused as a statement of arithmetic, never a forecast. Same values as S4, the message
forms, the guard, the JSON figures, and the live-log scoring and report. No network."""

import datetime as dt
import json

import numpy as np
import pandas as pd
import pytest
from test_live_briefing import cfg, kinds, mock_market, ok_post, root, run  # noqa: F401

from soxl_alert.features import regime as FR
from soxl_alert.indicators.slope import slope_sign
from soxl_alert.labels import regime as LR
from soxl_alert.live import brief as LB
from soxl_alert.live import guard, livelog
from soxl_alert.live import ma20 as M


def walk(n=600, seed=3):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-02", periods=n, name="date")
    return pd.Series(30 * np.exp(np.cumsum(rng.normal(0, 0.04, n))), index=idx)


# ----------------------------------------------------------------------------- same as S4
def test_values_are_the_s4_mechanical_projection():
    c = walk()
    d = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})
    mech, _ = FR.build_regime_features(d)
    s = slope_sign(c)
    seen = set()
    for t in range(30, len(c), 3):
        info = M.compute(c.iloc[: t + 1])
        assert info["state"] == int(s.iloc[t])
        first = mech["mech_first_flip"].iloc[t]
        if info["state"] == 0:
            assert np.isnan(first) and info["flip_days"] is None
            continue
        expect = None if first == 11 else int(first)
        assert info["flip_days"] == expect, t
        seen.add(expect is None)
    assert seen == {True, False}  # both outcomes exercised


def test_projected_flip_is_the_function_s4_uses():
    c = walk()
    d = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})
    mech, _ = FR.build_regime_features(d)
    pf = FR.projected_flip(c)
    known = mech["mech_flip"].notna()
    assert ((pf["first"] > 0) == (mech["mech_flip"] == 1))[known].all()
    first = pf["first"].where(pf["first"] > 0, 11)
    assert (first[known] == mech["mech_first_flip"][known]).all()


def test_the_forecast_equals_the_r1_label_when_prices_do_stay_flat():
    c = walk()
    for t in range(40, 560, 23):
        flat = c.iloc[: t + 1].tolist() + [c.iloc[t]] * 12
        path = pd.Series(flat, index=pd.bdate_range("2020-01-02", periods=len(flat)))
        lab = LR.slope_flip_labels(path).iloc[t]
        info = M.compute(c.iloc[: t + 1])
        if info["state"] == 0:
            continue
        assert (info["flip_days"] is not None) == bool(lab["y"]), t
        if info["flip_days"] is not None:
            assert info["flip_days"] == lab["first"]


def _find(predicate, seeds=range(40)):
    for seed in seeds:
        c = walk(500, seed)
        pf = FR.projected_flip(c)
        for t in range(30, len(c)):
            if predicate(c, pf, t):
                return c.iloc[: t + 1]
    raise AssertionError("no such case in the random walks")


def test_boundary_start_on_t_plus_8_counts_and_t_plus_9_does_not():
    c8 = _find(lambda c, pf, t: pf["first"].iloc[t] == 8)
    info = M.compute(c8)
    assert info["flip_days"] == 8 and "8일 뒤" in info["line"]

    def late(c, pf, t):  # the opposite sign holds on t+9 and t+10 only (no run inside t+1..t+8)
        if pf["first"].iloc[t] != 0 or pf["state"].iloc[t] == 0 or np.isnan(pf["state"].iloc[t]):
            return False
        proj = FR.projected_basis(c.iloc[: t + 1]).iloc[-1]
        s = pf["state"].iloc[t]
        return bool(np.sign(proj[9]) == -s and np.sign(proj[10]) == -s)

    info9 = M.compute(_find(late))
    # decision record 36: without a flip the line is the direction alone; the phrase stays in JSON
    assert info9["flip_days"] is None and "10일 안 전환 없음" in info9["phrase"]
    assert info9["line"] == f"20일선: {info9['direction']}"


# ----------------------------------------------------------------------------- message forms
def test_lines():
    down = {"state": -1, "flip_days": 3}
    assert M.line(down) == "20일선: 하락 중 · 가격이 그대로면 3일 뒤 상승 전환 (산술, 예측 아님)"
    up = {"state": 1, "flip_days": None}  # decision record 36: no flip -> the direction only
    assert M.line(up) == "20일선: 상승 중"
    assert M.line({"state": -1, "flip_days": None}) == "20일선: 하락 중"
    assert M.line({"state": 0, "flip_days": None}) == "20일선: 보합"


def test_flat_prices_read_level_and_short_history_gives_nothing():
    flat = pd.Series(25.0, index=pd.bdate_range("2020-01-02", periods=60))
    info = M.compute(flat)
    assert info["state"] == 0 and info["direction"] == "보합" and info["phrase"] is None
    assert info["line"] == "20일선: 보합"
    assert M.compute(flat.iloc[:20]) is None  # B(t) needs 25 closes


def test_llm_item_and_json_figures():
    info = M.compute(_find(lambda c, pf, t: pf["first"].iloc[t] == 3 and pf["state"].iloc[t] < 0))
    assert M.llm_item(info) == {
        "name": "20일선 산술",
        "direction": "하락 중",
        "flip_days": 3,
        "phrase": "가격이 그대로면 3일 뒤 상승 전환",
    }
    level = M.llm_item({"state": 0, "direction": "보합", "flip_days": None, "phrase": None})
    assert level == {"name": "20일선 산술", "direction": "보합"}  # 36: direction only
    past = M.PAST
    assert past["mech_margin"]["precision"] == 0.816 and past["base_rate"] == 0.271
    assert past["flip_forecast"]["precision"] == 0.736
    assert past["no_flip_forecast"]["accuracy"] == 0.857
    assert "예측 모델이 아니" in M.NOTE


def test_the_published_figures_match_the_s4_comparator_file():
    from conftest import ROOT

    c = json.loads((ROOT / "experiments/S4/selection/comparators_R1.json").read_text())
    f, mm = c["comparators"]["mech_flip"], c["comparators"]["mech_margin"]
    assert round(mm["precision"], 3) == M.PAST["mech_margin"]["precision"]
    assert round(c["base_rate"], 3) == M.PAST["base_rate"]
    assert round(f["precision"], 3) == M.PAST["flip_forecast"]["precision"]
    neg, miss = f["rows"] - f["alert_days"], f["events"] - f["hits"]
    assert round(1 - miss / neg, 3) == M.PAST["no_flip_forecast"]["accuracy"]
    assert M.PAST["no_flip_forecast"]["days"] == neg


# ----------------------------------------------------------------------------- guard
def test_guard_admits_the_arithmetic_and_still_refuses_training():
    assert "ma20_arithmetic" in guard.DESCRIPTIVE
    c = guard.mark_live(walk().to_frame("close"))["close"]
    with guard.live_session():
        assert M.compute(c) is not None
        from soxl_alert.alerting import tiers

        with pytest.raises(guard.LiveDataMisuse):
            tiers.threshold([0.1, 0.2], 0.15)


# ----------------------------------------------------------------------------- brief
def test_brief_shows_the_line_under_the_regime_line_and_keeps_the_stage(root, cfg):  # noqa: F811
    res = run(root, cfg)
    lines = res["message"].splitlines()
    i = next(k for k, x in enumerate(lines) if x.startswith("국면: "))
    assert lines[i + 1].startswith("20일선: ")
    out = json.loads(open(res["json"]).read())
    a = out["ma20_arithmetic"]
    assert a["line"] == lines[i + 1] and a["past"] == M.PAST and a["note"] == M.NOTE
    assert "0.816" not in res["message"] and "0.736" not in res["message"]
    assert out["final_stage"] == out["horizons"]["3d"]["status"]


def test_message_without_arithmetic_is_unchanged():
    alert = {"as_of": "2026-11-06", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    msg = LB.message(alert, {}, None, {"valid": False, "code": "disabled"})
    assert "20일선" not in msg


# ----------------------------------------------------------------------------- live log
def test_brief_line_records_the_arithmetic_and_it_is_scored_once(root, cfg):  # noqa: F811
    log = root / livelog.REL
    d0 = dt.datetime(2026, 10, 22, 22, 30, tzinfo=dt.UTC)
    run(
        root,
        cfg,
        now=d0,
        send=True,
        market=mock_market(last=dt.date(2026, 10, 22)),
        post=ok_post([]),
    )
    b = next(e for e in livelog.entries(log) if e["kind"] == "brief")
    assert b["ma20_state"] in (-1, 0, 1) and "ma20_flip_days" in b
    run(root, cfg, send=True, post=ok_post([]))  # 2026-11-06: ten sessions later exist
    outs = [e for e in livelog.entries(log) if e["kind"] == "outcome_ma20"]
    assert [o["date"] for o in outs] == ["2026-10-22"]
    o = outs[0]
    from soxl_alert.live import data as D

    frames, _ = D.load(root)
    lab = LR.slope_flip_labels(frames["soxl"]["close"]).loc[pd.Timestamp("2026-10-22")]
    if b["ma20_state"] == 0:
        assert o["y"] is None
    else:
        assert o["y"] == int(lab["y"]) and o["predicted_flip_days"] == b["ma20_flip_days"]
        actual = None if np.isnan(lab["first"]) else int(lab["first"])
        assert o["actual_flip_days"] == actual
        both = actual is not None and b["ma20_flip_days"] is not None
        assert o["flip_days_error"] == (actual - b["ma20_flip_days"] if both else None)
    run(root, cfg, send=True, post=ok_post([]))
    assert kinds(root).count("outcome_ma20") == 1
    assert livelog.verify(log) == len(livelog.entries(log))


def _log_with(tmp_path, rows):
    log = tmp_path / "log.jsonl"
    for d, s, n, y, actual in rows:
        b = {"kind": "brief", "date": d, "stage": "NORMAL", "alert": False}
        livelog.append(log, b | {"ma20_state": s, "ma20_flip_days": n})
        livelog.append(
            log,
            {
                "kind": "outcome_ma20",
                "date": d,
                "state": s,
                "predicted_flip_days": n,
                "y": y,
                "actual_flip_days": actual,
                "flip_days_error": None if (n is None or actual is None) else actual - n,
            },
        )
    return log


def test_report_summarises_the_arithmetic_and_waits_for_30(tmp_path):
    rows = [
        ("2026-01-02", -1, 3, 1, 4),
        ("2026-01-05", -1, 2, 1, 2),
        ("2026-01-06", 1, 5, 0, None),
        ("2026-01-07", 1, None, 0, None),
        ("2026-01-08", 1, None, 1, 6),
        ("2026-01-09", 0, None, None, None),
    ]
    rep = livelog.report(_log_with(tmp_path, rows))["ma20_arithmetic"]
    f, nf, err = rep["flip_forecast"], rep["no_flip_forecast"], rep["flip_days_error"]
    assert (f["days"], f["hits"], f["precision"]) == (3, 2, 2 / 3)
    assert (nf["days"], nf["correct"], nf["accuracy"]) == (2, 1, 0.5)
    assert err["count"] == 2 and err["mean"] == 0.5 and err["by_value"] == {"0": 1, "1": 1}
    assert rep["level_days"] == 1
    assert f["status"] == nf["status"] == err["status"] == "서술용"
    many = [(f"2026-02-{i:02d}", -1, 2, 1, 2) for i in range(1, 29)] + [
        (f"2026-03-{i:02d}", -1, 2, 0, None) for i in range(1, 3)
    ]
    rep2 = livelog.report(_log_with(tmp_path / "b", many))["ma20_arithmetic"]
    assert rep2["flip_forecast"]["days"] == 30 and rep2["flip_forecast"]["status"] == "OK"
    rep3 = livelog.report(_log_with(tmp_path / "c", many[:29]))["ma20_arithmetic"]
    assert rep3["flip_forecast"]["days"] == 29 and rep3["flip_forecast"]["status"] == "서술용"


def test_a_brief_is_scored_only_once_session_t_plus_10_exists(tmp_path):
    idx = pd.bdate_range("2026-01-02", periods=60, name="date")
    c = pd.Series(np.linspace(30, 40, 60), index=idx)
    soxl = pd.DataFrame({"open": c, "high": c, "low": c, "close": c})
    log = tmp_path / "log.jsonl"
    for d in (idx[-11], idx[-10]):
        b = {"kind": "brief", "date": str(d.date()), "stage": "NORMAL", "alert": False}
        livelog.append(log, b | {"ma20_state": 1, "ma20_flip_days": None})
    from conftest import ROOT

    from soxl_alert.features.dataset import load_scenarios

    scs, _ = load_scenarios(ROOT / "config/label_scenarios.yaml")
    added = livelog.score_pending(log, soxl, scs)
    assert [a["date"] for a in added if a["kind"] == "outcome_ma20"] == [str(idx[-11].date())]
    assert added[-1]["t1"] == str(idx[-1].date()) and added[-1]["y"] == 0
