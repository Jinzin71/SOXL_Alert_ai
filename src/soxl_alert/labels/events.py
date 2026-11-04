"""Surge / crash event labels for horizons of h trading sessions after the decision at close t.

Label generation is separate from feature generation: this module reads only OHLC and never
imports anything from ``soxl_alert.features``.

Reference price is the close of t (the alert is produced after that close). For each scenario and
horizon the output has, per row t:

- ``up`` / ``down``: 1.0 if the event happened, 0.0 if not, NaN if the future is not yet known
  (the last h rows) or the threshold is undefined. ``up`` and ``down`` are independent binary
  targets (both can be 1 for barrier labels).
- ``cls``: one of ``up``, ``down``, ``normal``, ``ambiguous`` (or NaN when unknown).
- ``t1``: date of session t+h, the last session the label looks at. Validation must purge any
  training row whose window [t, t1] overlaps a test window.

Kinds (``timing`` in the metadata):
- ``close`` -- "at horizon close": r = C[t+h] / C[t] - 1; up if r >= u, down if r <= -d.
  ``cls`` is never ambiguous.
- ``barrier`` -- "at any time during the horizon": up if max(H[t+1..t+h]) >= C[t]*(1+u), down if
  min(L[t+1..t+h]) <= C[t]*(1-d). ``cls`` is the barrier touched FIRST when the first touches fall
  on different sessions. When both are first touched on the same session, daily OHLC cannot tell
  which came first, so ``cls`` is ``ambiguous``. Ambiguous rows are excluded from multi-class
  training by default and counted in the report; ``up``/``down`` stay 1 for both.

Thresholds:
- ``fixed``: u = d = the configured fraction for the horizon (initial candidates, not optimal).
- ``vol``: u = d = k * sigma_t * sqrt(h), sigma_t = sample std of the last ``vol_window`` daily log
  returns ending at t (known at the close of t).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

CLASSES = ("down", "normal", "up", "ambiguous")


@dataclass(frozen=True)
class LabelScenario:
    name: str
    kind: str  # "close" | "barrier"
    threshold: str  # "fixed" | "vol"
    fixed: dict[int, float] | None = None
    vol_k: float | None = None
    vol_window: int = 20

    @classmethod
    def from_dict(cls, name: str, d: dict) -> LabelScenario:
        fixed = {int(k): float(v) for k, v in d["fixed"].items()} if "fixed" in d else None
        return cls(
            name=name,
            kind=d["kind"],
            threshold=d["threshold"],
            fixed=fixed,
            vol_k=float(d["vol_k"]) if "vol_k" in d else None,
            vol_window=int(d.get("vol_window", 20)),
        )

    @property
    def timing(self) -> str:
        return "at horizon close" if self.kind == "close" else "at any time during the horizon"


def threshold_series(close: pd.Series, sc: LabelScenario, h: int) -> pd.Series:
    if sc.threshold == "fixed":
        if not sc.fixed or h not in sc.fixed:
            raise ValueError(f"{sc.name}: no fixed threshold for horizon {h}")
        return pd.Series(sc.fixed[h], index=close.index)
    if sc.threshold == "vol":
        logret = np.log(close).diff()
        sigma = logret.rolling(sc.vol_window, min_periods=sc.vol_window).std(ddof=1)
        return sc.vol_k * sigma * np.sqrt(h)
    raise ValueError(f"{sc.name}: unknown threshold {sc.threshold!r}")


def label_end(index: pd.DatetimeIndex, h: int) -> pd.Series:
    """Date of session t+h (NaT for the last h rows)."""
    ends = pd.Series(index, index=index).shift(-h)
    return pd.to_datetime(ends)


def make_labels(ohlc: pd.DataFrame, sc: LabelScenario, h: int) -> pd.DataFrame:
    if h < 1:
        raise ValueError("horizon must be >= 1")
    c, hi, lo = ohlc["close"], ohlc["high"], ohlc["low"]
    if c.isna().any() or hi.isna().any() or lo.isna().any():
        raise ValueError("OHLC contains NaN; validate the series first")
    thr = threshold_series(c, sc, h)
    known = c.shift(-h).notna() & thr.notna()
    up_level, down_level = c * (1 + thr), c * (1 - thr)

    if sc.kind == "close":
        r = c.shift(-h) / c - 1
        up = (r >= thr).astype(float)
        down = (r <= -thr).astype(float)
        cls = pd.Series(
            np.where(up == 1, "up", np.where(down == 1, "down", "normal")), index=c.index
        )
        first_up = first_down = None
    elif sc.kind == "barrier":
        big = h + 1
        first_up = pd.Series(big, index=c.index, dtype=float)
        first_down = pd.Series(big, index=c.index, dtype=float)
        for k in range(h, 0, -1):  # descending so the earliest touching session wins
            first_up = first_up.where(~(hi.shift(-k) >= up_level), k)
            first_down = first_down.where(~(lo.shift(-k) <= down_level), k)
        up = (first_up <= h).astype(float)
        down = (first_down <= h).astype(float)
        cls = pd.Series(
            np.select(
                [
                    (up == 1) & (down == 1) & (first_up == first_down),
                    (up == 1) & ((down == 0) | (first_up < first_down)),
                    (down == 1) & ((up == 0) | (first_down < first_up)),
                ],
                ["ambiguous", "up", "down"],
                default="normal",
            ),
            index=c.index,
        )
    else:
        raise ValueError(f"{sc.name}: unknown kind {sc.kind!r}")

    out = pd.DataFrame(
        {
            "up": up.where(known),
            "down": down.where(known),
            "cls": cls.where(known),
            "threshold": thr,
            "t1": label_end(c.index, h),
        },
        index=c.index,
    )
    if first_up is not None:
        out["first_up"] = first_up.where(known & (first_up <= h))
        out["first_down"] = first_down.where(known & (first_down <= h))
    return out


def all_labels(ohlc: pd.DataFrame, scenarios: list[LabelScenario], horizons: list[int]):
    """Wide frame: columns ``{scenario}__h{h}__{field}``."""
    parts = []
    for sc in scenarios:
        for h in horizons:
            lab = make_labels(ohlc, sc, h)
            lab.columns = [f"{sc.name}__h{h}__{c}" for c in lab.columns]
            parts.append(lab)
    return pd.concat(parts, axis=1)
