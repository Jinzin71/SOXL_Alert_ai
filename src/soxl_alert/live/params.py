"""The T7 frozen card's fitted parameters, exported once, scored without retraining.

The registry card stores the specification and a fingerprint, not the weights; the alert engine
rebuilds the model from the development store and checks the fingerprint. GitHub Actions has no
development store (``data/raw`` is not in Git), so the fitted logistic pipeline (median imputer,
standard scaler, coefficients) is exported here ONCE from the fingerprint-verified rebuild, with
the feature rows of the card's fingerprint dates. ``verify`` re-scores those rows and must give the
card's fingerprint SHA-256 exactly; live scoring uses only these numbers (no fit).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

CARD = Path("models/registry/T7-F6-20261104T235208Z/card.json")
PARAMS = Path("models/live/T7-F6-20261104T235208Z.params.json")


class ParamsMismatch(RuntimeError):
    pass


def export(root: Path, cfg: dict) -> Path:
    """Rebuild the frozen model exactly as the alert engine does and write its parameters."""
    import copy

    from soxl_alert.alerting.freeze import fingerprint, rebuild
    from soxl_alert.features.dataset import build_dataset

    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = False  # the development rows the card was fitted on
    card_bytes = (root / CARD).read_bytes()
    card = json.loads(card_bytes)
    ds = build_dataset(sealed, root)
    model, ok, sha = rebuild(card, ds, sealed)
    if not ok:
        raise ParamsMismatch(f"rebuild fingerprint {sha[:12]} != card")
    pipe = model.model_
    cols = list(model.used_)
    dates = card["fingerprint"]["dates"]
    X = ds.features.loc[pd.DatetimeIndex(dates), cols]
    if fingerprint(model, ds.features, dates) != card["fingerprint"]["sha256"]:
        raise ParamsMismatch("fingerprint rows do not reproduce the card")
    out = {
        "model_id": card["model_id"],
        "card_sha256": hashlib.sha256(card_bytes).hexdigest(),
        "family": "logreg",
        "columns": cols,
        "imputer_median": pipe[0].statistics_.tolist(),
        "scaler_mean": pipe[1].mean_.tolist(),
        "scaler_scale": pipe[1].scale_.tolist(),
        "coef": pipe[2].coef_[0].tolist(),
        "intercept": float(pipe[2].intercept_[0]),
        "fingerprint": {
            "dates": dates,
            "sha256": card["fingerprint"]["sha256"],
            "rows": X.to_numpy().tolist(),
        },
        "note": "exported from the fingerprint-verified rebuild (decision record 23); no refit in "
        "live scoring",
    }
    path = root / PARAMS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return path


class FrozenT7:
    """Scores feature rows with the exported parameters (numpy only, no fit)."""

    def __init__(self, params: dict):
        self.p = params
        self.columns = list(params["columns"])
        self.used_ = tuple(self.columns)
        self.med = np.asarray(params["imputer_median"], float)
        self.mean = np.asarray(params["scaler_mean"], float)
        self.scale = np.asarray(params["scaler_scale"], float)
        self.coef = np.asarray(params["coef"], float)
        self.b = float(params["intercept"])

    @classmethod
    def load(cls, root: Path, card: dict | None = None) -> FrozenT7:
        p = json.loads((Path(root) / PARAMS).read_text(encoding="utf-8"))
        card_bytes = (Path(root) / CARD).read_bytes()
        if hashlib.sha256(card_bytes).hexdigest() != p["card_sha256"]:
            raise ParamsMismatch("the registry card changed since the parameters were exported")
        m = cls(p)
        m.verify()
        return m

    def z(self, X: pd.DataFrame) -> np.ndarray:
        x = X[self.columns].to_numpy(dtype=float)
        x = np.where(np.isnan(x), self.med, x)
        return (x - self.mean) / self.scale

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-(self.z(X) @ self.coef + self.b)))

    def contributions(self, X: pd.DataFrame, top: int = 5) -> list[dict]:
        z = self.z(X)[0]
        vals = pd.Series(self.coef * z, index=self.columns)
        s = vals.reindex(vals.abs().sort_values(ascending=False).index).head(top)
        return [
            {
                "feature": k,
                "contribution": round(float(v), 4),
                "value": round(float(X.iloc[0][k]), 4) if pd.notna(X.iloc[0][k]) else None,
            }
            for k, v in s.items()
        ]

    def verify(self) -> None:
        f = self.p["fingerprint"]
        X = pd.DataFrame(f["rows"], columns=self.columns)
        p = self.predict_proba(X)
        sha = hashlib.sha256(json.dumps([round(float(v), 10) for v in p]).encode()).hexdigest()
        if sha != f["sha256"]:
            raise ParamsMismatch(f"parameters do not reproduce the card fingerprint ({sha[:12]})")
