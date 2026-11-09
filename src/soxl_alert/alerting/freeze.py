"""Phase 6-5: fix the final T7 model on the whole development period (docs/phase6_plan.md 7).

The Phase 5 *procedure* is what was validated, so it is applied once more: inner years
(``phase6.freeze.inner_years``) inside all development rows, the same bounded Optuna search, the
calibration chosen on the inner out-of-fold scores, and tier thresholds at the fixed r* taken from
those same inner scores. Baselines are fitted on development rows only. Nothing here reads the
final OOS period. The model file itself is not stored: the card holds the configuration and a
fingerprint, and the engine retrains deterministically and refuses to alert on a mismatch.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import tiers as TI
from soxl_alert.features.dataset import Dataset, frame_sha256
from soxl_alert.live.guard import refuse_training
from soxl_alert.models.baselines import VolRule
from soxl_alert.optimize import calibration as C
from soxl_alert.optimize import nested as N
from soxl_alert.optimize.targets import target_rows, targets_from_config
from soxl_alert.validation.splits import walk_forward_years

VOL_RANK = "rv_20_rank_252"


def fingerprint_dates(index: pd.DatetimeIndex, n: int) -> list[str]:
    pos = np.unique(np.linspace(0, len(index) - 1, n).round().astype(int))
    return [str(index[i].date()) for i in pos]


def fingerprint(model, X: pd.DataFrame, dates: list[str]) -> str:
    p = model.predict_proba(X.loc[pd.DatetimeIndex(dates)])
    return hashlib.sha256(json.dumps([round(float(v), 10) for v in p]).encode()).hexdigest()


def calibrator_params(cal: C.Calibrator) -> dict:
    if cal.method == "platt" and cal.model_ is not None:
        return {
            "method": "platt",
            "coef": float(cal.model_.coef_[0][0]),
            "intercept": float(cal.model_.intercept_[0]),
        }
    if cal.method == "isotonic" and cal.model_ is not None:
        return {
            "method": "isotonic",
            "x": cal.model_.X_thresholds_.tolist(),
            "y": cal.model_.y_thresholds_.tolist(),
        }
    return {"method": "none"}


def apply_calibration(params: dict, raw) -> np.ndarray:
    raw = np.asarray(raw, dtype=float)
    if params["method"] == "platt":
        z = np.log(np.clip(raw, C.EPS, 1 - C.EPS) / (1 - np.clip(raw, C.EPS, 1 - C.EPS)))
        return 1 / (1 + np.exp(-(params["coef"] * z + params["intercept"])))
    if params["method"] == "isotonic":
        return np.interp(raw, params["x"], params["y"])
    return raw


def rows_and_fold(ds: Dataset, cfg: dict):
    t = targets_from_config(cfg)[cfg["phase6"]["evaluate"][0]]
    rows = target_rows(ds, t)
    inner = walk_forward_years(rows.index, rows.t1, cfg["phase6"]["freeze"]["inner_years"])
    of = N.OuterFold(year=0, train=np.arange(len(rows.y)), test=np.array([], int), inner=inner)
    return t, rows, of


def freeze(root: Path, cfg: dict, ds: Dataset, out_dir: Path, log=print) -> dict:
    p6, p5 = cfg["phase6"], cfg["phase5"]
    t, rows, of = rows_and_fold(ds, cfg)
    if rows.index.max() >= pd.Timestamp(ds.periods.final_oos_start):
        raise AssertionError("training rows reach the final OOS period")
    X = N.aligned(ds.features, rows)
    spec, ev, info = N.search(
        X, rows.y, of, ds.specs, p5, p6["freeze"]["seed"], out_dir / "freeze_trials.csv"
    )
    log(f"search: best {spec.describe()['family']} value {info['best_value']:.3f}")
    ct = N.calibrate_and_threshold(ev, rows.y, p5)
    m = ~np.isnan(ev["oof"])
    ref_pos = of.train[m]
    ref_scores = ev["oof"][m]
    vr = ds.features[VOL_RANK].loc[rows.index].to_numpy(float)
    r = p6["r_star"]
    thr = {
        "model": TI.thresholds(ref_scores, r, p6["tiers"]),
        "volrank_high": TI.thresholds(vr[ref_pos], r, p6["tiers"]),
        "volrank_low": TI.thresholds(1 - vr[ref_pos], r, p6["tiers"]),
    }
    model = spec.make().fit(X, rows.y)
    rule = VolRule().fit(X, rows.y)
    fdates = fingerprint_dates(rows.index, p6["fingerprint_dates"])
    cols = list(spec.columns) or list(X.columns)
    support = {
        c: [float(np.nanquantile(X[c], q)) for q in p6["abstain"]["support_quantiles"]]
        for c in cols
    }
    run_id = out_dir.name
    card = {
        "model_id": f"{t.tid}-{run_id}",
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "target": {
            "id": t.tid,
            "key": t.key,
            "horizon": t.horizon,
            "label": "barrier_vol h3 any: within 3 sessions after the close of t, the high "
            "or low touches close_t * (1 +/- 2*sigma20*sqrt(3)); no direction",
        },
        "prediction_time": "18:00 America/New_York on session t, using bars dated t or earlier",
        "training": {
            "rows": int(len(rows.y)),
            "events": int(rows.y.sum()),
            "prevalence": float(rows.y.mean()),
            "first": str(rows.index[0].date()),
            "last": str(rows.index[-1].date()),
            "last_label_end": str(pd.Timestamp(rows.t1.max()).date()),
            "inner_years": p6["freeze"]["inner_years"],
            "features_sha256": frame_sha256(X[cols]),
            "labels_sha256": hashlib.sha256(rows.y.tobytes()).hexdigest(),
        },
        "search": {**info, "seed": p6["freeze"]["seed"], "budget": p5["optuna"]["trials"]},
        "spec": {"kind": spec.kind, "config": spec.config, "describe": spec.describe()},
        "features": cols,
        "calibration": calibrator_params(ct["calibrator"]) | {"brier_loyo": ct["brier_loyo"]},
        "r_star": r,
        "tiers": p6["tiers"],
        "threshold_rule": "t(q) = min{s in S: #{x in S: x >= s} <= q*n}; S = inner OOF raw scores "
        f"of years {p6['freeze']['inner_years']}; a score equal to a threshold "
        "belongs to the higher tier; alert = WARNING or HIGH ALERT",
        "reference": {
            "n": int(len(ref_scores)),
            "first": str(rows.index[ref_pos].min().date()),
            "last": str(rows.index[ref_pos].max().date()),
        },
        "thresholds": thr,
        "baselines": {
            "naive": {"probability": float(rows.y.mean())},
            "rule_vol": {
                "cuts_rv_20": list(rule.cuts_),
                "rates": rule.rates_,
                "base": rule.base_,
                "smoothing": rule.smoothing,
            },
            "volrank_high": {"score": "rv_20_rank_252", "status": "pre-registered"},
            "volrank_low": {"score": "1 - rv_20_rank_252", "status": "post-hoc sensitivity"},
        },
        "support": support,
        "fingerprint": {"dates": fdates, "sha256": fingerprint(model, X, fdates), "rounding": 10},
    }
    path = root / "models" / "registry" / card["model_id"] / "card.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(card, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8"
    )
    log(f"card {path}")
    return card


def rebuild(card: dict, ds: Dataset, cfg: dict):
    """Retrain the frozen model on the same development rows; returns (model, ok, sha)."""
    refuse_training("frozen-model rebuild")
    _, rows, _ = rows_and_fold(ds, cfg)
    X = N.aligned(ds.features, rows)
    spec = N.ModelSpec(card["spec"]["kind"], card["spec"]["config"], tuple(X.columns))
    model = spec.make().fit(X, rows.y)
    sha = fingerprint(model, X, card["fingerprint"]["dates"])
    return model, sha == card["fingerprint"]["sha256"], sha
