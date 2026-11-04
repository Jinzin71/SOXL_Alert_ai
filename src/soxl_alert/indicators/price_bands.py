"""Pluggable price bands for the chart's E_상한 / E_중심 / E_하한 (upper / center / lower).

The chart vendor's E-band formula is NOT established. ``VendorEBand`` therefore refuses to
compute (status ``pending``) instead of silently substituting another band. Experiments use the
clearly named standard alternatives below; none of them is claimed to be the vendor's band.

Every band returns a DataFrame with columns ``upper``, ``center``, ``lower`` whose value at bar t
uses data up to and including t.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar, Protocol

import pandas as pd

BAND_COLUMNS = ("upper", "center", "lower")


class VendorFormulaPendingError(NotImplementedError):
    """Raised when the unverified vendor E-band is requested."""


class PriceBand(Protocol):
    name: ClassVar[str]
    status: ClassVar[str]  # "verified" | "standard_alternative" | "pending"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame: ...


def _source(ohlcv: pd.DataFrame, source: str) -> pd.Series:
    if source == "close":
        return ohlcv["close"]
    if source == "typical":
        return (ohlcv["high"] + ohlcv["low"] + ohlcv["close"]) / 3.0
    raise ValueError(f"unknown source {source!r}; choose close or typical")


@dataclass(frozen=True)
class EnvelopeBand:
    """Moving-average envelope: center = MA(source, period), upper/lower = center*(1 ± pct/100).

    ``ma`` is ``sma`` or ``ema`` (EMA: alpha = 2/(period+1), pandas ewm adjust=False, first value
    once ``period`` bars exist).
    """

    period: int = 20
    percent: float = 6.0
    ma: str = "sma"
    source: str = "close"
    name: ClassVar[str] = "envelope"
    status: ClassVar[str] = "standard_alternative"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        src = _source(ohlcv, self.source)
        if self.ma == "sma":
            center = src.rolling(self.period, min_periods=self.period).mean()
        elif self.ma == "ema":
            center = src.ewm(span=self.period, adjust=False).mean()
            center.iloc[: self.period - 1] = float("nan")
        else:
            raise ValueError(f"unknown ma {self.ma!r}")
        k = self.percent / 100.0
        return pd.DataFrame(
            {"upper": center * (1 + k), "center": center, "lower": center * (1 - k)}
        )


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


@dataclass(frozen=True)
class VendorEBand:
    """Placeholder for the chart vendor's E-band. Pending until its formula is confirmed."""

    name: ClassVar[str] = "vendor_e_band"
    status: ClassVar[str] = "pending"

    def compute(self, ohlcv: pd.DataFrame) -> pd.DataFrame:
        raise VendorFormulaPendingError(
            "The vendor's E_상한/E_중심/E_하한 formula is not established. Provide the chart's "
            "indicator settings (name, period, percent/multiplier, MA type) or several exported "
            "band values with dates, then implement and verify it here. Use an explicitly named "
            "alternative ('envelope', 'bollinger') for experiments meanwhile."
        )


BAND_REGISTRY: dict[str, type] = {
    EnvelopeBand.name: EnvelopeBand,
    BollingerBand.name: BollingerBand,
    VendorEBand.name: VendorEBand,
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
