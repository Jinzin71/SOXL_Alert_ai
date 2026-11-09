"""S2 nested walk-forward with alert-usefulness metrics (reports/phase8c_success_criteria_v2.md).

Every outer year Y: train on earlier rows only (purged), inner folds Y-3..Y-1, threshold t(r*)
from the inner out-of-fold raw scores, alert = score >= t(r*). The candidate's configuration is
chosen per outer year by Optuna on the inner folds; the T7 reference is the T7 card's fixed spec
refitted the same way; rule_vol alerts use rv_20_rank_252 with the same threshold rule. Data come
from ``StudyContext`` only (firewall); this module never opens a file itself.
"""

from __future__ import annotations

import datetime as dt
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import optuna
import pandas as pd

from soxl_alert.alerting import episodes as E
from soxl_alert.alerting import tiers as TI
from soxl_alert.optimize import calibration as C
from soxl_alert.optimize import nested as N
from soxl_alert.optimize import space
from soxl_alert.optimize.targets import Target, TargetRows
from soxl_alert.validation import metrics as M

VOL_RANK = "rv_20_rank_252"
FAMILY_ORDER = ("logreg", "random_forest", "lightgbm", "xgboost")
CARD = "models/registry/T7-F6-20261104T235208Z/card.json"


# ----------------------------------------------------------------------------- rows and folds
def study_rows(ds, target: Target, cap: dt.date, warmup: int) -> TargetRows:
    """Rows after the warm-up whose label is known and whose label outcome bar <= cap."""
    lab = ds.labels
    base = f"{target.scenario}__h{target.horizon}"
    up, down = lab[f"{base}__up"], lab[f"{base}__down"]
    y_all = pd.concat([up, down], axis=1).max(axis=1, skipna=False)
    t1 = pd.to_datetime(lab[f"{base}__t1"])
    pos = np.arange(len(ds.features.index))
    keep = (pos >= warmup) & y_all.notna().to_numpy() & (t1 <= pd.Timestamp(cap)).to_numpy()
    idx = ds.features.index[keep]
    lead = pd.concat(
        [lab[f"{base}__first_up"].loc[idx], lab[f"{base}__first_down"].loc[idx]], axis=1
    ).min(axis=1)
    cls = lab.get(f"{base}__cls")
    return TargetRows(
        target,
        idx,
        y_all.loc[idx].astype(int).to_numpy(),
        lab[f"{base}__t1"].loc[idx],
        cls.loc[idx] if cls is not None else None,
        lead,
    )


def reference_positions(of: N.OuterFold) -> np.ndarray:
    """Positions (in the target rows) of the inner test rows: the threshold reference S."""
    rel = np.concatenate([f.test for f in of.inner])
    return of.train[np.sort(rel)]


# ----------------------------------------------------------------------------- search
class _Restricted:
    """Optuna trial wrapper: feature groups outside ``groups`` are answered False without
    being asked, so ``space.suggest`` only searches the allowed groups."""

    def __init__(self, trial, groups):
        self._t, self._groups = trial, set(groups)

    def suggest_categorical(self, name, choices):
        if name.startswith("use_") and name[4:] not in self._groups:
            return False
        return self._t.suggest_categorical(name, choices)

    def __getattr__(self, item):
        return getattr(self._t, item)


def inner_precision(oof: np.ndarray, y: np.ndarray, r: float) -> float:
    m = ~np.isnan(oof)
    p, yy = oof[m], y[m]
    thr = TI.threshold(p, r)
    a = p >= thr
    return float(yy[a].mean()) if a.any() else float("nan")


