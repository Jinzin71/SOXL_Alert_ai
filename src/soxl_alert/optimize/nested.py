"""Nested walk-forward (docs/phase5_plan.md section 2).

Outer folds: one per outer year, training on every earlier row (purged). Inner folds: inside the
outer training block only, one per year Y-3..Y-1. Everything that is chosen -- Optuna's
configuration, feature groups, the calibration method and its fit, the alert threshold -- is
chosen from inner out-of-fold predictions. The outer year's labels are used only to score.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import optuna
import pandas as pd

from soxl_alert.agents.adjudicate import candidate_model
from soxl_alert.live.guard import refuse_training
from soxl_alert.optimize import calibration as C
from soxl_alert.optimize import space
from soxl_alert.optimize.targets import TargetRows
from soxl_alert.validation import metrics as M
from soxl_alert.validation.splits import Fold, walk_forward_years


def aligned(X: pd.DataFrame, rows: TargetRows) -> pd.DataFrame:
    """The feature rows of the target's dates, in the same order. Fold positions index the
    target rows, so every function below needs X in exactly this alignment."""
    out = X.loc[rows.index]
    check_aligned(out, rows)
    return out


def check_aligned(X: pd.DataFrame, rows: TargetRows) -> None:
    if len(X) != len(rows.y) or not X.index.equals(rows.index):
        raise ValueError("features are not aligned with the target rows; use aligned(X, rows)")


@dataclass
class OuterFold:
    year: int
    train: np.ndarray  # positions in the target rows
    test: np.ndarray
    inner: list[Fold]  # positions relative to ``train``


def nested_folds(rows: TargetRows, outer_years: list[int], n_inner: int) -> list[OuterFold]:
    outer = walk_forward_years(rows.index, rows.t1, outer_years)
    out = []
    for year, fold in zip(outer_years, outer, strict=True):
        idx = rows.index[fold.train]
        inner = walk_forward_years(idx, rows.t1.loc[idx], list(range(year - n_inner, year)))
        out.append(OuterFold(year, fold.train, fold.test, inner))
    return out


@dataclass
class ModelSpec:
    """A model that can be rebuilt with a different feature list (random-subset and VIX
    controls). ``kind`` = "space" (an Optuna configuration) or "agent" (a Phase 4 proposal)."""

    kind: str
    config: dict
    all_columns: tuple[str, ...] = field(default=())

    @property
    def columns(self) -> tuple[str, ...]:
        if self.kind == "space":
            return tuple(self.config["columns"])
        feats = self.config["features"]
        return tuple(self.all_columns) if feats == "all" else tuple(feats)

    def with_columns(self, cols) -> ModelSpec:
        cols = tuple(cols)
        if self.kind == "space":
            return ModelSpec("space", {**self.config, "columns": cols}, self.all_columns)
        return ModelSpec("agent", {**self.config, "features": list(cols)}, self.all_columns)

    def make(self, tree_params: dict | None = None):
        if self.kind == "space":
            return space.build(self.config)
        return candidate_model(self.config, tree_params)

    def describe(self) -> dict:
        if self.kind == "space":
            return {k: self.config[k] for k in ("family", "groups", "params")} | {
                "n_features": len(self.config["columns"])
            }
        return {
            "family": self.config["model_family"],
            "params": self.config.get("parameters") or {},
            "n_features": len(self.columns),
        }


def inner_eval(spec: ModelSpec, X: pd.DataFrame, y: np.ndarray, of: OuterFold, tree_params=None):
    refuse_training("inner evaluation", X)
    if len(X) != len(y):
        raise ValueError("features are not aligned with the target rows")
    Xtr, ytr = X.iloc[of.train], y[of.train]
    oof = np.full(len(of.train), np.nan)
    year = np.zeros(len(of.train), dtype=int)
    per = []
    for f in of.inner:
        model = spec.make(tree_params).fit(Xtr.iloc[f.train], ytr[f.train])
        p = model.predict_proba(Xtr.iloc[f.test])
        oof[f.test] = p
        yy = ytr[f.test]
        yr = int(Xtr.index[f.test[0]].year)
        year[f.test] = yr
        prev = float(yy.mean())
        pr = M.pr_auc(yy, p)
        naive = np.full(len(yy), float(ytr[f.train].mean()))
        bn = M.brier(yy, naive)
        per.append(
            {
                "year": yr,
                "n": int(len(yy)),
                "events": int(yy.sum()),
                "pr_auc": pr,
                "lift": pr / prev if prev > 0 else float("nan"),
                "brier_skill": 1 - M.brier(yy, p) / bn if bn > 0 else float("nan"),
            }
        )
    return {"oof": oof, "year": year, "per_year": per}


def objective(per_year: list[dict], penalty: float) -> float:
    logs = [math.log2(r["lift"]) for r in per_year if np.isfinite(r["lift"]) and r["lift"] > 0]
    if len(logs) < 2:
        return float("nan")
    return float(np.mean(logs) - penalty * np.std(logs, ddof=1))


def _inner_summary(ev: dict, y_train: np.ndarray) -> dict:
    m = ~np.isnan(ev["oof"])
    p, yy = ev["oof"][m], y_train[m]
    _, ece = M.reliability(yy, p)
    thr = float(np.quantile(p, 1 - yy.mean())) if 0 < yy.mean() < 1 else float("nan")
    am = M.alert_metrics(yy, p >= thr)
    return {
        "inner_ece": ece,
        "inner_precision": am["precision"],
        "inner_recall": am["recall"],
        "inner_alert_rate": am["alert_rate"],
        "inner_mean_brier_skill": float(np.nanmean([r["brier_skill"] for r in ev["per_year"]])),
        "inner_per_year": ev["per_year"],
    }


def search(
    X: pd.DataFrame,
    y: np.ndarray,
    of: OuterFold,
    specs,
    pcfg: dict,
    seed: int,
    log_path: Path | None = None,
):
    """Optuna TPE inside the inner folds of one outer fold. Every trial (complete, failed) is
    logged. Returns the best (spec, inner evaluation, study info)."""
    refuse_training("model search", X)
    oc = pcfg["optuna"]
    all_cols = tuple(s.name for s in specs)
    kept: dict[int, tuple[ModelSpec, dict]] = {}

    def obj(trial):
        try:
            cfgm = space.suggest(trial, oc["families"], specs)
            spec = ModelSpec("space", cfgm, all_cols)
            ev = inner_eval(spec, X, y, of)
            val = objective(ev["per_year"], oc["stability_penalty"])
            summ = _inner_summary(ev, y[of.train])
            for k, v in summ.items():
                trial.set_user_attr(k, v)
            trial.set_user_attr("n_features", len(cfgm["columns"]))
            if not np.isfinite(val):
                raise ValueError("objective not finite (fewer than 2 inner years with events)")
        except Exception as e:  # recorded as a FAIL trial with its reason
            trial.set_user_attr("error", f"{type(e).__name__}: {e}")
            raise
        kept[trial.number] = (spec, ev)
        return val

    sampler = optuna.samplers.TPESampler(seed=seed, n_startup_trials=oc["startup_trials"])
    study = optuna.create_study(direction="maximize", sampler=sampler)
    study.optimize(obj, n_trials=oc["trials"], timeout=oc["timeout_s"], catch=(Exception,))
    rows = []
    for t in study.trials:
        r = {"number": t.number, "state": t.state.name, "value": t.value}
        r |= {f"param_{k}": v for k, v in t.params.items()}
        r |= {k: v for k, v in t.user_attrs.items() if k != "inner_per_year"}
        for py in t.user_attrs.get("inner_per_year", []):
            r[f"pr_auc_{py['year']}"] = py["pr_auc"]
            r[f"lift_{py['year']}"] = py["lift"]
        if t.datetime_start and t.datetime_complete:
            r["seconds"] = (t.datetime_complete - t.datetime_start).total_seconds()
        rows.append(r)
    trials = pd.DataFrame(rows)
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        trials.to_csv(log_path, index=False, float_format="%.6g")
    done = [t for t in study.trials if t.state.name == "COMPLETE"]
    if not done:
        raise RuntimeError(f"outer {of.year}: no completed trial")
    best = sorted(done, key=lambda t: (-t.value, t.number))[0]
    states = trials["state"].value_counts().to_dict()
    info = {
        "n_trials": len(study.trials),
        "states": {str(k): int(v) for k, v in states.items()},
        "timeout_hit": len(study.trials) < oc["trials"],
        "best_trial": best.number,
        "best_value": best.value,
    }
    spec, ev = kept[best.number]
    return spec, ev, info


def calibrate_and_threshold(ev: dict, y_train: np.ndarray, pcfg: dict) -> dict:
    m = ~np.isnan(ev["oof"])
    p, yy, years = ev["oof"][m], y_train[m], ev["year"][m]
    method, scores = C.select(p, yy, years, pcfg["calibration_methods"])
    cal = C.Calibrator(method).fit(p, yy)
    pc = cal.transform(p)
    prev = float(yy.mean())
    best = None
    choices = []
    for k in pcfg["alert_rate_multipliers"]:
        rate = min(k * prev, 0.99)
        thr = float(np.quantile(pc, 1 - rate))
        am = M.alert_metrics(yy, pc >= thr)
        choices.append(
            {
                "k": k,
                "threshold": thr,
                "f1": am["f1"],
                "precision": am["precision"],
                "recall": am["recall"],
                "alert_rate": am["alert_rate"],
            }
        )
        if best is None or am["f1"] > best["f1"] + 1e-12:
            best = choices[-1]
    calibrators = {mm: C.Calibrator(mm).fit(p, yy) for mm in C.SIMPLEST_FIRST}
    return {
        "method": method,
        "brier_loyo": scores,
        "calibrator": cal,
        "all_calibrators": calibrators,
        "k": best["k"],
        "threshold": best["threshold"],
        "threshold_choices": choices,
        "inner_prevalence": prev,
    }


def run_target(
    rows: TargetRows,
    X: pd.DataFrame,
    folds: list[OuterFold],
    pcfg: dict,
    choose: Callable[[OuterFold, int], tuple[ModelSpec, dict, dict]],
    baselines: Callable[[], list],
    tree_params: dict | None = None,
) -> dict:
    """For every outer fold: choose (inner), calibrate and threshold (inner), refit on the outer
    training block, predict the outer year. Baseline models are refitted on the same blocks."""
    check_aligned(X, rows)
    y = rows.y
    per = []
    for i, of in enumerate(folds):
        spec, ev, info = choose(of, i)
        ct = calibrate_and_threshold(ev, y[of.train], pcfg)
        model = spec.make(tree_params).fit(X.iloc[of.train], y[of.train])
        raw = model.predict_proba(X.iloc[of.test])
        cal = ct["calibrator"].transform(raw)
        base = {}
        for b in baselines():
            b.fit(X.iloc[of.train], y[of.train])
            base[b.name] = b.predict_proba(X.iloc[of.test]).tolist()
        per.append(
            {
                "year": of.year,
                "n_train": int(len(of.train)),
                "n_test": int(len(of.test)),
                "test_events": int(y[of.test].sum()),
                "test": of.test.tolist(),
                "spec": {"kind": spec.kind, "config": spec.config},
                "chosen": spec.describe(),
                "search": info,
                "inner_per_year": ev["per_year"],
                "calibration": {"method": ct["method"], "brier_loyo": ct["brier_loyo"]},
                "alert": {
                    "k": ct["k"],
                    "threshold": ct["threshold"],
                    "choices": ct["threshold_choices"],
                },
                "raw": raw.tolist(),
                "cal": cal.tolist(),
                "cal_all": {m: c.transform(raw).tolist() for m, c in ct["all_calibrators"].items()},
                "alerts": (cal >= ct["threshold"]).tolist(),
                "baselines": base,
            }
        )
    return {"target": rows.target.tid, "key": rows.target.key, "folds": per}


def refit_outer(
    rows: TargetRows,
    X: pd.DataFrame,
    folds: list[OuterFold],
    result: dict,
    y: np.ndarray | None = None,
    columns_for=None,
    tree_params=None,
) -> np.ndarray:
    """Re-run the outer step with each fold's chosen spec (no new selection): used by the
    permutation, random-subset and VIX controls. ``columns_for(i, spec)`` may replace the
    feature list. Returns pooled raw outer predictions in fold order."""
    check_aligned(X, rows)
    y = rows.y if y is None else y
    out = []
    for i, (of, fr) in enumerate(zip(folds, result["folds"], strict=True)):
        all_cols = tuple(X.columns)
        spec = ModelSpec(fr["spec"]["kind"], fr["spec"]["config"], all_cols)
        if columns_for is not None:
            spec = spec.with_columns(columns_for(i, spec))
        model = spec.make(tree_params).fit(X.iloc[of.train], y[of.train])
        out.append(model.predict_proba(X.iloc[of.test]))
    return np.concatenate(out)
