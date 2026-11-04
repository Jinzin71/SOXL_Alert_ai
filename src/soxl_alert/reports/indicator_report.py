"""Indicator comparison report: reference validations, variant differences, band status.

Everything is recomputed from data on each run; nothing here is a hand-copied figure.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.config import PROJECT_ROOT
from soxl_alert.data.loader import load_source
from soxl_alert.indicators.price_bands import (
    VendorFormulaPendingError,
    band_diagnostics,
    make_band,
)
from soxl_alert.indicators.rsi import RSI_METHODS, rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic
from soxl_alert.indicators.volume import volume_ratio

FIXTURES = PROJECT_ROOT / "tests" / "fixtures"

STOCKCHARTS_CLOSES = [
    44.3389,
    44.0902,
    44.1497,
    43.6124,
    44.3278,
    44.8264,
    45.0955,
    45.4245,
    45.8433,
    46.0826,
    45.8931,
    46.0328,
    45.6140,
    46.2820,
    46.2820,
    46.0028,
    46.0328,
    46.4116,
    46.2222,
    45.6439,
    46.2122,
    46.2521,
    45.7137,
    46.4515,
    45.7835,
    45.3548,
    44.0288,
    44.1783,
    44.2181,
    44.5672,
    43.4205,
    42.6628,
    43.1314,
]
STOCKCHARTS_RSI = [
    70.53,
    66.32,
    66.55,
    69.41,
    66.36,
    57.97,
    62.93,
    63.26,
    56.06,
    62.38,
    54.71,
    50.42,
    39.99,
    41.46,
    41.87,
    45.46,
    37.30,
    33.08,
    37.77,
]


def _diff_stats(a: pd.Series, b: pd.Series) -> dict:
    d = (a - b).dropna().abs()
    return {
        "n": int(len(d)),
        "mean_abs": float(d.mean()),
        "p95_abs": float(d.quantile(0.95)),
        "max_abs": float(d.max()),
    }


def reference_checks() -> list[dict]:
    out = []
    sc = rsi(pd.Series(STOCKCHARTS_CLOSES), 14, "wilder").iloc[14:].round(2).to_numpy()
    out.append(
        {
            "check": "Wilder RSI(14) vs StockCharts ChartSchool worksheet (19 published values)",
            "result": f"{int((np.abs(sc - STOCKCHARTS_RSI) < 1e-9).sum())}/19 equal to 2 decimals",
        }
    )
    q = pd.read_csv(FIXTURES / "qqq_weekly_2010_2026.csv", parse_dates=["Date"]).set_index("Date")[
        "Close"
    ]
    s = pd.read_csv(FIXTURES / "workbook_mode_sheet.csv")
    s.index = pd.to_datetime(s["week"].str.split("~").str[1])
    for m in RSI_METHODS:
        st = _diff_stats(rsi(q, 14, m), s["rsi"])
        exact = int(((rsi(q, 14, m) - s["rsi"]).dropna().abs() < 1e-6).sum())
        out.append(
            {
                "check": f"{m} RSI(14) on weekly QQQ vs user's DPsplit Google Sheet RSI column",
                "result": f"{exact}/{st['n']} weeks exact; mean |diff| {st['mean_abs']:.4f}, max {st['max_abs']:.4f}",
            }
        )
    u = pd.read_csv(
        FIXTURES / "qqq_weekly_user_2026-09-18.csv", encoding="utf-8-sig", parse_dates=["date"]
    ).set_index("date")
    for m in RSI_METHODS:
        d = (rsi(u["close"], 14, m) - u["rsi"]).dropna().abs()
        out.append(
            {
                "check": f"{m} RSI(14) vs RSI column of user's QQQ weekly CSV",
                "result": f"all {len(d)} weeks: max |diff| {d.max():.4f}; from week 100: max {d.iloc[100:].max():.4f}",
            }
        )
    return out


def seed_sensitivity(close: pd.Series, method: str, start_offset: int = 250) -> dict:
    """Start the same RSI ``start_offset`` bars later and measure how fast the two agree."""
    full = rsi(close, 14, method)
    late = rsi(close.iloc[start_offset:], 14, method)
    d = (full.loc[late.index] - late).abs().dropna().reset_index(drop=True)
    first_below = {
        th: (int(d[d < th].index[0]) if (d < th).any() else None) for th in (0.1, 0.01, 0.001)
    }
    return {
        "method": method,
        "initial_gap": float(d.iloc[0]) if len(d) else None,
        "bars_until_gap_below": first_below,
        "max_gap_after_100_bars": float(d.iloc[100:].max()),
    }


def _cross_events(k: pd.Series, d: pd.Series) -> pd.Series:
    above = (k > d).astype(float).where(k.notna() & d.notna())
    return above.diff().fillna(0).astype(int)  # +1 golden, -1 dead


def build(cfg: dict, root: Path = PROJECT_ROOT) -> dict:
    icfg = cfg["indicators"]
    data = load_source(root / cfg["data"]["manifest"], cfg["data"]["primary"], root)
    df = data.frame
    close = df["close"]
    rc, sc = icfg["rsi"], icfg["stochastic"]

    variants = {m: rsi(close, rc["period"], m) for m in RSI_METHODS}
    rsi_cmp = {}
    for a, b in (("wilder", "cutler"), ("wilder", "ema"), ("cutler", "ema")):
        st = _diff_stats(variants[a], variants[b])
        zone_a = pd.cut(variants[a], [-1, 30, 70, 101], labels=False)
        zone_b = pd.cut(variants[b], [-1, 30, 70, 101], labels=False)
        ok = zone_a.notna() & zone_b.notna()
        st["zone_disagreement_share"] = float((zone_a[ok] != zone_b[ok]).mean())
        rsi_cmp[f"{a}_vs_{b}"] = st
    sig_cmp = _diff_stats(
        rsi_signal(variants["wilder"], rc["signal_period"], "sma"),
        rsi_signal(variants["wilder"], rc["signal_period"], "ema"),
    )

    stoch = {
        s: stochastic(
            df["high"], df["low"], close, sc["k_period"], sc["k_smoothing"], sc["d_period"], s
        )
        for s in ("sma_of_k", "ratio_of_sums")
    }
    ev_a = _cross_events(stoch["sma_of_k"]["k"], stoch["sma_of_k"]["d"])
    ev_b = _cross_events(stoch["ratio_of_sums"]["k"], stoch["ratio_of_sums"]["d"])
    stoch_cmp = {
        "k": _diff_stats(stoch["sma_of_k"]["k"], stoch["ratio_of_sums"]["k"]),
        "d": _diff_stats(stoch["sma_of_k"]["d"], stoch["ratio_of_sums"]["d"]),
        "crossovers_sma_of_k": int((ev_a != 0).sum()),
        "crossovers_ratio_of_sums": int((ev_b != 0).sum()),
        "crossover_days_disagreeing": int((ev_a != ev_b).sum()),
    }

    bands = {}
    for name, params in icfg["bands"]["alternatives"].items():
        p = {k: v for k, v in params.items() if k != "type"}
        b = make_band(params["type"], **p)
        bands[name] = {"status": b.status, "params": p, **band_diagnostics(close, b.compute(df))}
    try:
        make_band("vendor_e_band").compute(df)
        vendor = "computed"
    except VendorFormulaPendingError as exc:
        vendor = f"pending: {exc}"

    method = rc["method"]
    r = variants[method]
    sig = rsi_signal(r, rc["signal_period"], rc["signal_method"])
    st = stoch[sc["smoothing"]]
    env = make_band(
        "envelope",
        **{k: v for k, v in icfg["bands"]["alternatives"]["envelope_sma"].items() if k != "type"},
    ).compute(df)
    boll = make_band(
        "bollinger",
        **{k: v for k, v in icfg["bands"]["alternatives"]["bollinger"].items() if k != "type"},
    ).compute(df)
    latest = (
        pd.DataFrame(
            {
                "close": close,
                f"rsi_{method}": r,
                "rsi_cutler": variants["cutler"],
                "rsi_signal": sig,
                "stoch_k": st["k"],
                "stoch_d": st["d"],
                "env_upper": env["upper"],
                "env_center": env["center"],
                "env_lower": env["lower"],
                "bb_upper": boll["upper"],
                "bb_center": boll["center"],
                "bb_lower": boll["lower"],
                "vol_ratio_5": volume_ratio(df["volume"], 5),
                "vol_ratio_20": volume_ratio(df["volume"], 20),
            }
        )
        .tail(5)
        .round(4)
    )

    return {
        "source": data.meta.to_dict(),
        "config": icfg,
        "reference_checks": reference_checks(),
        "rsi_variant_differences": rsi_cmp,
        "rsi_signal_sma_vs_ema": sig_cmp,
        "rsi_seed_sensitivity": [seed_sensitivity(close, m) for m in RSI_METHODS],
        "stochastic_smoothing_differences": stoch_cmp,
        "bands": bands,
        "vendor_e_band": vendor,
        "latest_values": {str(i.date()): row.to_dict() for i, row in latest.iterrows()},
    }


def to_markdown(doc: dict) -> str:
    src = doc["source"]
    o = [
        "# Indicator comparison report",
        "",
        f"Series: `{src['source_id']}` ({src['rows']} rows, {src['first_date']}..{src['last_date']}). "
        "Generated by `soxl-alert indicator-report`; do not edit by hand. Formulas: "
        "`docs/indicator_definitions.md`.",
        "",
        "## 1. Reference validations",
        "",
        "| check | result |",
        "|---|---|",
        *[f"| {c['check']} | {c['result']} |" for c in doc["reference_checks"]],
        "",
        "## 2. RSI(14) method differences on SOXL daily",
        "",
        "| pair | n | mean abs | p95 abs | max abs | 30/70 zone disagreement |",
        "|---|---:|---:|---:|---:|---:|",
        *[
            f"| {k} | {v['n']} | {v['mean_abs']:.3f} | {v['p95_abs']:.3f} | {v['max_abs']:.3f} | "
            f"{v['zone_disagreement_share']:.2%} |"
            for k, v in doc["rsi_variant_differences"].items()
        ],
        "",
        f"RSI signal(9) SMA vs EMA (on Wilder RSI): mean abs {doc['rsi_signal_sma_vs_ema']['mean_abs']:.3f}, "
        f"max {doc['rsi_signal_sma_vs_ema']['max_abs']:.3f}.",
        "",
        "Initialization sensitivity (same RSI started 250 bars later; gap to the full-history value):",
        "",
        "| method | gap at start | bars until < 0.1 | < 0.01 | < 0.001 | max gap after 100 bars |",
        "|---|---:|---:|---:|---:|---:|",
        *[
            f"| {s['method']} | {s['initial_gap']:.3f} | {s['bars_until_gap_below'][0.1]} | "
            f"{s['bars_until_gap_below'][0.01]} | {s['bars_until_gap_below'][0.001]} | "
            f"{s['max_gap_after_100_bars']:.2e} |"
            for s in doc["rsi_seed_sensitivity"]
        ],
        "",
        "## 3. Stochastic(12,5,5) smoothing forms",
        "",
        "```json",
        json.dumps(doc["stochastic_smoothing_differences"], indent=2),
        "```",
        "",
        "## 4. Price bands (E_상한 / E_중심 / E_하한)",
        "",
        f"**Vendor E-band:** {doc['vendor_e_band']}",
        "",
        "Standard alternatives (experiments only; NOT the vendor's band):",
        "",
        "| band | status | params | bars | close > upper | close < lower | median width |",
        "|---|---|---|---:|---:|---:|---:|",
        *[
            f"| {k} | {v['status']} | `{json.dumps(v['params'])}` | {v['bars']} | {v['share_above_upper']:.2%} | "
            f"{v['share_below_lower']:.2%} | {v['median_relative_width']:.2%} |"
            for k, v in doc["bands"].items()
        ],
        "",
        "## 5. Latest values (for a manual spot check against the chart app)",
        "",
        "Prices here are dividend-adjusted, but SOXL's last adjustment was 2025-09-23, so recent "
        "values are on the same basis as a chart of traded prices.",
        "",
    ]
    rows = doc["latest_values"]
    cols = list(next(iter(rows.values())).keys())
    o += ["| date | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    o += [
        f"| {d} | " + " | ".join(f"{v:.4f}" if v == v else "" for v in r.values()) + " |"
        for d, r in rows.items()
    ]
    return "\n".join(o)


def write(doc: dict, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = out_dir / "indicator_report.md"
    js = out_dir / "indicator_report.json"
    md.write_text(to_markdown(doc) + "\n", encoding="utf-8")
    js.write_text(
        json.dumps(doc, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    return md, js
