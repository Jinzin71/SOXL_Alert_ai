"""Price bands for the chart's E_상한 / E_중심 / E_하한 (upper / center / lower).

The Meritz MTS chart labels the band ``E_상한(20,15.00,15.00)``: an Envelope with period 20,
upper 15 % and lower 15 %. Against the user's screenshot of 2026-08-20 (106 daily bars,
2026-03-20..2026-08-20) the center is the 20-day SIMPLE average of the close (it hides the chart's
MA20 line exactly), with median line errors of $0.17 (upper) and $0.13 (lower) against
$4.9 / $3.6 for an EMA center and $31 / $30 for Bollinger(20, 2). ``VendorEBand`` is that band.

Every band returns a DataFrame with columns ``upper``, ``center``, ``lower`` whose value at bar t
uses data up to and including t.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Protocol

import pandas as pd

from soxl_alert.indicators.moving_average import ema, sma

BAND_COLUMNS = ("upper", "center", "lower")


class PriceBand(Protocol):
    name: ClassVar[str]
    status: ClassVar[str]  # "verified_vendor" | "standard_alternative"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame: ...


def _source(ohlcv: pd.DataFrame, source: str) -> pd.Series:
    if source == "close":
        return ohlcv["close"]
    if source == "typical":
        return (ohlcv["high"] + ohlcv["low"] + ohlcv["close"]) / 3.0
    raise ValueError(f"unknown source {source!r}; choose close or typical")


def _envelope(src: pd.Series, period: int, upper_pct: float, lower_pct: float, ma: str):
    if ma == "sma":
        center = sma(src, period)
    elif ma == "ema":
        center = ema(src, period)
    else:
        raise ValueError(f"unknown ma {ma!r}; choose sma or ema")
    return pd.DataFrame(
        {
            "upper": center * (1 + upper_pct / 100.0),
            "center": center,
            "lower": center * (1 - lower_pct / 100.0),
        }
    )


@dataclass(frozen=True)
class EnvelopeBand:
    """Moving-average envelope: center = MA(source, period),
    upper = center * (1 + upper_percent/100), lower = center * (1 - lower_percent/100)."""

    period: int = 20
    upper_percent: float = 15.0
    lower_percent: float = 15.0
    ma: str = "sma"
    source: str = "close"
    name: ClassVar[str] = "envelope"
    status: ClassVar[str] = "standard_alternative"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        src = _source(ohlcv, self.source)
        return _envelope(src, self.period, self.upper_percent, self.lower_percent, self.ma)


@dataclass(frozen=True)
class VendorEBand:
    """Meritz MTS ``E_상한/E_중심/E_하한(20, 15.00, 15.00)``: SMA(close, 20) × (1 ± 15 %)."""

    period: int = 20
    upper_percent: float = 15.0
    lower_percent: float = 15.0
    name: ClassVar[str] = "vendor_e_band"
    status: ClassVar[str] = "verified_vendor"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        return _envelope(ohlcv["close"], self.period, self.upper_percent, self.lower_percent, "sma")


@dataclass(frozen=True)
class BollingerBand:
    """Bollinger bands: center = SMA(period); upper/lower = center ± k * std.

    ``ddof=0`` (population std) is Bollinger's own definition and TradingView's; some packages use
    the sample std (ddof=1), which widens the band by sqrt(n/(n-1)) (about 2.6% at n=20).
    """

    period: int = 20
    k: float = 2.0
    ddof: int = 0
    source: str = "close"
    name: ClassVar[str] = "bollinger"
    status: ClassVar[str] = "standard_alternative"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        src = _source(ohlcv, self.source)
        roll = src.rolling(self.period, min_periods=self.period)
        center = roll.mean()
        sd = roll.std(ddof=self.ddof)
        return pd.DataFrame(
            {"upper": center + self.k * sd, "center": center, "lower": center - self.k * sd}
        )


BAND_REGISTRY: dict[str, type] = {
    VendorEBand.name: VendorEBand,
    EnvelopeBand.name: EnvelopeBand,
    BollingerBand.name: BollingerBand,
}


def make_band(kind: str, **params) -> PriceBand:
    if kind not in BAND_REGISTRY:
        raise ValueError(f"unknown band {kind!r}; registered: {sorted(BAND_REGISTRY)}")
    return BAND_REGISTRY[kind](**params)


def band_diagnostics(close: pd.Series, band: pd.DataFrame) -> dict[str, float]:
    """Share of closes above upper / below lower and median relative width, over defined bars."""
    ok = band["center"].notna()
    c, b = close[ok], band[ok]
    width = (b["upper"] - b["lower"]) / b["center"]
    return {
        "bars": int(ok.sum()),
        "share_above_upper": float((c > b["upper"]).mean()),
        "share_below_lower": float((c < b["lower"]).mean()),
        "median_relative_width": float(width.median()),
    }