def search(X, y, of, specs, cfg: dict, seed: int, log_path: Path | None = None):
    """Optuna TPE on the inner folds of one outer fold; objective 'p5_lift' (Phase 5) or
    'inner_precision' (pooled inner OOF precision at r*). Every trial is logged."""
    all_cols = tuple(s.name for s in specs)
    kept: dict[int, tuple] = {}

    def obj(trial):
        try:
            extra = tuple(cfg.get("extra_groups", ()))
            cfgm = space.suggest(
                _Restricted(trial, [*cfg["groups"], *extra]), cfg["families"], specs, extra
            )
            spec = N.ModelSpec("space", cfgm, all_cols)
            ev = N.inner_eval(spec, X, y, of)
            if cfg["objective"] == "p5_lift":
                val = N.objective(ev["per_year"], cfg["stability_penalty"])
            elif cfg["objective"] == "inner_precision":
                val = inner_precision(ev["oof"], y[of.train], cfg["r_star"])
            else:
                raise ValueError(f"unknown objective {cfg['objective']}")
            trial.set_user_attr("n_features", len(cfgm["columns"]))
            if not np.isfinite(val):
                raise ValueError("objective not finite")
        except Exception as e:
            trial.set_user_attr("error", f"{type(e).__name__}: {e}")
            raise
        kept[trial.number] = (spec, ev)
        return val

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    sampler = optuna.samplers.TPESampler(seed=seed, n_startup_trials=cfg["startup_trials"])
    study = optuna.create_study(direction="maximize", sampler=sampler)
    study.optimize(obj, n_trials=cfg["trials"], catch=(Exception,))
    rows = []
    for t in study.trials:
        r = {"number": t.number, "state": t.state.name, "value": t.value}
        r |= {f"param_{k}": v for k, v in t.params.items()}
        r |= dict(t.user_attrs)
        rows.append(r)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).to_csv(log_path, index=False, float_format="%.6g")
    done = [t for t in study.trials if t.state.name == "COMPLETE"]
    if not done:
        raise RuntimeError(f"outer {of.year}: no completed trial")
    best = sorted(done, key=lambda t: (-t.value, t.number))[0]
    states = pd.Series([t.state.name for t in study.trials]).value_counts().to_dict()
    info = {
        "n_trials": len(study.trials),
        "states": {str(k): int(v) for k, v in states.items()},
        "best_trial": best.number,
        "best_value": best.value,
    }
    spec, ev = kept[best.number]
    return spec, ev, info


# ----------------------------------------------------------------------------- outer step
def outer_scores(spec, X, y, of, ev, calibration_methods):
    """Refit on the outer training block, score the outer year, threshold from the inner OOF.
    Calibration (report only) is chosen on the inner OOF as in Phase 5."""
    model = spec.make().fit(X.iloc[of.train], y[of.train])
    raw = model.predict_proba(X.iloc[of.test])
    m = ~np.isnan(ev["oof"])
    ref = ev["oof"][m]
    method, _ = C.select(ref, y[of.train][m], ev["year"][m], calibration_methods)
    cal = C.Calibrator(method).fit(ref, y[of.train][m]).transform(raw)
    return raw, ref, method, cal


@dataclass
class FoldOut:
    year: int
    test: np.ndarray
    score: np.ndarray
    threshold: float
    alerts: np.ndarray
    ref_n: int
    info: dict

    def to_json(self) -> dict:
        return {
            "year": self.year,
            "test": self.test.tolist(),
            "score": [None if not np.isfinite(v) else float(v) for v in self.score],
            "threshold": self.threshold,
            "alerts": self.alerts.astype(int).tolist(),
            "ref_n": self.ref_n,
            "info": self.info,
        }


def run_model(rows, X, folds, r_star, choose, calibration_methods) -> list[FoldOut]:
    """``choose(of) -> (spec, ev, info)`` gives each outer year's model and inner evaluation."""
    out = []
    y = rows.y
    for of in folds:
        spec, ev, info = choose(of)
        raw, ref, method, cal = outer_scores(spec, X, y, of, ev, calibration_methods)
        thr = TI.threshold(ref, r_star)
        yy = y[of.test]
        info = {
            **info,
            "chosen": spec.describe(),
            "spec": spec.config,
            "calibration": method,
            "brier_raw": M.brier(yy, raw),
            "brier_cal": M.brier(yy, cal),
            "ece_cal": M.reliability(yy, cal)[1],
            "pr_auc": M.pr_auc(yy, raw),
        }
        out.append(FoldOut(of.year, of.test, raw, thr, raw >= thr, int(len(ref)), info))
    return out


def run_rule_vol(rows, X, folds, r_star) -> list[FoldOut]:
    vr = X[VOL_RANK].to_numpy(dtype=float)
    out = []
    for of in folds:
        ref = vr[reference_positions(of)]
        ref = ref[~np.isnan(ref)]
        thr = TI.threshold(ref, r_star)
        s = vr[of.test]
        out.append(
            FoldOut(of.year, of.test, s, thr, np.nan_to_num(s, nan=-np.inf) >= thr, len(ref), {})
        )
    return out


def card_spec(root: Path, all_cols) -> N.ModelSpec:
    card = json.loads((Path(root) / CARD).read_text(encoding="utf-8"))
    return N.ModelSpec("space", card["spec"]["config"], tuple(all_cols))


