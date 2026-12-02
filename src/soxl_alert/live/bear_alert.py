"""The bear alert of the live briefing and the signal file (decision record 38).

Ported from ``Jinzin71/dp_indicator_lab`` ``src/dplab/alerts/qqq_envelope.py`` (branch
ccr-91aa1e17-fzp4to, commit 99cf1fe; R7-E005, P4-E009) without change of definition:

  trigger(bar t)  = QQQ daily close(t) < SMA20(close)(t) x (1 - 0.05)   [5% envelope lower band]
  state(session)  = the trigger of the last bar strictly before the session; once ON it stays ON at
                    least HOLD sessions (a new trigger inside the hold does not extend it);
                    fewer than LOOKBACK bars -> WARMUP; a late or missing QQQ bar -> UNKNOWN.

Price basis: split-adjusted, NOT dividend-adjusted close = the live frame's ``close_raw``.
This is an additional indicator (no MTS check) and is not the SOXL MTS E-band (15%).
Rebound: no signal passed dp_indicator_lab R7 (R7-E035), so it is always ``None``.
Alert only: it never feeds a stage, T7, threshold, model or order, and is not a buy-stop signal.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import os
from pathlib import Path

import pandas as pd

from soxl_alert.data import calendar as cal
from soxl_alert.live import guard

NAME = "bear_alert"
DETECTOR = "A2:minhold10"
DETECTOR_KO = "QQQ 일봉 5% 엔벨로프 하단"
SMA_N = 20
ENV_PCT = 5.0
HOLD = 10
LOOKBACK = 65
HISTORY = 10
OOS_STATUS = (
    "confirmed"  # dp_indicator_lab P4-E009: 4 episodes, at the 0.75 boundary, weak evidence
)
SOURCE = "Jinzin71/dp_indicator_lab@99cf1fe outputs/alert_spec.md (R7-E005, P4-E009)"
REBOUND_LINE = "반등 신호: 없음 (검증 통과 신호 없음)"
DISCLAIMER = "정보 제공용, 매수 중단 신호 아님"
NOTE = (
    "QQQ 일봉 종가가 20일 평균의 5% 엔벨로프 하단 아래면 켜지고 최소 10거래일 유지한다. "
    "다음 거래일에 적용되는 정보 제공용 경고이며 경보 단계·T7·주문에 쓰지 않는다."
)
SIGNAL_REL = Path("signals/bear_rebound.json")  # on branch live-log, beside live/
STATE_KO = {"ON": "켜짐", "OFF": "꺼짐", "WARMUP": "준비 중", "UNKNOWN": "확인 불가"}


def next_session(day: dt.date) -> dt.date:
    d = day + dt.timedelta(days=1)
    while not cal.is_session(d):
        d += dt.timedelta(days=1)
    return d


def states(dates: list[str], closes: list[float], last_next: str) -> list[dict]:
    """One state per bar: the state of the session after that bar (pure, standard library)."""
    out, window, total, left = [], [], 0.0, 0
    for i, (d, c) in enumerate(zip(dates, closes, strict=True)):
        window.append(c)
        total += c
        if len(window) > SMA_N:
            total -= window.pop(0)
        nxt = dates[i + 1] if i + 1 < len(dates) else last_next
        if i + 1 < LOOKBACK:
            out.append(
                {
                    "valid_for_session": nxt,
                    "asof_bar_date": d,
                    "state": "WARMUP",
                    "trigger": None,
                    "hold_sessions_left": 0,
                    "margin_pct": None,
                    "close": c,
                    "lower_band": None,
                }
            )
            continue
        lower = (total / SMA_N) * (1.0 - ENV_PCT / 100.0)
        trig = c < lower
        if trig and left == 0:
            left = HOLD
        on = trig or left > 0
        hold = max(0, left - 1)
        left = hold
        out.append(
            {
                "valid_for_session": nxt,
                "asof_bar_date": d,
                "state": "ON" if on else "OFF",
                "trigger": trig,
                "hold_sessions_left": hold,
                "margin_pct": c / lower - 1.0,
                "close": c,
                "lower_band": lower,
            }
        )
    return out


def _unknown(as_of: dt.date, why: str) -> dict:
    return {
        "state": "UNKNOWN",
        "reason": why,
        "asof_bar_date": str(as_of),
        "valid_for_session": str(next_session(as_of)),
        "history": [],
        "transition": None,
    }


def compute(qqq: pd.DataFrame, as_of: dt.date) -> dict:
    """The alert for the session after ``as_of`` from QQQ bars through ``as_of`` (no later row is
    read). UNKNOWN when the as_of bar or any of the last LOOKBACK sessions is missing."""
    guard.allow_descriptive(NAME, qqq)
    col = "close_raw" if "close_raw" in qqq.columns else "close"
    s = qqq.loc[qqq.index <= pd.Timestamp(as_of), col].astype(float)
    s = s[s.map(lambda x: math.isfinite(x))]
    if s.empty or s.index[-1].date() != as_of:
        return _unknown(as_of, "QQQ bar for the briefing date missing")
    want = cal.sessions(as_of - dt.timedelta(days=130), as_of)[-LOOKBACK:]
    have = set(s.index.normalize())
    if len(s) >= LOOKBACK and any(d not in have for d in want):
        return _unknown(as_of, "QQQ session missing in the last 65 sessions")
    dates = [str(d.date()) for d in s.index]
    st = states(dates, s.tolist(), str(next_session(as_of)))
    cur = st[-1]
    prev = st[-2] if len(st) > 1 else None
    transition = None
    if prev and {prev["state"], cur["state"]} == {"ON", "OFF"}:
        transition = "on" if cur["state"] == "ON" else "off"
    since, days_on = None, 0
    if cur["state"] == "ON":
        k = len(st) - 1
        while k >= 0 and st[k]["state"] == "ON":
            k -= 1
        since, days_on = st[k + 1]["valid_for_session"], len(st) - 1 - k
    return {
        **cur,
        "since": since,
        "days_on": days_on,
        "transition": transition,
        "column": col,
        "history": st[-HISTORY:],
    }


def _md(d: str | None) -> str:
    return "" if not d else f"{int(d[5:7]):02d}/{int(d[8:10]):02d}"


def line(info: dict) -> str:
    """The message line, right below the swing line."""
    st = info["state"]
    if st == "UNKNOWN":
        return f"하락장 경고: 확인 불가 (QQQ 봉 지연·결측) · {DISCLAIMER}"
    if st == "WARMUP":
        return f"하락장 경고: 준비 중 (QQQ 봉 {LOOKBACK}개 미만) · {DISCLAIMER}"
    head = f"하락장 경고({_md(info['valid_for_session'])}): {STATE_KO[st]}"
    if st == "ON":
        hold = info["hold_sessions_left"]
        extra = f", 최소 유지 {hold}거래일 남음" if hold else ""
        body = f" ({_md(info['since'])}부터 {info['days_on']}거래일째{extra} · {DETECTOR_KO})"
    else:
        body = f" (QQQ 종가 밴드 대비 {100 * info['margin_pct']:+.1f}%)"
    return head + body + f" · {DISCLAIMER}"


def transition_line(info: dict | None) -> str | None:
    """The highlighted top line on a day the state changes (OFF<->ON)."""
    t = (info or {}).get("transition")
    if t == "on":
        return f"▶ 하락장 경고 켜짐 (다음 거래일부터 · {DETECTOR_KO})"
    if t == "off":
        return "▶ 하락장 경고 해제 (다음 거래일부터)"
    return None


def record(info: dict | None) -> dict:
    """The result JSON's ``bear_alert``."""
    if info is None:
        return {"available": False, "reason": "computation failed", "note": NOTE}
    return {k: v for k, v in info.items() if k != "history"} | {
        "available": info["state"] != "UNKNOWN",
        "detector": DETECTOR,
        "source": SOURCE,
        "oos_status": OOS_STATUS,
        "rebound": None,
        "note": NOTE,
    }


