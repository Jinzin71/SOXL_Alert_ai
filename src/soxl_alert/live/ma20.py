"""The '20-day line arithmetic' line of the live briefing (decision record 32).

The S4 R1 mechanical projection, shown as arithmetic: if every future close equalled today's, on
which session would the 5-session slope of SMA20 (the E-band center) turn the other way and stay
so for three sessions? The computation is S4's (``features.regime.projected_flip``); nothing is
re-implemented. It is NOT a forecast and never feeds a stage, threshold, calibration or model; on
live data it runs as the allowed descriptive computation ``ma20_arithmetic``.
"""

from __future__ import annotations

import math

import pandas as pd

from soxl_alert.features.regime import projected_flip
from soxl_alert.live import guard

NAME = "ma20_arithmetic"
HORIZON = 10
DIRECTION = {1: "상승 중", -1: "하락 중", 0: "보합"}
TURN = {1: "하락 전환", -1: "상승 전환"}
NOTE = (
    "가격이 앞으로 오늘 종가와 같다고 가정한 20일선(SMA20 = E밴드 중심) 5일 기울기의 계산이다. "
    "예측 모델이 아니며 경보 단계에 쓰지 않는다."
)
# S4 selection period 2016-2023 (experiments/S4/selection/comparators_R1.json, decision record 32).
PAST = {
    "source": "experiments/S4/selection/comparators_R1.json (S4 selection period, outer years "
    "2016-2023; reports/s4_regime_study.md)",
    "rows": 2002,
    "base_rate": 0.271,
    "mech_margin": {
        "precision": 0.816,
        "alert_days": 304,
        "definition": "top 15% of the projected margin score (alert rate r* = 15%); the comparator "
        "S4 models failed to beat",
    },
    "flip_forecast": {
        "precision": 0.736,
        "days": 432,
        "hits": 318,
        "definition": "the line's 'n일 뒤 전환' (F(t) = 1, its own alert rate 21.6%): share of "
        "days with an actual R1 event",
    },
    "no_flip_forecast": {
        "accuracy": 0.857,
        "days": 1570,
        "correct": 1345,
        "definition": "the line's '10일 안 전환 없음' (F(t) = 0): share of days with no R1 event",
    },
}


def compute(close: pd.Series) -> dict | None:
    """Today's (last row's) state and projected flip; None while B(t) is undefined."""
    guard.allow_descriptive(NAME, close)
    pf = projected_flip(close)
    s = pf["state"].iloc[-1]
    if not math.isfinite(s):
        return None
    state = int(s)
    first = pf["first"].iloc[-1]
    n = int(first) if state != 0 and first > 0 else None
    info = {
        "state": state,
        "direction": DIRECTION[state],
        "flip_days": n,
        "phrase": phrase(state, n),
        "turn_price_level": turn_price_level(close, state),
    }
    info["line"] = line(info)
    return info


def turn_price_level(close: pd.Series, state: int) -> dict | None:
    """Reference only (decision record 36; never in the message): for each of the next 10
    sessions t+j, the mean of the 5 closes that leave the slope's sum that day (t+j-24..t+j-20,
    the ``tail`` of ``indicators.slope.slope_basis``). With a flat price C from t+5 on, B(t+j) has
    the sign of C - that mean; the 3-session confirmation of the flip rule needs more."""
    if state == 0:
        return None
    c = close.to_numpy(dtype=float)
    n = len(c)
    means = []
    for j in range(1, HORIZON + 1):
        lo, hi = n - 1 + j - 24, n - 1 + j - 20
        if lo < 0:
            return None
        means.append({"j": j, "mean": round(float(c[lo : hi + 1].mean()), 2)})
    vals = [m["mean"] for m in means]
    level = min(vals) if state < 0 else max(vals)
    return {
        "level": level,
        "rule": (
            "하락 중: 가격이 이 값(앞으로 10일 동안 빠져나갈 20일 전 5일 평균의 최저값)보다 높게 "
            "유지되어야 기울기가 양(+)이 될 수 있다"
            if state < 0
            else "상승 중: 가격이 이 값(앞으로 10일 동안 빠져나갈 20일 전 5일 평균의 최고값)보다 "
            "낮게 유지되어야 기울기가 음(-)이 될 수 있다"
        ),
        "last_close": round(float(c[-1]), 2),
        "window_means": means,
        "note": "참고값. 메시지에 쓰지 않으며 전환 판정(3거래일 연속)의 조건 전부는 아니다",
    }


def phrase(state: int, n: int | None) -> str | None:
    if state == 0:
        return None
    if n is None:
        return f"가격이 그대로면 {HORIZON}일 안 전환 없음"
    return f"가격이 그대로면 {n}일 뒤 {TURN[state]}"


def line(info: dict) -> str:
    """The message line (decision record 36): the assumed-path phrase only with a flip."""
    s = info["state"]
    if s == 0:
        return "20일선: 보합"
    if info["flip_days"] is None:
        return f"20일선: {DIRECTION[s]}"
    return f"20일선: {DIRECTION[s]} · {phrase(s, info['flip_days'])} (산술, 예측 아님)"


def llm_item(info: dict) -> dict:
    """The LLM input item: the present direction always; the flip (phrase and flip_days) only when
    one is projected (decision record 36). A phrase is quoted verbatim or not at all (record 33)."""
    out = {"name": "20일선 산술", "direction": info["direction"]}
    if info.get("flip_days") is not None and info.get("phrase"):
        out["flip_days"] = info["flip_days"]
        out["phrase"] = info["phrase"]
    return out


def record(info: dict | None) -> dict:
    """The result JSON's ``ma20_arithmetic``."""
    if info is None:
        return {"available": False, "reason": "fewer than 25 closes", "note": NOTE}
    return {**info, "available": True, "horizon": HORIZON, "note": NOTE, "past": PAST}
