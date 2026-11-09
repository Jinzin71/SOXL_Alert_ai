"""Append-only live log ``live/log.jsonl`` (decision record 23-5), kept on branch ``live-log``.

Kinds: ``brief`` (date, data SHA-256, T7 score, stage, code commit, message SHA-256), ``no_data``
(no new final bar), ``outcome`` (the 3-session result of a briefed date: label barrier_vol, 3, any;
written once the bars exist), ``error``. Lines are hash-chained (``prev``); a written line is never
changed. ``report`` gives cumulative alert days, precision and miss rate, and says
"판정 불가, 서술용" until 50 events and 30 alert days.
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
    """Append an ``outcome`` line for every briefed date whose 3-session result is now known."""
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
        "status": "OK" if enough else "판정 불가, 서술용",
        "sample_rule": f"events >= {MIN_EVENTS} and alert days >= {MIN_ALERTS}",
    }
