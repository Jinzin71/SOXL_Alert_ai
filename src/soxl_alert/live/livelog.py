"""Append-only live log ``live/log.jsonl`` (decision record 23-5), kept on branch ``live-log``.

Kinds: ``brief`` (date, data SHA-256, T7 score, stage, volatility quintile, code commit, message
SHA-256), ``no_data`` (no new final bar), ``outcome`` (the 3-session result of a briefed date: label
barrier_vol, 3, any), ``outcome_t8`` (the next-session close-to-close return and the T8 result,
close_fixed, 1, any), ``error``. Outcomes are written once, when the bars exist. Lines are
hash-chained (``prev``); a written line is never changed. ``report`` gives cumulative alert days,
precision, miss rate and the valid-commentary share, and says "판정 불가, 서술용" until 50 events
and 30 alert days.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import tiers as TI
from soxl_alert.labels.events import all_labels

GENESIS = "GENESIS"
REL = Path("live/log.jsonl")
MIN_EVENTS, MIN_ALERTS = 50, 30
LABEL = ("barrier_vol", 3, "any")
T8 = ("close_fixed", 1, "any")


class LogBroken(RuntimeError):
    pass


def lines(log: Path) -> list[str]:
    return log.read_text(encoding="utf-8").splitlines() if log.exists() else []


def entries(log: Path) -> list[dict]:
    return [json.loads(x) for x in lines(log)]


def append(log: Path, entry: dict) -> dict:
    log.parent.mkdir(parents=True, exist_ok=True)
    ls = lines(log)
    prev = hashlib.sha256(ls[-1].encode()).hexdigest() if ls else GENESIS
    full = {"utc": datetime.now(UTC).isoformat(timespec="seconds"), **entry, "prev": prev}
    with log.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(full, sort_keys=True, ensure_ascii=False) + "\n")
    return full


def verify(log: Path) -> int:
    prev = GENESIS
    for i, line in enumerate(lines(log)):
        if json.loads(line).get("prev") != prev:
            raise LogBroken(f"live log broken at line {i + 1}")
        prev = hashlib.sha256(line.encode()).hexdigest()
    return len(lines(log))


def briefed_dates(log: Path) -> set[str]:
    return {e["date"] for e in entries(log) if e["kind"] == "brief"}


def scored_dates(log: Path) -> set[str]:
    return {e["date"] for e in entries(log) if e["kind"] == "outcome"}


def outcomes(soxl: pd.DataFrame, scenarios) -> pd.DataFrame:
    """barrier_vol h3 any labels of the live SOXL bars (NaN until t+3 exists)."""
    sc = [s for s in scenarios if s.name == LABEL[0]]
    lab = all_labels(soxl[["open", "high", "low", "close"]], sc, [LABEL[1]])
    base = f"{LABEL[0]}__h{LABEL[1]}"
    y = pd.concat([lab[f"{base}__up"], lab[f"{base}__down"]], axis=1).max(axis=1, skipna=False)
    return pd.DataFrame({"y": y, "t1": lab[f"{base}__t1"]})


def score_pending(log: Path, soxl: pd.DataFrame, scenarios) -> list[dict]:
    """Append ``outcome`` (3 sessions) and ``outcome_t8`` (next session) lines for every briefed
    date whose result is now known; each once."""
    return _score_t7(log, soxl, scenarios) + _score_t8(log, soxl, scenarios)


def _score_t8(log: Path, soxl: pd.DataFrame, scenarios) -> list[dict]:
    done = {e["date"] for e in entries(log) if e["kind"] == "outcome_t8"}
    briefs = [e for e in entries(log) if e["kind"] == "brief" and e["date"] not in done]
    if not briefs:
        return []
    sc = [s for s in scenarios if s.name == T8[0]]
    lab = all_labels(soxl[["open", "high", "low", "close"]], sc, [T8[1]])
    base = f"{T8[0]}__h{T8[1]}"
    ret = soxl["close"].shift(-1) / soxl["close"] - 1
    added = []
    for e in sorted(briefs, key=lambda x: x["date"]):
        d = pd.Timestamp(e["date"])
        if d not in lab.index or pd.isna(lab.loc[d, f"{base}__up"]):
            continue
        up, down = int(lab.loc[d, f"{base}__up"]), int(lab.loc[d, f"{base}__down"])
        added.append(
            append(
                log,
                {
                    "kind": "outcome_t8",
                    "date": e["date"],
                    "label": "_".join(map(str, T8)),
                    "next_return": round(float(ret.loc[d]), 6),
                    "y": int(up or down),
                    "up": up,
                    "down": down,
                    "quintile": e.get("quintile"),
                },
            )
        )
    return added


def _score_t7(log: Path, soxl: pd.DataFrame, scenarios) -> list[dict]:
    done = scored_dates(log)
    briefs = [e for e in entries(log) if e["kind"] == "brief" and e["date"] not in done]
    if not briefs:
        return []
    lab = outcomes(soxl, scenarios)
    added = []
    for e in sorted(briefs, key=lambda x: x["date"]):
        d = pd.Timestamp(e["date"])
        if d not in lab.index or pd.isna(lab.loc[d, "y"]):
            continue
        added.append(
            append(
                log,
                {
                    "kind": "outcome",
                    "date": e["date"],
                    "label": "_".join(map(str, LABEL)),
                    "y": int(lab.loc[d, "y"]),
                    "t1": str(pd.Timestamp(lab.loc[d, "t1"]).date()),
                    "alert": bool(e["alert"]),
                    "stage": e["stage"],
                },
            )
        )
    return added


def check_fills(log: Path, frames_by_symbol: dict, manifest: dict) -> list[dict]:
    """Once Yahoo's daily row for a filled date is complete, log how far the fill was from it
    (decision record 30 addition). Nothing is re-scored; only the difference is kept."""
    es = entries(log)
    done = {(e["date"], e["symbol"]) for e in es if e["kind"] == "fill_check"}
    now_filled = {
        (f["filled"]["date"], f["symbol"])
        for f in manifest["files"].values()
        if (f.get("filled") or {}).get("source")
    }
    added = []
    for e in (x for x in es if x["kind"] == "brief" and x.get("filled")):
        for sym, rec in e["filled"].items():
            key = (rec["date"], sym)
            df = frames_by_symbol.get(sym)
            ts = pd.Timestamp(rec["date"])
            if key in done or key in now_filled or df is None or ts not in df.index:
                continue
            row = df.loc[ts]
            vals = rec["values"]
            diff = {
                c: round(vals[c] / float(row[c]) - 1, 6)
                for c in ("open", "high", "low", "close", "close_raw", "volume")
                if c in vals and float(row[c]) != 0
            }
            added.append(
                append(
                    log,
                    {
                        "kind": "fill_check",
                        "date": rec["date"],
                        "symbol": sym,
                        "source": rec["source"],
                        "relative_diff": diff,
                        "note": "보완 값 / 완전한 일봉 - 1. 채점은 다시 하지 않는다",
                    },
                )
            )
            done.add(key)
    return added


def report(log: Path) -> dict:
    es = entries(log)
    outs = {e["date"]: e for e in es if e["kind"] == "outcome"}
    briefs = [e for e in es if e["kind"] == "brief"]
    y = np.array([outs[e["date"]]["y"] for e in briefs if e["date"] in outs], int)
    a = np.array([e["alert"] for e in briefs if e["date"] in outs], bool)
    n, ev, na = len(y), int(y.sum()) if len(y) else 0, int(a.sum()) if len(a) else 0
    tp = int((a & (y == 1)).sum()) if n else 0
    enough = ev >= MIN_EVENTS and na >= MIN_ALERTS
    return {
        "briefed_days": len(briefs),
        "scored_days": n,
        "no_data_days": sum(1 for e in es if e["kind"] == "no_data"),
        "events": ev,
        "alert_days": na,
        "hits": tp,
        "precision": tp / na if na else None,
        "miss_rate": 1 - tp / ev if ev else None,
        "alert_rate": na / n if n else None,
        "stages": {s: sum(1 for e in briefs if e["stage"] == s) for s in TI.NAMES.values()},
        "commentary_valid_share": (
            sum(1 for e in briefs if e.get("commentary_valid")) / len(briefs) if briefs else None
        ),
        "commentary_role_valid_share": _role_shares(briefs),
        "summary_similarity_mean": _mean(
            [
                e["summary_similarity_mean"]
                for e in briefs
                if e.get("summary_similarity_mean") is not None
            ]
        ),
        "commentary_codes": {
            c: sum(1 for e in briefs if e.get("commentary_code") == c)
            for c in sorted({str(e.get("commentary_code")) for e in briefs})
        },
        "next_day_t8": _t8_summary(es),
        "status": "OK" if enough else "판정 불가, 서술용",
        "sample_rule": f"events >= {MIN_EVENTS} and alert days >= {MIN_ALERTS}",
    }


def _mean(xs: list[float]) -> float | None:
    """Descriptive average (decision record 29: repetition of the summaries, never a verdict)."""
    return round(sum(xs) / len(xs), 3) if xs else None


def _role_shares(briefs: list[dict]) -> dict:
    """Per-role share of valid commentary over briefs that recorded roles (decision record 28)."""
    with_roles = [e["commentary_roles"] for e in briefs if e.get("commentary_roles")]
    if not with_roles:
        return {}
    keys = sorted({k for r in with_roles for k in r})
    return {k: sum(1 for r in with_roles if r.get(k)) / len(with_roles) for k in keys}


def _t8_summary(es: list[dict]) -> dict:
    """Descriptive: realized next-session large moves by the quintile shown that day."""
    outs = [e for e in es if e["kind"] == "outcome_t8"]
    by = {}
    for q in range(1, 6):
        sel = [e for e in outs if e.get("quintile") == q]
        by[str(q)] = {
            "days": len(sel),
            "events": sum(e["y"] for e in sel),
            "up": sum(e["up"] for e in sel),
            "down": sum(e["down"] for e in sel),
        }
    return {
        "scored_days": len(outs),
        "events": sum(e["y"] for e in outs),
        "by_quintile": by,
        "note": "서술용 빈도. 예측 평가가 아님",
    }
