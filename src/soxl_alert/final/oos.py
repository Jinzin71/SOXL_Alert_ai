"""The one-time final OOS evaluation (docs/oos_protocol.md). Written and registered BEFORE the
final OOS period is opened; it is not run until the user approves it separately.

Guarantees:
- ``register`` records the SHA-256 of the frozen model card, of this module and every module it
  scores with, of the Phase 6 configuration and of the protocol document;
- ``evaluate`` refuses unless the configuration still says ``oos_evaluated: false``, the
  registration hashes still match, the approval phrase derived from the registration is given,
  the git tree is clean, and no lock exists. It creates the lock (exclusive) BEFORE reading the
  sealed rows, so a second evaluation is impossible even after a crash. The model, thresholds,
  calibration and criteria come only from the registered card and configuration; nothing is
  re-fitted or re-thresholded on OOS data.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import episodes as E
from soxl_alert.alerting import tiers as TI
from soxl_alert.alerting.freeze import apply_calibration, rebuild
from soxl_alert.features.dataset import Dataset
from soxl_alert.optimize import scoring as S
from soxl_alert.optimize.calibration import slope_intercept
from soxl_alert.optimize.targets import targets_from_config
from soxl_alert.research.periods import FINAL_EVALUATION_TOKEN, final_oos_rows
from soxl_alert.validation import metrics as M
from soxl_alert.validation.evaluate import regimes

PKG = Path(__file__).resolve().parents[1]
SCORED_WITH = [
    "final/oos.py",
    "alerting/tiers.py",
    "alerting/episodes.py",
    "alerting/freeze.py",
    "optimize/scoring.py",
    "optimize/calibration.py",
    "optimize/nested.py",
    "optimize/space.py",
    "optimize/targets.py",
    "validation/metrics.py",
    "models/baselines.py",
    "features/build.py",
    "labels/events.py",
]


class EvaluationRefused(PermissionError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes(root: Path, cfg: dict, card_path: Path, protocol_doc: Path) -> dict:
    cfg_part = {k: cfg[k] for k in ("phase6", "research", "labels", "features", "indicators")}
    cfg_part["research"] = {k: v for k, v in cfg_part["research"].items() if k != "oos_evaluated"}
    store = root / "data" / "store_manifest.json"
    return {
        "data_store_manifest": _sha(store) if store.exists() else None,
        "card": _sha(card_path),
        "protocol_doc": _sha(protocol_doc),
        "config": hashlib.sha256(
            json.dumps(cfg_part, sort_keys=True, default=str).encode()
        ).hexdigest(),
        "code": {f: _sha(PKG / f) for f in SCORED_WITH},
    }


def oos_dir(root: Path) -> Path:
    return root / "experiments" / "oos"


def register(root: Path, cfg: dict, card_path: Path, protocol_doc: Path, commit: str) -> Path:
    d = oos_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    reg = d / "registration.json"
    if reg.exists():
        raise EvaluationRefused("already registered; registration is not overwritten")
    h = hashes(root, cfg, card_path, protocol_doc)
    body = {
        "registered_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit_before_registration": commit,
        "card_path": str(card_path.relative_to(root)),
        "protocol_doc": str(protocol_doc.relative_to(root)),
        "hashes": h,
    }
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    body["approval_phrase"] = f"APPROVED-OOS-{digest[:12]}"
    reg.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    return reg


def _git_clean(root: Path) -> bool:
    try:
        r = subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True, check=True
        )
        return r.stdout.strip() == ""
    except (OSError, subprocess.CalledProcessError):
        return False


def preflight(root: Path, cfg: dict, approval: str, require_clean_git: bool = True) -> dict:
    if cfg["research"]["oos_evaluated"]:
        raise EvaluationRefused("config says the OOS has already been evaluated")
    d = oos_dir(root)
    if (d / "LOCK").exists() or (d / "result.json").exists():
        raise EvaluationRefused("the final OOS evaluation has already been run (lock present)")
    reg_path = d / "registration.json"
    if not reg_path.exists():
        raise EvaluationRefused("no registration; register the protocol first")
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    if approval != reg["approval_phrase"]:
        raise EvaluationRefused("approval phrase does not match the registration")
    now = hashes(root, cfg, root / reg["card_path"], root / reg["protocol_doc"])
    if now != reg["hashes"]:
        changed = [k for k in now if now[k] != reg["hashes"][k]]
        raise EvaluationRefused(f"registered material changed since registration: {changed}")
    if require_clean_git and not _git_clean(root):
        raise EvaluationRefused("git tree is not clean")
    return reg


def evaluate(
    root: Path, cfg: dict, ds: Dataset, approval: str, require_clean_git: bool = True
) -> Path:
    reg = preflight(root, cfg, approval, require_clean_git)
    d = oos_dir(root)
    fd = os.open(d / "LOCK", os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, "w") as fh:
        fh.write(
            json.dumps(
                {
                    "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
                    "approval": approval,
                }
            )
            + "\n"
        )
    card = json.loads((root / reg["card_path"]).read_text(encoding="utf-8"))
    result = score(cfg, ds, card)
    result["registration"] = reg
    result["finished_utc"] = datetime.now(UTC).isoformat(timespec="seconds")
    out = d / "result.json"
    out.write_text(
        json.dumps(result, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8"
    )
    return out


def score(cfg: dict, ds: Dataset, card: dict) -> dict:
    p6 = cfg["phase6"]
    model, ok, sha = rebuild(card, ds, cfg)
    if not ok:
        return {"status": "ABORTED", "reason": f"model fingerprint mismatch {sha}"}
    t = targets_from_config(cfg)[card["target"]["id"]]
    base = f"{t.scenario}__h{t.horizon}"
    lab = final_oos_rows(ds.labels, ds.periods, FINAL_EVALUATION_TOKEN)
    feats = final_oos_rows(ds.features, ds.periods, FINAL_EVALUATION_TOKEN)
    y_all = pd.concat([lab[f"{base}__up"], lab[f"{base}__down"]], axis=1).max(axis=1, skipna=False)
    y_all = y_all.dropna()
    idx = y_all.index
    X = feats.loc[idx]
    y = y_all.to_numpy(int)
    raw = model.predict_proba(X)
    prob = apply_calibration(card["calibration"], raw)
    naive = np.full(len(y), card["baselines"]["naive"]["probability"])
    rv = card["baselines"]["rule_vol"]
    rv20 = X["rv_20"].to_numpy(float)
    st = np.where(
        rv20 <= rv["cuts_rv_20"][0], "low", np.where(rv20 <= rv["cuts_rv_20"][1], "mid", "high")
    )
    rule = np.array([rv["rates"].get(s, rv["base"]) for s in st], float)
    rank = X["rv_20_rank_252"].to_numpy(float)
    tiers = {
        "model": TI.assign(raw, card["thresholds"]["model"]),
        "volrank_high": TI.assign(rank, card["thresholds"]["volrank_high"]),
        "volrank_low": TI.assign(1 - rank, card["thresholds"]["volrank_low"]),
    }
    valid = np.all([tiers[k] != TI.ABSTAIN for k in tiers], axis=0)
    years = idx.year.to_numpy()
    reg = regimes(feats).loc[idx]
    yy = y[valid]
    preds = {"model": prob[valid], "naive": naive[valid], "rule_vol": rule[valid]}
    prob_metrics = {k: S.model_metrics(yy, v, preds["naive"]) for k, v in preds.items()}
    bidx = S.block_indices(
        int(valid.sum()), p6["bootstrap_reps"], p6["bootstrap_block"], p6["bootstrap_seed"]
    )
    boot = S.bootstrap(
        yy, preds, [("model", "naive"), ("model", "rule_vol")], bidx, brier_for=("model",)
    )
    alerts = {k: TI.is_alert(v)[valid] for k, v in tiers.items()}
    from soxl_alert.alerting.rates import Study

    st_ = Study.__new__(Study)
    st_.p6 = p6
    pboot = st_.boot(yy, alerts, [("model", "volrank_high"), ("model", "volrank_low")], bidx)
    alert_metrics = {}
    for k, tv in tiers.items():
        a = alerts[k]
        am = M.alert_metrics(yy, a)
        alert_metrics[k] = {
            "target_rate": p6["r_star"],
            "realized_rate": TI.alert_rate(tv[valid]),
            "alert_days": int(a.sum()),
            "tier_days": {
                TI.NAMES[c]: int((tv[valid] == c).sum()) for c in TI.NAMES if c != TI.ABSTAIN
            },
            "tier_precision": {
                TI.NAMES[c]: (float(yy[tv[valid] == c].mean()) if (tv[valid] == c).any() else None)
                for c in (TI.WATCH, TI.WARNING, TI.HIGH_ALERT)
            },
            "precision": am["precision"],
            "recall": am["recall"],
            "f1": am["f1"],
            "precision_ci90": pboot["precision"][k],
            "recall_ci90": pboot["recall"][k],
            "episodes": E.episode_metrics(TI.is_alert(tv) & valid, y, years),
        }

    def group(g):
        out = {}
        for v in sorted(pd.unique(g[valid])):
            m = g[valid] == v
            prev = float(yy[m].mean())
            pr = M.pr_auc(yy[m], preds["model"][m])
            a = alerts["model"][m]
            out[str(v)] = {
                "days": int(m.sum()),
                "events": int(yy[m].sum()),
                "base_rate": prev,
                "pr_auc": pr,
                "lift": pr / prev if prev > 0 else None,
                "alert_days": int(a.sum()),
                "precision": float(yy[m][a].mean()) if a.any() else None,
                "recall": float(a[yy[m] == 1].mean()) if yy[m].any() else None,
            }
        return out

    by_year, by_vol, by_trend = (
        group(years),
        group(reg["vol"].to_numpy()),
        group(reg["trend"].to_numpy()),
    )
    base_rate = float(yy.mean())
    pm = prob_metrics["model"]
    dn = boot["diff"]["model-naive"]
    holm = S.holm([dn["p_le_0"]])[0]
    full_years = [y_ for y_ in ("2024", "2025") if y_ in by_year]
    crit = {
        "1_pr_auc_vs_naive": dn["lo"] > 0 and holm < 0.05,
        "2_brier_skill_and_ece": pm["brier_skill_vs_naive"] > 0 and pm["ece"] <= p6["degraded_ece"],
        "3_precision_ge_1_5_base": (alert_metrics["model"]["precision"] or 0) >= 1.5 * base_rate,
        "4_lift_gt_1_in_2024_2025": len(full_years) == 2
        and all((by_year[y_]["lift"] or 0) > 1 for y_ in full_years),
    }
    passed = all(crit.values())
    vs = {
        "rule_vol_pr_auc_diff": boot["diff"]["model-rule_vol"],
        "volrank_high_precision_diff": pboot["diff"]["model-volrank_high"],
        "volrank_low_precision_diff_posthoc": pboot["diff"]["model-volrank_low"],
    }
    beats_registered = (
        vs["rule_vol_pr_auc_diff"]["lo"] > 0 and vs["volrank_high_precision_diff"]["lo"] > 0
    )
    return {
        "status": "COMPLETE",
        "model_id": card["model_id"],
        "rows": {
            "first": str(idx.min().date()),
            "last": str(idx.max().date()),
            "days": int(valid.sum()),
            "abstain_days": int((~valid).sum()),
            "events": int(yy.sum()),
            "base_rate": base_rate,
        },
        "probability": prob_metrics,
        "bootstrap": boot,
        "holm_p_vs_naive": holm,
        "calibration_slope_intercept": slope_intercept(yy, preds["model"]),
        "alerts": alert_metrics,
        "precision_bootstrap": pboot,
        "by_year": by_year,
        "by_vol": by_vol,
        "by_trend": by_trend,
        "criteria": crit,
        "passed": passed,
        "versus_baselines": vs,
        "operational_recommendation": (
            "T7 candidate (still subject to prospective validation)"
            if passed and beats_registered
            else "simple rule (T7 not distinguishable from the registered baselines)"
            if passed
            else "withhold adoption"
        ),
        "sample_note": "limited evidence: events below the Phase 5 sample rule of 150"
        if yy.sum() < 150
        else "events meet the Phase 5 sample rule",
        "pr_auc_lift": pm["pr_auc"] / base_rate if base_rate > 0 else None,
    }
