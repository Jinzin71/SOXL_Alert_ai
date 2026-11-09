"""Phase 6-7: the alert engine (docs/phase6_plan.md 7, master plan section 9).

One frozen model (a registry card) -> a dated JSON + Markdown alert for one as-of session:
a non-directional large-move probability for the 3-session horizon, a status tier, both alert
baselines and the probability baseline, the regime, the top contributing features and warnings.

Rules: while ``research.oos_evaluated`` is false the engine refuses as-of dates in the final OOS
period. Inference features are rebuilt from bars dated on or before the as-of session only. The
model is retrained from the card and must reproduce its fingerprint; otherwise the output is
ABSTAIN. Probabilities are never invented: missing inputs give ABSTAIN with the reason.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from soxl_alert.alerting import tiers as TI
from soxl_alert.alerting.freeze import apply_calibration, rebuild
from soxl_alert.data import calendar as cal
from soxl_alert.features.build import build_features
from soxl_alert.features.dataset import Dataset

DISCLAIMER = (
    "확률적 추정이며 매매 지시가 아니다. 방향(급등/급락)은 예측하지 않는다. "
    "검증 수치는 개발 구간 결과이며 독립 증거가 아니다."
)


class OOSSealed(PermissionError):
    pass


def latest_card(root: Path) -> Path:
    cards = sorted((root / "models" / "registry").glob("*/card.json"))
    if not cards:
        raise FileNotFoundError("no frozen model in models/registry")
    return cards[-1]


def _truncate(frame: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    return frame.loc[frame.index <= as_of]


def read_input_csv(path: Path) -> pd.DataFrame:
    """SOXL OHLCV CSV with columns date, open, high, low, close, volume (dates = NYSE sessions)."""
    df = pd.read_csv(path)
    cols = {c.lower(): c for c in df.columns}
    need = ["date", "open", "high", "low", "close", "volume"]
    missing = [c for c in need if c not in cols]
    if missing:
        raise ValueError(f"input CSV lacks columns {missing}")
    out = df[[cols[c] for c in need]].copy()
    out.columns = need
    out["date"] = pd.to_datetime(out["date"])
    out = out.set_index("date").sort_index()
    if out.index.has_duplicates:
        raise ValueError("input CSV has duplicate dates")
    if out[["open", "high", "low", "close"]].isna().any().any():
        raise ValueError("input CSV has missing prices")
    return out.astype(float)


def regime_of(row: pd.Series) -> dict:
    rank = row.get("rv_20_rank_252")
    vol = (
        "unknown"
        if pd.isna(rank)
        else "low_vol"
        if rank <= 1 / 3
        else "mid_vol"
        if rank <= 2 / 3
        else "high_vol"
    )
    c = row.get("close_vs_ma200")
    trend = "unknown" if pd.isna(c) else "uptrend" if c > 0 else "downtrend"
    return {"volatility": vol, "trend": trend}


def contributions(model, x: pd.DataFrame, top: int = 5) -> list[dict] | dict:
    """Signed contributions to the raw score: standardized coefficient x z-value (logistic) or
    the booster's own per-feature contributions (LightGBM / XGBoost). Not available for RF."""
    kind = getattr(model, "kind", "") or getattr(model, "name", "")
    if hasattr(model, "coefficients"):
        pipe = model.model_
        xv = x[list(model.used_)]
        z = pipe[1].transform(pipe[0].transform(xv))[0]
        vals = pd.Series(model.coefficients().to_numpy() * z, index=list(model.used_))
    elif kind == "lightgbm":
        cols = list(model.columns_)
        v = model.model_.predict(x[cols], pred_contrib=True)[0][:-1]
        vals = pd.Series(v, index=cols)
    elif kind == "xgboost":
        import xgboost as xgb

        cols = list(model.columns_)
        v = model.model_.get_booster().predict(xgb.DMatrix(x[cols]), pred_contribs=True)[0][:-1]
        vals = pd.Series(v, index=cols)
    else:
        return {"available": False, "reason": f"no per-feature attribution for {kind}"}
    s = vals.reindex(vals.abs().sort_values(ascending=False).index).head(top)
    return [
        {
            "feature": k,
            "contribution": round(float(v), 4),
            "value": round(float(x.iloc[0][k]), 4) if pd.notna(x.iloc[0][k]) else None,
        }
        for k, v in s.items()
    ]


