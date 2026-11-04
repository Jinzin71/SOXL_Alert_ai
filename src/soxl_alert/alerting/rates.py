"""Phase 6-2..6-4: alert-rate comparison, T8 gate and the T7 recent-years analysis.

Development period only (docs/phase6_plan.md sections 5, 6 and 12). Inputs are the outer
predictions of the Phase 5 run. For every outer year the stored specification is refitted on the
inner folds only, to recover the inner out-of-fold scores (no new selection); thresholds come from
those scores, never from the outer year. Day-level and episode-level metrics are kept apart; the
selection rule and the T8 gate use day-level metrics only.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import episodes as E
from soxl_alert.alerting import tiers as TI
from soxl_alert.features.dataset import Dataset
from soxl_alert.optimize import nested as N
from soxl_alert.optimize.calibration import slope_intercept
from soxl_alert.optimize.scoring import block_indices
from soxl_alert.optimize.targets import target_rows, targets_from_config
from soxl_alert.validation import metrics as M
from soxl_alert.validation.evaluate import regimes

VOL_RANK = "rv_20_rank_252"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class Study:
    def __init__(self, root: Path, cfg: dict, ds: Dataset):
        self.cfg, self.ds = cfg, ds
        self.p6 = cfg["phase6"]
        self.p5_dir = root / "experiments" / "phase5" / self.p6["phase5_run"]
        self.targets = targets_from_config(cfg)
        self.tree_params = cfg["baselines"].get("tree_params")
        self.oos_start = pd.Timestamp(ds.periods.final_oos_start)

    # ------------------------------------------------------------------ per-target data
    def target(self, tid: str) -> dict:
        t = self.targets[tid]
        rows = target_rows(self.ds, t)
        folds = N.nested_folds(
            rows, self.cfg["phase5"]["outer_years"], self.cfg["phase5"]["inner_years"]
        )
        X = N.aligned(self.ds.features, rows)
        res = _load(self.p5_dir / "search" / f"{tid}.json")
        stored = np.concatenate([np.asarray(f["raw"], float) for f in res["folds"]])
        again = N.refit_outer(rows, X, folds, res, tree_params=self.tree_params)
        max_diff = float(np.max(np.abs(again - stored)))
        if max_diff > 1e-9:
            raise AssertionError(
                f"{tid}: Phase 5 outer scores not reproduced (max diff {max_diff})"
            )
        vr = self.ds.features[VOL_RANK].loc[rows.index].to_numpy(dtype=float)
        per = []
        for of, fr in zip(folds, res["folds"], strict=True):
            spec = N.ModelSpec(fr["spec"]["kind"], fr["spec"]["config"], tuple(X.columns))
            ev = N.inner_eval(spec, X, rows.y, of, self.tree_params)
            m = ~np.isnan(ev["oof"])
            ref_pos = of.train[m]
            first_outer = rows.index[of.test[0]]
            ref_dates = rows.index[ref_pos]
            if ref_dates.max() >= first_outer:
                raise AssertionError("reference distribution reaches the outer year")
            per.append(
                {
                    "year": of.year,
                    "test": of.test,
                    "ref_model": ev["oof"][m],
                    "ref_vr": vr[ref_pos],
                    "ref_last_date": str(ref_dates.max().date()),
                    "first_outer_date": str(first_outer.date()),
                    "inner_folds_ok": all(
                        rows.t1.iloc[of.train[f.train]].max() < rows.index[of.train[f.test[0]]]
                        and not set(f.train) & set(f.test)
                        for f in of.inner
                    ),
                    "model": np.asarray(fr["raw"], float),
                    "cal": np.asarray(fr["cal"], float),
                    "baselines": {k: np.asarray(v, float) for k, v in fr["baselines"].items()},
                }
            )
        test = np.concatenate([p["test"] for p in per])
        dates = rows.index[test]
        if dates.max() >= self.oos_start:
            raise AssertionError("evaluation rows reach the final OOS period")
        return {
            "t": t,
            "rows": rows,
            "folds": folds,
            "per": per,
            "test": test,
            "dates": dates,
            "y": rows.y[test],
            "vr": vr[test],
            "groups": dates.year.to_numpy(),
            "max_reproduction_diff": max_diff,
        }

    def tiers_for(self, d: dict, which: str, r: float) -> tuple[np.ndarray, list[dict]]:
        out, thr_log, start = [], [], 0
        for p in d["per"]:
            n = len(p["test"])
            ref = p["ref_model"] if which == "model" else p["ref_vr"]
            score = p["model"] if which == "model" else d["vr"][start : start + n]
            start += n
            thr = TI.thresholds(ref, r, self.p6["tiers"])
            out.append(TI.assign(score, thr))
            thr_log.append({"year": p["year"], **thr})
        return np.concatenate(out), thr_log

    # ------------------------------------------------------------------ metrics
    def day_metrics(self, d, tier, mask) -> dict:
        y = d["y"][mask]
        t = tier[mask]
        a = TI.is_alert(t)
        am = M.alert_metrics(y, a)
        lead = d["rows"].lead.loc[d["dates"][mask]].to_numpy()
        exc = M.excursions(self.ds.prices, d["t"].horizon).loc[d["dates"][mask]]
        tp = a & (y == 1)
        per_tier = {}
        for code in (TI.WATCH, TI.WARNING, TI.HIGH_ALERT):
            sel = t == code
            per_tier[TI.NAMES[code]] = {
                "days": int(sel.sum()),
                "precision": float(y[sel].mean()) if sel.any() else float("nan"),
            }
        return {
            "days": int(len(y)),
            "events": int(y.sum()),
            "base_rate": float(y.mean()),
            "alert_rate": TI.alert_rate(t),
            "alert_days": int(a.sum()),
            "precision": am["precision"],
            "recall": am["recall"],
            "f1": am["f1"],
            "tiers": per_tier,
            "lead_mean": float(np.nanmean(lead[tp])) if tp.any() else float("nan"),
            "after_alert_max_up_median": float(exc["max_up"][a].median()) if a.any() else None,
            "after_alert_max_down_median": float(exc["max_down"][a].median()) if a.any() else None,
        }

    def grouped(self, d, tier, mask, groups) -> dict:
        out = {}
        y = d["y"]
        for g in sorted(pd.unique(groups[mask])):
            sel = mask & (groups == g)
            a = TI.is_alert(tier[sel])
            yy = y[sel]
            prec = float(yy[a].mean()) if a.any() else float("nan")
            out[str(g)] = {
                "days": int(sel.sum()),
                "events": int(yy.sum()),
                "base_rate": float(yy.mean()),
                "alert_days": int(a.sum()),
                "precision": prec,
                "recall": float(a[yy == 1].mean()) if yy.any() else float("nan"),
                "lift": prec / float(yy.mean()) if yy.mean() > 0 else float("nan"),
            }
        return out

    def boot(self, y, alerts: dict[str, np.ndarray], pairs, idx) -> dict:
        y = np.asarray(y, int)
        yb = y[idx]
        prec, rec, zero = {}, {}, {}
        for k, a in alerts.items():
            ab = a[idx]
            na = ab.sum(axis=1)
            tp = (ab & (yb == 1)).sum(axis=1)
            with np.errstate(invalid="ignore", divide="ignore"):
                prec[k] = np.where(na > 0, tp / na, np.nan)
                rec[k] = tp / yb.sum(axis=1)
            zero[k] = int((na == 0).sum())
        m = self.p6["bonferroni_m"]

        def ci(v):
            return {
                "lo": float(np.nanquantile(v, 0.05)),
                "hi": float(np.nanquantile(v, 0.95)),
                "lo_bonferroni": float(np.nanquantile(v, 0.05 / m)),
            }

        out = {
            "precision": {k: ci(v) for k, v in prec.items()},
            "recall": {k: ci(v) for k, v in rec.items()},
            "replicates_without_alerts": zero,
            "diff": {},
        }
        for a_, b_ in pairs:
            out["diff"][f"{a_}-{b_}"] = ci(prec[a_] - prec[b_])
        return out

    # ------------------------------------------------------------------ the study
    def run(self) -> dict:
        p6 = self.p6
        rr = p6["rate_rule"]
        reg = regimes(self.ds.features)
        out = {"inputs": {"phase5_run": p6["phase5_run"]}, "targets": {}}
        data = {tid: self.target(tid) for tid in (p6["primary"], p6["secondary"])}
        for tid, d in data.items():
            mask = ~np.isnan(d["vr"])  # model scores are never NaN; vol-rank NaN -> ABSTAIN
            idx = block_indices(
                int(mask.sum()), p6["bootstrap_reps"], p6["bootstrap_block"], p6["bootstrap_seed"]
            )
            rg = reg.loc[d["dates"]]
            tgt = {
                "key": d["t"].key,
                "horizon": d["t"].horizon,
                "max_reproduction_diff": d["max_reproduction_diff"],
                "abstain_days_volrank": int((~mask).sum()),
                "audit": {
                    "reference_before_outer_year": all(
                        p["ref_last_date"] < p["first_outer_date"] for p in d["per"]
                    ),
                    "inner_folds_separated": all(p["inner_folds_ok"] for p in d["per"]),
                    "reference": [
                        {
                            "year": p["year"],
                            "n": int(len(p["ref_model"])),
                            "last_date": p["ref_last_date"],
                            "first_outer_date": p["first_outer_date"],
                        }
                        for p in d["per"]
                    ],
                },
                "rates": {},
            }
            alerts_all = {}
            for r in p6["alert_rates"]:
                rate = {}
                for which in ("model", "volrank"):
                    tier, thr = self.tiers_for(d, which, r)
                    alerts_all[f"{which}@{r}"] = TI.is_alert(tier)[mask]
                    rate[which] = {
                        "thresholds": thr,
                        "day": self.day_metrics(d, tier, mask),
                        "by_year": self.grouped(d, tier, mask, d["groups"]),
                        "by_vol": self.grouped(d, tier, mask, rg["vol"].to_numpy()),
                        "by_trend": self.grouped(d, tier, mask, rg["trend"].to_numpy()),
                        "episodes": E.episode_metrics(
                            TI.is_alert(tier) & mask, d["y"], d["groups"]
                        ),
                    }
                tgt["rates"][str(r)] = rate
            pairs = [(f"model@{r}", f"volrank@{r}") for r in p6["alert_rates"]]
            tgt["bootstrap"] = self.boot(d["y"][mask], alerts_all, pairs, idx)
            out["targets"][tid] = tgt

        # selection rule on the primary target, day-level only
        prim = out["targets"][p6["primary"]]
        decisions = {}
        for adjusted in (False, True):
            bound = "lo_bonferroni" if adjusted else "lo"
            per_rate = {}
            for r in p6["alert_rates"]:
                x = prim["rates"][str(r)]["model"]
                base = x["day"]["base_rate"]
                ci = prim["bootstrap"]["precision"][f"model@{r}"]
                regs = [
                    v
                    for grp in ("by_vol", "by_trend")
                    for v in x[grp].values()
                    if v["events"] >= rr["min_regime_events"]
                ]
                c = {
                    "precision_lift": x["day"]["precision"] / base,
                    "lift_ok": x["day"]["precision"] >= rr["min_precision_lift"] * base,
                    "ci_ok": ci[bound] > base,
                    "years_above": sum(
                        1 for v in x["by_year"].values() if v["precision"] > v["base_rate"]
                    ),
                    "regimes_ok": all(v["precision"] > v["base_rate"] for v in regs),
                }
                c["years_ok"] = c["years_above"] >= rr["min_years_above_base"]
                c["pass"] = c["lift_ok"] and c["ci_ok"] and c["years_ok"] and c["regimes_ok"]
                per_rate[str(r)] = c
            passing = [r for r in p6["alert_rates"] if per_rate[str(r)]["pass"]]
            decisions["bonferroni" if adjusted else "primary"] = {
                "per_rate": per_rate,
                "r_star": min(passing) if passing else None,
            }
        out["rate_selection"] = decisions
        r_star = decisions["primary"]["r_star"]

        # T8 gate at r*
        p5_summary = _load(self.p5_dir / "summary.json")
        sec = out["targets"][p6["secondary"]]
        gate = {
            "r_star": r_star,
            "phase5_grade": p5_summary["grades"][f"proc_{p6['secondary']}"]["grade"],
        }
        if r_star is not None:
            g = p6["t8_gate"]
            x = sec["rates"][str(r_star)]["model"]
            base = x["day"]["base_rate"]
            b = sec["bootstrap"]
            for adjusted in (False, True):
                bound = "lo_bonferroni" if adjusted else "lo"
                c = {
                    "grade_ok": gate["phase5_grade"] == "OOS 평가 후보",
                    "precision_lift": x["day"]["precision"] / base,
                    "lift_ok": x["day"]["precision"] >= g["min_precision_lift"] * base,
                    "ci_ok": b["precision"][f"model@{r_star}"][bound] > base,
                    "years_above": sum(
                        1 for v in x["by_year"].values() if v["precision"] > v["base_rate"]
                    ),
                    "beats_volrank": b["diff"][f"model@{r_star}-volrank@{r_star}"][bound] > 0,
                }
                c["years_ok"] = c["years_above"] >= g["min_years_above_base"]
                c["include"] = all(
                    c[k] for k in ("grade_ok", "lift_ok", "ci_ok", "years_ok", "beats_volrank")
                )
                gate["bonferroni" if adjusted else "primary"] = c
        out["t8_gate"] = gate
        out["recent"] = self.recent(data[p6["primary"]], r_star, reg)
        return out

    # ------------------------------------------------------------------ 6-3
    def recent(self, d: dict, r_star, reg) -> dict:
        y, dates = d["y"], d["dates"]
        cal = np.concatenate([p["cal"] for p in d["per"]])
        base = {
            k: np.concatenate([p["baselines"][k] for p in d["per"]])
            for k in d["per"][0]["baselines"]
        }
        rg = reg.loc[dates]
        years = {}
        for yr in sorted(set(d["groups"])):
            m = d["groups"] == yr
            prev = float(y[m].mean())
            row = {
                "days": int(m.sum()),
                "events": int(y[m].sum()),
                "base_rate": prev,
                "lift_model": M.pr_auc(y[m], cal[m]) / prev,
                "ece_model": M.reliability(y[m], cal[m])[1],
                **{f"calibration_{k}": v for k, v in slope_intercept(y[m], cal[m]).items()},
                "vol_mix": {
                    k: float(v) for k, v in rg["vol"][m].value_counts(normalize=True).items()
                },
                "trend_mix": {
                    k: float(v) for k, v in rg["trend"][m].value_counts(normalize=True).items()
                },
            }
            for k in ("rule_vol", "logreg_all"):
                if k in base:
                    row[f"lift_{k}"] = M.pr_auc(y[m], base[k][m]) / prev
            years[str(yr)] = row
        rolling, w, step = [], 252, 21
        for s in range(0, len(y) - w + 1, step):
            sl = slice(s, s + w)
            prev = float(y[sl].mean())
            if prev == 0:
                continue
            rolling.append(
                {
                    "end": str(dates[s + w - 1].date()),
                    "lift_model": M.pr_auc(y[sl], cal[sl]) / prev,
                    "lift_rule_vol": M.pr_auc(y[sl], base["rule_vol"][sl]) / prev,
                }
            )
        drift = {}
        X = self.ds.features.loc[d["rows"].index]
        for of, p in zip(d["folds"], d["per"], strict=True):
            tr, te = X.iloc[of.train], X.iloc[of.test]
            shift = {}
            for c in X.columns:
                ref = np.sort(tr[c].dropna().to_numpy())
                v = te[c].dropna().to_numpy()
                if len(ref) and len(v):
                    # mid-rank percentile: ties (e.g. many zeros in count features) count half
                    lo = np.searchsorted(ref, v, side="left")
                    hi = np.searchsorted(ref, v, side="right")
                    shift[c] = abs(float(np.median((lo + hi) / 2 / len(ref))) - 0.5)
            s = pd.Series(shift).sort_values(ascending=False)
            drift[str(p["year"])] = {
                "mean_abs_median_shift": float(s.mean()),
                "top": {k: round(float(v), 3) for k, v in s.head(5).items()},
            }
        regime_r = {}
        if r_star is not None:
            for which in ("model", "volrank"):
                tier, _ = self.tiers_for(d, which, r_star)
                for yr in ("2022", "2023"):
                    m = d["groups"] == int(yr)
                    sub = {}
                    for col in ("vol", "trend"):
                        for g in sorted(rg[col][m].unique()):
                            sel = m & (rg[col].to_numpy() == g)
                            a = TI.is_alert(tier[sel])
                            sub[g] = {
                                "days": int(sel.sum()),
                                "events": int(y[sel].sum()),
                                "alert_days": int(a.sum()),
                                "precision": float(y[sel][a].mean()) if a.any() else float("nan"),
                            }
                    regime_r[f"{which}_{yr}"] = sub
        return {
            "years": years,
            "rolling_252": rolling,
            "feature_drift": drift,
            "regimes_at_r_star_2022_2023": regime_r,
        }


def perturb_oos(ds: Dataset, seed: int = 0) -> Dataset:
    """A copy of the dataset whose final-OOS rows hold random values (features, labels,
    prices). Results computed from development rows must not change."""
    import copy

    rng = np.random.default_rng(seed)
    out = copy.copy(ds)
    oos = ds.features.index >= pd.Timestamp(ds.periods.final_oos_start)
    f = ds.features.copy()
    f.loc[oos] = rng.normal(size=(int(oos.sum()), f.shape[1]))
    lab = ds.labels.copy()
    num = lab.select_dtypes("number").columns
    lab.loc[oos, num] = rng.integers(0, 2, size=(int(oos.sum()), len(num))).astype(float)
    pr = ds.prices.copy()
    pmask = pr.index >= pd.Timestamp(ds.periods.final_oos_start)
    pr.loc[pmask] = rng.uniform(1, 100, size=(int(pmask.sum()), pr.shape[1]))
    out.features, out.labels, out.prices = f, lab, pr
    return out