# ----------------------------------------------------------------------------- metrics
def lead_stats(y, alerts, lead, groups) -> dict:
    """Clusters of consecutive event days within an outer year; lead = position of the cluster's
    first touch minus the first alert day inside the cluster (sessions)."""
    leads, detected = [], 0
    clusters = E.runs(y == 1, groups)
    for s, e in clusters:
        hit = np.flatnonzero(alerts[s : e + 1])
        if not len(hit):
            continue
        detected += 1
        first_touch = s + (lead[s] if np.isfinite(lead[s]) else 0)
        leads.append(float(first_touch - (s + hit[0])))
    return {
        "clusters": len(clusters),
        "detected": detected,
        "detected_share": detected / len(clusters) if clusters else float("nan"),
        "lead_median": float(np.median(leads)) if leads else float("nan"),
        "lead_ge_1_share": float(np.mean(np.asarray(leads) >= 1)) if leads else float("nan"),
    }


def metrics(y, alerts, lead=None, groups=None) -> dict:
    y = np.asarray(y, int)
    a = np.asarray(alerts, bool)
    n, ev, na = len(y), int(y.sum()), int(a.sum())
    tp = int((a & (y == 1)).sum())
    prec = tp / na if na else float("nan")
    rec = tp / ev if ev else float("nan")
    out = {
        "rows": n,
        "events": ev,
        "base_rate": ev / n if n else float("nan"),
        "alert_days": na,
        "alert_rate": na / n if n else float("nan"),
        "hits": tp,
        "precision": prec,
        "recall": rec,
        "miss_rate": 1 - rec if ev else float("nan"),
        "false_alarms_per_year": (na - tp) * 252 / n if n else float("nan"),
    }
    if lead is not None and groups is not None:
        out["lead"] = lead_stats(y, a, np.asarray(lead, float), np.asarray(groups))
    return out


def pooled(rows, folds: list[FoldOut], years=None) -> tuple:
    fs = [f for f in folds if years is None or f.year in years]
    test = np.concatenate([f.test for f in fs])
    alerts = np.concatenate([f.alerts for f in fs])
    groups = np.concatenate([np.full(len(f.test), f.year) for f in fs])
    return test, alerts, groups


def period_metrics(rows, folds, years=None) -> dict:
    test, alerts, groups = pooled(rows, folds, years)
    lead = rows.lead.to_numpy(dtype=float)[test]
    out = metrics(rows.y[test], alerts, lead, groups)
    out["by_year"] = {
        str(g): metrics(rows.y[test][groups == g], alerts[groups == g])
        for g in sorted(set(groups.tolist()))
    }
    return out


def judge(cand: dict, rule_vol: dict, t7: dict) -> dict:
    """Criteria C1-C4 and gate G1 (reports/phase8c_success_criteria_v2.md section 1)."""
    gate = cand["events"] >= 50 and cand["alert_days"] >= 30
    p = cand["precision"]
    c = {
        "C1_precision_ge_1.5x_base": bool(p >= 1.5 * cand["base_rate"]),
        "C2_precision_ge_rule_vol": bool(p >= rule_vol["precision"]),
        "C3_precision_ge_t7_minus_0.03": bool(p >= t7["precision"] - 0.03),
        "C4_alert_rate_10_20pct": bool(0.10 <= cand["alert_rate"] <= 0.20),
    }
    verdict = "INSUFFICIENT_SAMPLE" if not gate else ("PASS" if all(c.values()) else "FAIL")
    return {"G1_sample_gate": bool(gate), **c, "verdict": verdict}


def improvement_margin(precision: float, alert_days: int) -> float:
    return 1.645 * math.sqrt(precision * (1 - precision) / alert_days)


def simplicity_key(folds: list[FoldOut]) -> tuple:
    nf = np.mean([f.info["chosen"]["n_features"] for f in folds])
    fam = max(FAMILY_ORDER.index(f.info["chosen"]["family"]) for f in folds)
    return (float(nf), fam)


# ----------------------------------------------------------------------------- deff (M1)
def acf(x: np.ndarray, groups: np.ndarray, kmax: int) -> np.ndarray:
    """Autocorrelation pooled within groups (lags never cross a group change)."""
    x = np.asarray(x, float)
    xc = x - x.mean()
    var = (xc * xc).mean()
    out = []
    for k in range(1, kmax + 1):
        same = groups[k:] == groups[:-k]
        out.append(float((xc[k:][same] * xc[:-k][same]).mean() / var) if same.any() else 0.0)
    return np.asarray(out)


def deff(rho: np.ndarray) -> dict:
    """1 + 2*sum(rho_k) truncated at the first non-positive lag, and a Bartlett-weighted sum."""
    k = int(np.argmax(rho <= 0)) if (rho <= 0).any() else len(rho)
    trunc = 1 + 2 * float(rho[:k].sum())
    w = 1 - np.arange(1, len(rho) + 1) / (len(rho) + 1)
    return {"truncated": trunc, "bartlett": 1 + 2 * float((w * rho).sum()), "cut_lag": k}
