"""The swing line of the live briefing (decision record 37).

Today's C1-C3 (``features.swing``) and their count, with the 60-day line distance as reference.
A statement of three deterministic conditions, run on live data as the allowed descriptive
computation ``swing_conditions``. It never feeds a stage, T7, threshold, calibration or model.
"""

from __future__ import annotations

import math

import pandas as pd

from soxl_alert.features.swing import CONDITIONS, NAMES_KO, build_swing_features
from soxl_alert.live import guard

NAME = "swing_conditions"
HORIZONS = (5, 10, 20)
NOTE = (
    "볼린저(20, 2.0)·RSI(14, 9)·Slow Sto(12, 5, 5)의 최근 3거래일 조건 충족 여부다. 서술 판정이며 "
    "경보 단계와 T7에 쓰지 않는다. 60일선 거리는 참고 정보다."
)


def _num(x) -> float | None:
    return None if x is None or not math.isfinite(float(x)) else float(x)


def compute(ohlcv: pd.DataFrame, chart: dict | None = None, warmup: int = 130) -> dict | None:
    """Today's (last row's) swing state; None inside the warm-up or while any condition is
    undefined."""
    guard.allow_descriptive(NAME, ohlcv)
    if len(ohlcv) <= warmup:
        return None
    frame, _ = build_swing_features(ohlcv, chart)
    row = frame.iloc[-1]
    if any(_num(row[c]) is None for c in CONDITIONS):
        return None
    met = {c: bool(row[c]) for c in CONDITIONS}
    dist = _num(row["sma60_distance"])
    slope = _num(row["sma60_slope_sign"])
    width_rank = _num(row["bb_band_width_rank_252"])
    info = {
        "conditions": met,
        "count": sum(met.values()),
        "verdict": f"{sum(met.values())}/3 충족",
        "pct_b": None if _num(row["bb_pct_b"]) is None else round(float(row["bb_pct_b"]), 2),
        "bb_lower": round(float(row["bb_lower"]), 2),
        "bb_upper": round(float(row["bb_upper"]), 2),
        "band_width_rank_pct": None if width_rank is None else int(round(100 * width_rank)),
        "sma60": None if _num(row["sma60"]) is None else round(float(row["sma60"]), 2),
        "sma60_distance_pct": None if dist is None else int(round(100 * dist)),
        "sma60_slope_sign": None if slope is None else int(slope),
    }
    info["line"] = line(info)
    return info


def line(info: dict) -> str:
    """The message line, right below the 20-day line."""
    parts = " · ".join(f"{NAMES_KO[c]} {'✓' if info['conditions'][c] else '✗'}" for c in CONDITIONS)
    out = f"스윙 조건: {info['verdict']} ({parts})"
    if info.get("sma60_distance_pct") is not None:
        out += f" · 60일선 {info['sma60_distance_pct']:+d}%"
    return out


SLOPE_KO = {1: "상승", -1: "하락", 0: "보합"}


def llm_items(info: dict | None) -> list[dict]:
    """The swing group's LLM input: Korean names, whole % or 2 decimals, and the verdict string
    (quoted, never recomputed)."""
    if not info:
        return []
    out = [
        {"name": "스윙 판정", "value": info["verdict"]},
        *(
            {"name": NAMES_KO[c], "value": "충족" if info["conditions"][c] else "미충족"}
            for c in CONDITIONS
        ),
        {"name": "볼린저 %B", "value": info["pct_b"]},
        {"name": "볼린저 하단", "value": info["bb_lower"], "unit": "달러"},
        {"name": "볼린저 상단", "value": info["bb_upper"], "unit": "달러"},
        {"name": "볼린저 밴드폭 1년 순위", "value": info["band_width_rank_pct"], "unit": "%"},
        {"name": "중기 추세선(60일선)", "value": info["sma60"], "unit": "달러"},
        {"name": "중기 추세선과의 거리", "value": info["sma60_distance_pct"], "unit": "%"},
    ]
    if info.get("sma60_slope_sign") is not None:
        out.append({"name": "중기 추세선 5일 기울기", "value": SLOPE_KO[info["sma60_slope_sign"]]})
    return [x for x in out if x["value"] is not None]


def record(info: dict | None) -> dict:
    """The result JSON's ``swing_conditions``."""
    if info is None:
        return {"available": False, "reason": "indicators not yet defined", "note": NOTE}
    return {**info, "available": True, "window": 3, "note": NOTE}


def log_fields(info: dict | None) -> dict:
    """The brief line's swing fields (C1-C3 and the count)."""
    if info is None:
        return {"swing_c1": None, "swing_c2": None, "swing_c3": None, "swing_count": None}
    return {**{c: int(info["conditions"][c]) for c in CONDITIONS}, "swing_count": info["count"]}
