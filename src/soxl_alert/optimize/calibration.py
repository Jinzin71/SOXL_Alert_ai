"""Probability calibration fitted on inner out-of-fold predictions only (plan section 4)."""

from __future__ import annotations

import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from soxl_alert.live.guard import refuse_training
from soxl_alert.validation import metrics as M

EPS = 1e-6
SIMPLEST_FIRST = ("none", "platt", "isotonic")


def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))[:, None]


class Calibrator:
    def __init__(self, method: str):
        if method not in SIMPLEST_FIRST:
            raise ValueError(f"unknown calibration method {method}")
        self.method = method
        self.model_ = None

    def fit(self, p, y):
        refuse_training("calibration fit")
        y = np.asarray(y, dtype=int)
        if self.method == "platt" and 0 < y.sum() < len(y):
            self.model_ = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(p), y)
        elif self.method == "isotonic" and 0 < y.sum() < len(y):
            self.model_ = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(
                np.asarray(p, dtype=float), y
            )
        return self

    def transform(self, p):
        p = np.asarray(p, dtype=float)
        if self.model_ is None:
            return p
        if self.method == "platt":
            return self.model_.predict_proba(_logit(p))[:, 1]
        return self.model_.predict(p)


def select(p, y, years, methods=SIMPLEST_FIRST) -> tuple[str, dict]:
    """Leave-one-inner-year-out Brier for each method; the lowest wins, ties go to the simpler."""
    p, y, years = np.asarray(p, float), np.asarray(y, int), np.asarray(years)
    scores = {}
    for m in methods:
        briers = []
        for yr in np.unique(years):
            tr, te = years != yr, years == yr
            if tr.sum() == 0 or te.sum() == 0:
                continue
            briers.append(M.brier(y[te], Calibrator(m).fit(p[tr], y[tr]).transform(p[te])))
        scores[m] = float(np.mean(briers)) if briers else float("inf")
    order = [m for m in SIMPLEST_FIRST if m in methods]
    best = min(order, key=lambda m: (round(scores[m], 12), order.index(m)))
    return best, scores


def slope_intercept(y, p) -> dict:
    """Calibration slope and intercept: logistic regression of y on logit(p) (1 and 0 = ideal)."""
    y = np.asarray(y, dtype=int)
    if not 0 < y.sum() < len(y):
        return {"slope": float("nan"), "intercept": float("nan")}
    lr = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(p), y)
    return {"slope": float(lr.coef_[0][0]), "intercept": float(lr.intercept_[0])}
