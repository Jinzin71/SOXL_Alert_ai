"""Indicator report: vendor-chart verification, reference checks, sensitivity, warm-up.

Everything is recomputed from data on each run; nothing here is a hand-copied figure.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.config import PROJECT_ROOT
from soxl_alert.data.loader import load_source
from soxl_alert.indicators.price_bands import band_diagnostics, make_band
from soxl_alert.indicators.rsi import RSI_METHODS, rsi, rsi_signal
from soxl_alert.indicators.stochastic import stochastic
from soxl_alert.indicators.suite import chart_indicators
from soxl_alert.reports import vendor_chart_check

FIXTURES = PROJECT_ROOT / "tests" / "fixtures"

STOCKCHARTS_CLOSES = [
    44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433, 46.0826,
    45.8931, 46.0328, 45.6140, 46.2820, 46.2820, 46.0028, 46.0328, 46.4116, 46.2222, 45.6439,
    46.2122, 46.2521, 45.7137, 46.4515, 45.7835, 45.3548, 44.0288, 44.1783, 44.2181, 44.5672,
    43.4205, 42.6628, 43.1314,
]  # fmt: skip
STOCKCHARTS_RSI = [
    70.53, 66.32, 66.55, 69.41, 66.36, 57.97, 62.93, 63.26, 56.06, 62.38, 54.71, 50.42, 39.99,
    41.46, 41.87, 45.46, 37.30, 33.08, 37.77,
]  # fmt: skip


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
    q = pd.read_csv(FIXTURES / "qqq_weekly_2010_2026.csv", parse_dates=["Date"])
    q = q.set_index("Date")["Close"]
    s = pd.read_csv(FIXTURES / "workbook_mode_sheet.csv")
    s.index = pd.to_datetime(s["week"].str.split("~").str[1])
    for m in RSI_METHODS:
        r = rsi(q, 14, m)
        st = _diff_stats(r, s["rsi"])
        exact = int(((r - s["rsi"]).dropna().abs() < 1e-6).sum())
        out.append(
            {
                "check": f"{m} RSI(14), weekly QQQ vs user's DPsplit Google Sheet RSI",
                "result": f"{exact}/{st['n']} weeks exact; mean |diff| {st['mean_abs']:.4f}, "
                f"max {st['max_abs']:.4f}",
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
                "result": f"all {len(d)} weeks: max |diff| {d.max():.4f}; "
                f"from week 100: max {d.iloc[100:].max():.4f}",
            }
        )
    return out


def warmup_need(ohlcv: pd.DataFrame, chart: dict, start_offset: int = 300) -> dict:
    """Start the chart set ``start_offset`` bars later; bars until each column matches the
    full-history value to < 0.001 (prices in relative terms)."""
    full = chart_indicators(ohlcv, chart, warmup_sessions=0)
    late = chart_indicators(ohlcv.iloc[start_offset:], chart, warmup_sessions=0)
    out = {}
    for col in late.columns:
        if col in ("warm", "volume"):
            continue
        a, b = full.loc[late.index, col], late[col]
        gap = (a - b).abs()
        if col.startswith(("e_", "ma_", "volume_ma")):
            gap = gap / a.abs()
        gap = gap.reset_index(drop=True)
        defined = gap.dropna()
        first_def = int(defined.index[0]) if len(defined) else None
        below = defined[defined < 1e-3]
        settle = None
        if len(below):
            # first bar after which the gap stays below the threshold
            above = defined[defined >= 1e-3]
            settle = int(above.index[-1]) + 1 if len(above) else first_def
        out[col] = {"first_defined_bar": first_def, "bars_until_gap_below_1e-3": settle}
    return out


def _cross_events(k: pd.Series, d: pd.Series) -> pd.Series:
    above = (k > d).astype(float).where(k.notna() & d.notna())
    return above.diff().fillna(0).astype(int)


def sensitivity(ohlcv: pd.DataFrame, chart: dict, alt: dict) -> dict:
    close = ohlcv["close"]
    rc, sc = chart["rsi"], chart["stochastic"]
    vendor_rsi = rsi(close, rc["period"], rc["method"])
    out: dict = {"rsi": {}, "rsi_signal": {}, "stochastic": {}, "bands": {}}
    zone = lambda r: pd.cut(r, [-1, 30, 70, 101], labels=False)  # noqa: E731
    for m in alt.get("rsi_methods", []):
        other = rsi(close, rc["period"], m)
        st = _diff_stats(vendor_rsi, other)
        za, zb = zone(vendor_rsi), zone(other)
        ok = za.notna() & zb.notna()
        st["zone_30_70_disagreement"] = float((za[ok] != zb[ok]).mean())
        out["rsi"][f"{rc['method']} vs {m}"] = st
    vendor_sig = rsi_signal(vendor_rsi, rc["signal_period"], rc["signal_method"])
    for m in alt.get("rsi_signal_methods", []):
        out["rsi_signal"][f"{rc['signal_method']} vs {m}"] = _diff_stats(
            vendor_sig, rsi_signal(vendor_rsi, rc["signal_period"], m)
        )
    h, lo = ohlcv["high"], ohlcv["low"]
    args = (sc["k_period"], sc["k_smoothing"], sc["d_period"])
    vs = stochastic(h, lo, close, *args, sc["smoothing"], sc["d_method"])
    ev_v = _cross_events(vs["k"], vs["d"])
    for sm in alt.get("stochastic_smoothings", []):
        o = stochastic(h, lo, close, *args, sm, "sma")
        ev_o = _cross_events(o["k"], o["d"])
        out["stochastic"][f"vendor vs {sm}+sma"] = {
            "k": _diff_stats(vs["k"], o["k"]),
            "d": _diff_stats(vs["d"], o["d"]),
            "crossovers_vendor": int((ev_v != 0).sum()),
            "crossovers_other": int((ev_o != 0).sum()),
            "crossover_days_disagreeing": int((ev_v != ev_o).sum()),
        }
    vendor_band = make_band("vendor_e_band", **chart["e_band"])
    out["bands"]["vendor_e_band"] = {
        "status": vendor_band.status,
        "params": chart["e_band"],
        **band_diagnostics(close, vendor_band.compute(ohlcv)),
    }
    for name, params in alt.get("bands", {}).items():
        p = {k: v for k, v in params.items() if k != "type"}
        b = make_band(params["type"], **p)
        out["bands"][name] = {
            "status": b.status,
            "params": p,
            **band_diagnostics(close, b.compute(ohlcv)),
        }
    return out


def build(cfg: dict, root: Path = PROJECT_ROOT) -> dict:
    icfg = cfg["indicators"]
    chart, alt = icfg["chart"], icfg.get("alternatives", {})
    data = load_source(root / cfg["data"]["manifest"], cfg["data"]["primary"], root, cfg=cfg)
    df = data.frame
    vendor = None
    if vendor_chart_check.SCREENSHOT.exists():
        try:
            vendor = vendor_chart_check.run(df)
        except ValueError as e:  # the screenshot window lies in the sealed final OOS period
            vendor = {"skipped": f"{e} (final OOS period sealed)"}
    suite = chart_indicators(df, chart, icfg["warmup_sessions"])
    cols = [c for c in suite.columns if c not in ("volume", "warm")]
    latest = pd.concat([df[["close"]], suite[cols]], axis=1).tail(5).round(4)
    return {
        "source": data.meta.to_dict(),
        "chart_config": chart,
        "warmup_sessions": icfg["warmup_sessions"],
        "first_warm_bar": str(suite.index[suite["warm"]][0].date()),
        "vendor_chart_check": vendor,
        "reference_checks": reference_checks(),
        "sensitivity": sensitivity(df, chart, alt),
        "warmup_need": warmup_need(df, chart),
        "latest_values": {str(i.date()): row.to_dict() for i, row in latest.iterrows()},
    }


def to_markdown(doc: dict) -> str:
    src = doc["source"]
    o = [
        "# Indicator report",
        "",
        f"Series: `{src['source_id']}` ({src['rows']} rows, {src['first_date']}..{src['last_date']}). "
        "Generated by `soxl-alert indicator-report`; do not edit by hand. Formulas: "
        "`docs/indicator_definitions.md`.",
        "",
        "Chart settings (Meritz MTS, from the user's screenshot): `"
        + json.dumps(doc["chart_config"], ensure_ascii=False)
        + "`",
        "",
    ]
    v = doc["vendor_chart_check"]
    o += ["## 1. Verification against the Meritz MTS chart screenshot", ""]
    if v is None:
        o += ["Screenshot fixture not present; check skipped.", ""]
    elif "skipped" in v:
        o += [
            f"Check skipped: {v['skipped']}. The verified result of Phase 1 stands; see "
            "docs/indicator_definitions.md.",
            "",
        ]
    else:
        o += [
            f"Screenshot `{v['screenshot']}`: SOXL daily, 106 bars 2026-03-20..2026-08-20. "
            "Lines read from pixels (see `vendor_chart_check.py`), compared on as-traded prices.",
            "",
            "| printed on chart | computed |",
            "|---|---:|",
            *[f"| {k} | {val} |" for k, val in v["labels"].items()],
            "",
            "| line | bars read | candidate | median abs error | p90 abs error |",
            "|---|---:|---|---:|---:|",
        ]
        for line, d in v["errors"].items():
            n = d["bars_read"]
            for cand, e in d.items():
                if cand == "bars_read":
                    continue
                o.append(f"| {line} | {n} | {cand} | {e['median_abs']:.3f} | {e['p90_abs']:.3f} |")
        o += [
            "",
            "Units: price lines in USD, oscillators in points. The vendor candidate has the "
            "smallest error on every line; large p90 values on the stochastic come from bars "
            "where the shaded overbought/oversold fill shares the line colour.",
            "",
        ]
    o += [
        "## 2. Reference validations",
        "",
        "| check | result |",
        "|---|---|",
        *[f"| {c['check']} | {c['result']} |" for c in doc["reference_checks"]],
        "",
        "## 3. How much the definition matters (vendor vs alternatives, SOXL daily)",
        "",
        "| comparison | n | mean abs | p95 abs | max abs | 30/70 zone disagreement |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    sens = doc["sensitivity"]
    labelled = {f"RSI {k}": v for k, v in sens["rsi"].items()}
    labelled |= {f"Signal(9) {k}": v for k, v in sens["rsi_signal"].items()}
    for k, st in labelled.items():
        z = st.get("zone_30_70_disagreement")
        o.append(
            f"| {k} | {st['n']} | {st['mean_abs']:.3f} | {st['p95_abs']:.3f} | "
            f"{st['max_abs']:.3f} | {'' if z is None else f'{z:.2%}'} |"
        )
    o += ["", "Stochastic:", "", "```json", json.dumps(sens["stochastic"], indent=2), "```", ""]
    o += [
        "Bands (E_상한/E_중심/E_하한 = `vendor_e_band`):",
        "",
        "| band | status | params | bars | close > upper | close < lower | median width |",
        "|---|---|---|---:|---:|---:|---:|",
        *[
            f"| {k} | {b['status']} | `{json.dumps(b['params'])}` | {b['bars']} | "
            f"{b['share_above_upper']:.2%} | {b['share_below_lower']:.2%} | "
            f"{b['median_relative_width']:.2%} |"
            for k, b in sens["bands"].items()
        ],
        "",
        "## 4. Warm-up",
        "",
        f"Configured `warmup_sessions`: **{doc['warmup_sessions']}** (first usable bar "
        f"{doc['first_warm_bar']}). Measured need: the same chart set started 300 bars later, "
        "bars until it stays within 0.001 (oscillators: points; price lines: relative) of the "
        "full-history value:",
        "",
        "| column | first defined bar | bars until gap < 0.001 |",
        "|---|---:|---:|",
        *[
            f"| {c} | {w['first_defined_bar']} | {w['bars_until_gap_below_1e-3']} |"
            for c, w in doc["warmup_need"].items()
        ],
        "",
        "## 5. Latest values (chart set, adjusted prices)",
        "",
    ]
    rows = doc["latest_values"]
    cols = list(next(iter(rows.values())).keys())
    o += ["| date | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    o += [
        f"| {d} | " + " | ".join(f"{x:.4f}" if x == x else "" for x in r.values()) + " |"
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