def build_inference_features(
    cfg: dict, root: Path, as_of: pd.Timestamp, soxl_override: pd.DataFrame | None
) -> pd.DataFrame:
    from soxl_alert.data.loader import load_source

    manifest = root / cfg["data"]["manifest"]
    f = cfg["features"]
    soxl = (
        soxl_override
        if soxl_override is not None
        else load_source(manifest, f["primary"], root, cfg=cfg).frame
    )
    aux = {
        k: load_source(manifest, sid, root, cfg=cfg).frame
        for k, sid in f.get("auxiliary", {}).items()
    }
    soxl = _truncate(soxl, as_of)
    aux = {k: _truncate(v, as_of) for k, v in aux.items()}
    feats, _, _ = build_features(soxl, aux, cfg["indicators"]["chart"])
    return feats


def run_alert(
    root: Path,
    cfg: dict,
    ds: Dataset,
    as_of: dt.date,
    card_path: Path | None = None,
    input_csv: Path | None = None,
) -> dict:
    as_ts = pd.Timestamp(as_of)
    oos = pd.Timestamp(ds.periods.final_oos_start)
    if as_ts >= oos and not cfg["research"]["oos_evaluated"]:
        raise OOSSealed(
            f"as-of {as_of} is in the sealed final OOS period (from "
            f"{ds.periods.final_oos_start}); the engine runs there only after the "
            "approved one-time OOS evaluation is recorded"
        )
    if not cal.is_session(as_of):
        raise ValueError(f"{as_of} is not an NYSE session")
    card_path = card_path or latest_card(root)
    card = json.loads(card_path.read_text(encoding="utf-8"))
    out = new_output(card, cfg, as_of)
    model, ok, sha = rebuild(card, ds, cfg)
    if not ok:
        out["horizons"]["3d"] = {
            "status": "ABSTAIN",
            "reason": "model fingerprint mismatch "
            f"({sha[:12]} != {card['fingerprint']['sha256'][:12]})",
        }
        return out
    override = read_input_csv(input_csv) if input_csv else None
    feats = build_inference_features(cfg, root, as_ts, override)
    return score_features(out, card, model, feats, as_ts, cfg)


def new_output(card: dict, cfg: dict, as_of) -> dict:
    """The output skeleton (master plan section 9) before scoring."""
    p6 = cfg["phase6"]
    return {
        "as_of": str(as_of),
        "symbol": cfg.get("symbol", "SOXL"),
        "model_id": card["model_id"],
        "prediction_time": card["prediction_time"],
        "horizons": {
            "1d": {
                "status": "NOT_PROVIDED",
                "reason": "T8 (1-session move) excluded from the final evaluation (Phase 6-4)",
            },
            "3d": None,
            "5d": {"status": "NOT_PROVIDED", "reason": "not validated"},
        },
        "direction": {
            "up_probability": None,
            "down_probability": None,
            "normal_probability": None,
            "status": "NOT_PREDICTED",
            "reason": "direction models showed no direction information (Phase 5); "
            "goal changed to non-directional alert (master plan appendix)",
        },
        "regime": None,
        "top_features": None,
        "model_disagreement": None,
        "validation_snapshot": {
            "source": "development period (Phase 5 outer years 2016-2023, "
            "Phase 6-2); NOT independent evidence",
            "realized_alert_rate_dev": 0.105,
            "target_alert_rate": p6["r_star"],
        },
        "warnings": [],
        "disclaimer": DISCLAIMER,
    }