def log_fields(info: dict | None) -> dict:
    """The brief line's bear fields."""
    if info is None:
        return {
            "bear_state": None,
            "bear_since": None,
            "bear_trigger": None,
            "bear_hold_left": None,
            "bear_margin_pct": None,
            "bear_transition": None,
        }
    m = info.get("margin_pct")
    return {
        "bear_state": info["state"],
        "bear_since": info.get("since"),
        "bear_trigger": info.get("trigger"),
        "bear_hold_left": info.get("hold_sessions_left"),
        "bear_margin_pct": None if m is None else round(100 * m, 2),
        "bear_transition": info.get("transition"),
    }


def signal_document(info: dict, computed_at: str) -> dict:
    """outputs/alert_signal_schema.json (schema 1.0) of dp_indicator_lab."""
    return {
        "schema_version": "1.0",
        "version": "R7-A2-minhold10",
        "asof_session": info["asof_bar_date"],
        "valid_for_session": info["valid_for_session"],
        "computed_at": computed_at,
        "bear": {
            "state": info["state"],
            "since": info.get("since"),
            "detector": DETECTOR,
            "days_on": info.get("days_on", 0),
            "hold_sessions_left": info.get("hold_sessions_left", 0),
            "margin_pct": info.get("margin_pct"),
            "oos_status": OOS_STATUS,
            "data_status": "warmup" if info["state"] == "WARMUP" else "ok",
        },
        "rebound": None,
        "history": [
            {
                k: h[k]
                for k in (
                    "valid_for_session",
                    "asof_bar_date",
                    "state",
                    "trigger",
                    "hold_sessions_left",
                    "margin_pct",
                )
            }
            for h in info["history"]
        ],
    }


def write_signal(path: Path, info: dict | None, computed_at: str) -> bool:
    """Write the signal file atomically; never overwrite the previous file when the computation
    failed (``info`` None) or the state is UNKNOWN. Returns whether it was written."""
    if info is None or info["state"] == "UNKNOWN":
        return False
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(signal_document(info, computed_at), ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)
    return True
