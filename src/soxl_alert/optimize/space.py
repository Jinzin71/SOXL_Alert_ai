"""The bounded Optuna search space (docs/phase5_plan.md section 3) and model construction."""

from __future__ import annotations

from soxl_alert.models.baselines import LogReg, TreeModel

FEATURE_GROUPS = ("bands", "market", "price", "rsi", "stochastic", "volatility", "volume")

FIXED = {
    "random_forest": {"n_estimators": 200, "random_state": 0, "n_jobs": 4},
    "lightgbm": {
        "subsample": 0.8,
        "subsample_freq": 1,
        "random_state": 0,
        "deterministic": True,
        "force_col_wise": True,
        "num_threads": 4,
        "verbose": -1,
    },
    "xgboost": {"subsample": 0.8, "tree_method": "hist", "random_state": 0, "n_jobs": 4},
}


class NoFeatures(ValueError):
    """The trial switched every feature group off."""


def suggest(trial, families: list[str], specs, extra_groups: tuple[str, ...] = ()) -> dict:
    """One configuration: family, feature groups and the family's parameters. ``extra_groups``
    (study S3) are offered after the seven standard groups; without them nothing changes."""
    family = trial.suggest_categorical("family", list(families))
    groups = [
        g
        for g in (*FEATURE_GROUPS, *extra_groups)
        if trial.suggest_categorical(f"use_{g}", [True, False])
    ]
    if not groups:
        raise NoFeatures("no feature group selected")
    if family == "logreg":
        params = {"C": trial.suggest_float("lr_C", 1e-3, 10.0, log=True)}
    elif family == "random_forest":
        params = {
            "max_depth": trial.suggest_int("rf_max_depth", 3, 12),
            "min_samples_leaf": trial.suggest_int("rf_min_samples_leaf", 10, 200, log=True),
            "max_features": trial.suggest_float("rf_max_features", 0.1, 0.7),
        }
    elif family == "lightgbm":
        params = {
            "n_estimators": trial.suggest_int("lgb_n_estimators", 50, 400, step=50),
            "learning_rate": trial.suggest_float("lgb_learning_rate", 0.01, 0.1, log=True),
            "num_leaves": trial.suggest_int("lgb_num_leaves", 4, 31),
            "min_child_samples": trial.suggest_int("lgb_min_child_samples", 20, 300, log=True),
            "colsample_bytree": trial.suggest_float("lgb_colsample_bytree", 0.5, 1.0),
            "reg_lambda": trial.suggest_float("lgb_reg_lambda", 1e-3, 100.0, log=True),
        }
    elif family == "xgboost":
        params = {
            "n_estimators": trial.suggest_int("xgb_n_estimators", 50, 400, step=50),
            "learning_rate": trial.suggest_float("xgb_learning_rate", 0.01, 0.1, log=True),
            "max_depth": trial.suggest_int("xgb_max_depth", 2, 6),
            "min_child_weight": trial.suggest_float("xgb_min_child_weight", 1.0, 50.0, log=True),
            "colsample_bytree": trial.suggest_float("xgb_colsample_bytree", 0.5, 1.0),
            "reg_lambda": trial.suggest_float("xgb_reg_lambda", 1e-3, 100.0, log=True),
        }
    else:
        raise ValueError(f"unknown family {family}")
    columns = tuple(s.name for s in specs if s.group in groups)
    return {"family": family, "groups": groups, "columns": columns, "params": params}


def build(config: dict, name: str = "candidate"):
    fam, cols, params = config["family"], tuple(config["columns"]), dict(config["params"])
    if fam == "logreg":
        return LogReg(name=name, columns=cols, C=float(params.get("C", 1.0)))
    if fam == "rule_vol":
        from soxl_alert.models.baselines import VolRule

        return VolRule(name=name)
    return TreeModel(name=name, kind=fam, params={**FIXED.get(fam, {}), **params}, columns=cols)