def score_features(out: dict, card: dict, model, feats: pd.DataFrame, as_ts, cfg: dict) -> dict:
    """Score the as-of row of ``feats`` with ``model`` (the frozen card's model): abstain rules,
    tier, baselines, regime, contributions. Shared by ``run_alert`` and the live briefing."""
    p6 = cfg["phase6"]
    as_of = as_ts.date()
    if as_ts not in feats.index:
        out["horizons"]["3d"] = {
            "status": "ABSTAIN",
            "reason": f"no bar dated {as_of} (stale or missing data)",
        }
        return out
    if feats.index.max() != as_ts:
        raise AssertionError("inference features extend past the as-of date")
    x = feats.loc[[as_ts]]
    cols = card["features"]
    missing = [c for c in cols if pd.isna(x.iloc[0][c])]
    if missing:
        out["horizons"]["3d"] = {"status": "ABSTAIN", "reason": f"missing features: {missing}"}
        return out
    outside = [
        c for c in cols if not (card["support"][c][0] <= x.iloc[0][c] <= card["support"][c][1])
    ]
    if len(outside) > p6["abstain"]["max_out_of_support"]:
        out["horizons"]["3d"] = {
            "status": "ABSTAIN",
            "reason": f"{len(outside)} features outside the training support "
            f"(limit {p6['abstain']['max_out_of_support']})",
            "outside": outside,
        }
        return out
    raw = float(model.predict_proba(x)[0])
    prob = float(apply_calibration(card["calibration"], [raw])[0])
    tier = int(TI.assign([raw], card["thresholds"]["model"])[0])
    rank = float(x.iloc[0]["rv_20_rank_252"])
    hi_tier = int(TI.assign([rank], card["thresholds"]["volrank_high"])[0])
    lo_tier = int(TI.assign([1 - rank], card["thresholds"]["volrank_low"])[0])
    rv = card["baselines"]["rule_vol"]
    rv20 = float(x.iloc[0]["rv_20"])
    state = (
        "low" if rv20 <= rv["cuts_rv_20"][0] else "mid" if rv20 <= rv["cuts_rv_20"][1] else "high"
    )
    out["horizons"]["3d"] = {
        "move_probability": round(prob, 4),
        "raw_score": round(raw, 6),
        "status": TI.NAMES[tier],
        "alert": tier >= TI.WARNING,
        "event": card["target"]["label"],
        "baselines": {
            "naive_probability": round(card["baselines"]["naive"]["probability"], 4),
            "rule_vol_probability": round(float(rv["rates"].get(state, rv["base"])), 4),
            "volrank_high": {
                "status": TI.NAMES[hi_tier],
                "alert": hi_tier >= TI.WARNING,
                "registration": "pre-registered",
            },
            "volrank_low": {
                "status": TI.NAMES[lo_tier],
                "alert": lo_tier >= TI.WARNING,
                "registration": "post-hoc sensitivity",
            },
        },
    }
    if outside:
        out["warnings"].append(f"{len(outside)} feature(s) outside the training support: {outside}")
    out["regime"] = regime_of(x.iloc[0])
    out["top_features"] = (
        model.contributions(x) if hasattr(model, "contributions") else contributions(model, x)
    )
    out["model_disagreement"] = {
        "t7_alert": tier >= TI.WARNING,
        "agrees_with_volrank_high": (tier >= TI.WARNING) == (hi_tier >= TI.WARNING),
        "agrees_with_volrank_low": (tier >= TI.WARNING) == (lo_tier >= TI.WARNING),
    }
    if as_ts <= pd.Timestamp(card["training"]["last_label_end"]):
        out["warnings"].append(
            "as-of date lies inside the training period: in-sample output, for demonstration only"
        )
    return out


def to_markdown(a: dict) -> str:
    h = a["horizons"]["3d"]
    o = [
        f"# SOXL 큰 변동 임박 경보 — {a['as_of']}",
        "",
        f"> {a['disclaimer']}",
        "",
        f"- 모델: `{a['model_id']}` · 예측 시점: {a['prediction_time']}",
    ]
    if h is None or h.get("status") == "ABSTAIN":
        o += [f"- **상태: ABSTAIN** — {h.get('reason') if h else 'no output'}"]
    else:
        b = h["baselines"]
        o += [
            f"- **상태: {h['status']}** (경보: {'예' if h['alert'] else '아니오'})",
            f"- 3거래일 안 큰 변동(방향 없음) 확률: **{h['move_probability']:.1%}** "
            f"(기저율 {b['naive_probability']:.1%}, "
            f"단순 변동성 규칙 {b['rule_vol_probability']:.1%})",
            f"- 기준선 경보: 고변동 순위(사전 등록) {b['volrank_high']['status']}, "
            f"저변동 순위(사후 민감도) {b['volrank_low']['status']}",
            f"- 국면: 변동성 {a['regime']['volatility']}, 추세 {a['regime']['trend']}",
        ]
        tf = a["top_features"]
        if isinstance(tf, list):
            o += ["", "| 주요 Feature | 기여(원점수) | 값 |", "|---|---:|---:|"]
            o += [f"| {r['feature']} | {r['contribution']:+.4f} | {r['value']} |" for r in tf]
    o += [
        "",
        "방향(급등/급락): 예측하지 않음 — " + a["direction"]["reason"],
        "",
        "1일·5일: 제공하지 않음.",
    ]
    if a["warnings"]:
        o += ["", "경고:"] + [f"- {w}" for w in a["warnings"]]
    return "\n".join(o) + "\n"
