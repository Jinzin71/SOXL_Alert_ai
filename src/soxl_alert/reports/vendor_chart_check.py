"""Check the indicator formulas against the user's Meritz MTS chart screenshot.

The screenshot (tests/fixtures/meritz_mts_soxl_daily_2026-08-20.jpg, 1440x2992) shows SOXL daily
bars 2026-03-20..2026-08-20 (106 bars; last bar close 122.21, +1.22 %, volume 50,501K, high 302.00
on 06-22, low 39.52 on 03-30 -- all equal to the data). Its lines are read back from pixels:

- bar x positions: evenly spaced, first bar centre x=10, last bar centre x=1173;
- value scales from the panels' own gridlines: price 150 at y=1565.5 and 50 per 120 px;
  RSI 100 at y=1970.5 and 2.5 px per point (70 / 30 reference lines at 2045.5 / 2145.5);
  stochastic 80 at y=2282 and 2.367 px per point (80 / 50 / 20 lines at 2282 / 2352.5 / 2424);
- each line is found by its legend colour within its panel, median y of matching pixels over the
  three columns around the bar centre.

Prices on the chart are as-traded, so the check runs on raw prices (``close_raw`` basis when the
series has it).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.config import PROJECT_ROOT
from soxl_alert.indicators.moving_average import ema, sma
from soxl_alert.indicators.price_bands import BollingerBand, VendorEBand
from soxl_alert.indicators.rsi import RSI_METHODS, rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic

SCREENSHOT = PROJECT_ROOT / "tests" / "fixtures" / "meritz_mts_soxl_daily_2026-08-20.jpg"
LAST_DATE = "2026-08-20"
N_BARS = 106
X_FIRST, X_LAST = 10.0, 1173.0


@dataclass(frozen=True)
class Line:
    color: tuple[int, int, int]
    y0: int
    y1: int
    ref_y: float  # pixel row of ref_value
    ref_value: float
    px_per_unit: float

    def value(self, y: float) -> float:
        return self.ref_value - (y - self.ref_y) / self.px_per_unit


LINES = {
    "e_upper": Line((85, 138, 234), 1150, 1860, 1565.5, 150.0, 2.4),
    "e_lower": Line((182, 113, 44), 1150, 1860, 1565.5, 150.0, 2.4),
    "rsi": Line((238, 129, 62), 1960, 2172, 1970.5, 100.0, 2.5),
    "rsi_signal": Line((182, 113, 44), 1960, 2172, 1970.5, 100.0, 2.5),
    "sto_k": Line((232, 89, 151), 2176, 2436, 2282.0, 80.0, 2.367),
    "sto_d": Line((86, 139, 235), 2176, 2436, 2282.0, 80.0, 2.367),
}


def digitize(image_path: Path = SCREENSHOT, tol: int = 45) -> dict[str, np.ndarray]:
    from PIL import Image  # optional dependency (dev extra)

    im = np.asarray(Image.open(image_path).convert("RGB")).astype(int)
    step = (X_LAST - X_FIRST) / (N_BARS - 1)
    out = {}
    for name, line in LINES.items():
        vals = np.full(N_BARS, np.nan)
        for i in range(N_BARS):
            x = int(round(X_FIRST + i * step))
            ys: list[int] = []
            for xx in (x - 1, x, x + 1):
                col = im[line.y0 : line.y1, xx]
                hit = np.abs(col - np.array(line.color)).sum(axis=1) < tol
                ys += list(np.flatnonzero(hit) + line.y0)
            if ys:
                vals[i] = line.value(float(np.median(ys)))
        out[name] = vals
    return out


def raw_basis(ohlcv: pd.DataFrame) -> pd.DataFrame:
    """As-traded OHLC: scale adjusted bars by close_raw / close when available."""
    if "close_raw" not in ohlcv:
        return ohlcv
    f = ohlcv["close_raw"] / ohlcv["close"]
    out = ohlcv.copy()
    for c in ("open", "high", "low", "close"):
        out[c] = ohlcv[c] * f
    return out


def candidates(ohlcv: pd.DataFrame) -> dict[str, dict[str, pd.Series]]:
    c, h, lo = ohlcv["close"], ohlcv["high"], ohlcv["low"]
    vendor = VendorEBand().compute(ohlcv)
    ema_center = ema(c, 20)
    boll = BollingerBand().compute(ohlcv)
    cut = rsi(c, 14, "cutler")
    sto = {
        (s, dm): stochastic(h, lo, c, 12, 5, 5, s, dm)
        for s in ("ema", "sma_of_k", "ratio_of_sums")
        for dm in ("ema", "sma")
    }
    return {
        "e_upper": {
            "SMA20 x 1.15 (vendor)": vendor["upper"],
            "EMA20 x 1.15": ema_center * 1.15,
            "Bollinger(20,2)": boll["upper"],
        },
        "e_lower": {
            "SMA20 x 0.85 (vendor)": vendor["lower"],
            "EMA20 x 0.85": ema_center * 0.85,
            "Bollinger(20,2)": boll["lower"],
        },
        "rsi": {f"{m}{' (vendor)' if m == 'cutler' else ''}": rsi(c, 14, m) for m in RSI_METHODS},
        "rsi_signal": {
            "EMA9 of cutler (vendor)": rsi_signal(cut, 9, "ema"),
            "SMA9 of cutler": rsi_signal(cut, 9, "sma"),
        },
        "sto_k": {
            "EMA5 (vendor)": sto[("ema", "ema")]["k"],
            "SMA5": sto[("sma_of_k", "sma")]["k"],
            "ratio of sums": sto[("ratio_of_sums", "sma")]["k"],
        },
        "sto_d": {
            "EMA5 of EMA-%K (vendor)": sto[("ema", "ema")]["d"],
            "SMA5 of EMA-%K": sto[("ema", "sma")]["d"],
            "SMA5 of SMA-%K": sto[("sma_of_k", "sma")]["d"],
        },
        "ma_5": {"SMA5": sma(c, 5)},
    }


def run(ohlcv: pd.DataFrame, image_path: Path = SCREENSHOT) -> dict:
    """Median |chart - candidate| per line and candidate, plus the chart's printed labels."""
    data = raw_basis(ohlcv.loc[:LAST_DATE])
    window = data.index[-N_BARS:]
    if window[-1] != pd.Timestamp(LAST_DATE) or len(window) != N_BARS:
        raise ValueError("series does not cover the screenshot window")
    measured = digitize(image_path)
    cands = candidates(data)
    errors: dict[str, dict] = {}
    for line, vals in measured.items():
        m = pd.Series(vals, index=window)
        errors[line] = {"bars_read": int(m.notna().sum())}
        for name, series in cands[line].items():
            e = (m - series.loc[window]).abs().dropna()
            errors[line][name] = {
                "median_abs": float(e.median()),
                "p90_abs": float(e.quantile(0.9)),
            }
    last = data.loc[LAST_DATE]
    labels = {
        "close (chart 122.2100)": round(float(last["close"]), 4),
        "change % (chart 1.22)": round(float(data["close"].pct_change().loc[LAST_DATE] * 100), 2),
        "volume K (chart 50,501K)": round(float(last["volume"]) / 1000),
        "RSI cutler (chart 53.5x)": round(float(cands["rsi"]["cutler (vendor)"].loc[LAST_DATE]), 3),
        "Sto %K EMA (chart 38.32)": round(float(cands["sto_k"]["EMA5 (vendor)"].loc[LAST_DATE]), 3),
        "window high (chart 302.0000 on 26.06.22)": round(float(data.loc[window, "high"].max()), 4),
        "window low (chart 39.5200 on 26.03.30)": round(float(data.loc[window, "low"].min()), 4),
    }
    return {
        "screenshot": str(image_path.relative_to(PROJECT_ROOT)),
        "errors": errors,
        "labels": labels,
    }
