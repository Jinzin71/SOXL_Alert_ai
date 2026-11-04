"""Phase 5 orchestration: stages with checkpoints under ``experiments/phase5/<run>/``.

Stages (each skips work whose output file already exists, so an interrupted run resumes):

1. ``search``   -- nested Optuna procedure for every target T1..T7;
2. ``agents``   -- the eight Phase 4 shortlisted proposals, fixed (calibration and threshold
                   chosen in the inner folds only);
3. ``controls`` -- permutation, random feature subsets, VIX lag/removal for every result;
4. ``summary``  -- pooled outer scores, bootstrap, Holm/BH, regimes, direction tests, grades.

Only development rows are used (``target_rows`` refuses OOS dates). This module never imports
the final-evaluation token.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import optuna
import pandas as pd

from soxl_alert.agents.adjudicate import best_phase3
from soxl_alert.features.dataset import Dataset, frame_sha256
from soxl_alert.models.baselines import CHART_GROUPS, make_models
from soxl_alert.optimize import controls as K
from soxl_alert.optimize import nested as N
from soxl_alert.optimize import scoring as S
from soxl_alert.optimize.targets import Target, target_rows, targets_from_config
from soxl_alert.validation import metrics as M
from soxl_alert.validation.evaluate import regimes

STAGES = ("search", "agents", "controls", "summary")


def _json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(obj, indent=1, ensure_ascii=False, default=_default) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def _default(o):
    if isinstance(o, np.integer | np.bool_):
        return o.item()
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def git_state(root: Path) -> str:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        return head + ("+dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


class Phase5:
    def __init__(
        self,
        root: Path,
        cfg: dict,
        ds: Dataset,
        run_id: str | None = None,
        out_root: Path | None = None,
    ):
        self.root, self.cfg, self.ds = root, cfg, ds
        self.pcfg = cfg["phase5"]
        self.bcfg = cfg["baselines"]
        self.targets = targets_from_config(cfg)
        cfg_hash = hashlib.sha256(
            json.dumps(
                {k: cfg[k] for k in ("phase5", "baselines", "research", "labels")},
                sort_keys=True,
                default=str,
            ).encode()
        ).hexdigest()
        if run_id is None:
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            run_id = f"P5-{stamp}-{cfg_hash[:8]}"
        self.run_id = run_id
        self.dir = (out_root or root / "experiments" / "phase5") / run_id
        self.X = ds.features
        self.p3 = _load(root / "reports" / "phase3_baselines.json")["results"]
        meta_path = self.dir / "meta.json"
        if not meta_path.exists():
            _json(
                meta_path,
                {
                    "run_id": run_id,
                    "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
                    "git_commit": git_state(root),
                    "config_sha256": cfg_hash,
                    "phase5_config": self.pcfg,
                    "final_oos_start": str(ds.periods.final_oos_start),
                    "data_sha256": {
                        "features": frame_sha256(ds.features),
                        "labels_dev": frame_sha256(ds.labels.loc[ds.dev_mask]),
                    },
                    "optuna_version": optuna.__version__,
                },
            )
        self._rows, self._folds = {}, {}

    # ------------------------------------------------------------------ helpers
    def rows(self, t: Target):
        if t.tid not in self._rows:
            self._rows[t.tid] = target_rows(self.ds, t)
            self._folds[t.tid] = N.nested_folds(
                self._rows[t.tid], self.pcfg["outer_years"], self.pcfg["inner_years"]
            )
        return self._rows[t.tid], self._folds[t.tid]

    def Xr(self, t: Target) -> pd.DataFrame:
        """Features aligned with the target rows (fold positions index these rows)."""
        rows, _ = self.rows(t)
        return N.aligned(self.X, rows)

    def fixed_best(self, key: str) -> str:
        return best_phase3(self.p3, key) if key in self.p3 else "logreg_all"

    def baselines(self, key: str):
        chart = [s.name for s in self.ds.specs if s.group in CHART_GROUPS]
        best = self.fixed_best(key)
        keep = {"naive", "rule_vol", "logreg_all", best}

        def make():
            ms = make_models(chart, self.bcfg["logreg_C"], self.bcfg.get("tree_params"))
            return [m for m in ms if m.name in keep]

        return make

    def target_for_key(self, key: str) -> Target:
        sc, h, d = key.split("__")
        for t in self.targets.values():
            if t.key == key:
                return t
        return Target(f"{sc}_{h}_{d}", sc, int(h[1:]), d)

    # ------------------------------------------------------------------ stages
    def stage_search(self, only: list[str] | None = None, log=print):
        oc = self.pcfg["optuna"]
        optuna.logging.set_verbosity(optuna.logging.WARNING)
        for n_t, (tid, t) in enumerate(self.targets.items()):
            if only and tid not in only:
                continue
            out = self.dir / "search" / f"{tid}.json"
            if out.exists():
                continue
            rows, folds = self.rows(t)
            Xt = self.Xr(t)
            t0 = time.time()

            def choose(of, i, tid=tid, n_t=n_t, rows=rows, Xt=Xt):
                seed = oc["seed"] + 100 * n_t + i
                spec, ev, info = N.search(
                    Xt,
                    rows.y,
                    of,
                    self.ds.specs,
                    self.pcfg,
                    seed,
                    self.dir / "trials" / f"{tid}_{of.year}.csv",
                )
                info["seed"] = seed
                log(
                    f"  {tid} outer {of.year}: best {spec.describe()['family']} "
                    f"value {info['best_value']:.3f} states {info['states']}"
                )
                return spec, ev, info

            res = N.run_target(rows, Xt, folds, self.pcfg, choose, self.baselines(t.key))
            res["seconds"] = time.time() - t0
            res["fixed_best"] = self.fixed_best(t.key)
            _json(out, res)
            log(f"{tid} done in {res['seconds']:.0f}s")

    def candidates(self) -> list[dict]:
        debate = sorted((self.root / "experiments" / "agent_debate").glob("D4-*"))[-1]
        return _load(debate / "shortlist.json")["candidates"]

    def stage_agents(self, log=print):
        all_cols = tuple(self.X.columns)
        tp = self.bcfg.get("tree_params")
        for p in self.candidates():
            out = self.dir / "agents" / f"{p['id']}.json"
            if out.exists():
                continue
            t = p["target"]
            key = f"{t['scenario']}__h{t['horizon']}__{t['direction']}"
            target = self.target_for_key(key)
            rows, folds = self.rows(target)
            Xt = self.Xr(target)
            spec = N.ModelSpec("agent", p, all_cols)

            def choose(of, i, spec=spec, rows=rows, Xt=Xt):
                return spec, N.inner_eval(spec, Xt, rows.y, of, tp), {"fixed": True}

            t0 = time.time()
            res = N.run_target(rows, Xt, folds, self.pcfg, choose, self.baselines(key), tp)
            ac = p["acceptance_criterion"]
            res |= {
                "seconds": time.time() - t0,
                "candidate": p["id"],
                "fixed_best": self.fixed_best(key),
                "own_baseline": self.fixed_best(key)
                if ac["baseline"] == "best_phase3"
                else ac["baseline"],
                "acceptance_criterion": ac,
                "explicit_features": p["features"] != "all",
            }
            _json(out, res)
            log(f"{p['id']} done in {res['seconds']:.0f}s")

    def results(self) -> dict[str, tuple[Target, dict]]:
        key = tuple(
            sorted(
                str(p) for p in self.dir.glob("*/*.json") if p.parent.name in ("search", "agents")
            )
        )
        if getattr(self, "_results_key", None) == key:
            return self._results
        out = {}
        for tid, t in self.targets.items():
            f = self.dir / "search" / f"{tid}.json"
            if f.exists():
                out[f"proc_{tid}"] = (t, _load(f))
        for f in sorted((self.dir / "agents").glob("*.json")):
            r = _load(f)
            out[f"agent_{r['candidate']}"] = (self.target_for_key(r["key"]), r)
        self._results_key, self._results = key, out
        return out

    def stage_controls(self, log=print):
        tp = self.bcfg.get("tree_params")
        seed = self.pcfg["optuna"]["seed"]
        for name, (t, res) in self.results().items():
            rows, folds = self.rows(t)
            Xt = self.Xr(t)
            tasks = [("permutation", K.permutation)]
            if name.startswith("proc_") or res.get("explicit_features"):
                tasks.append(("random_subsets", K.random_subsets))
            tasks.append(("vix", K.vix))
            for cname, fn in tasks:
                out = self.dir / "controls" / f"{name}__{cname}.json"
                if out.exists():
                    continue
                t0 = time.time()
                if cname == "vix":
                    lagged = N.aligned(K.lagged_vix(self.X), rows)
                    r = fn(rows, Xt, folds, res, self.pcfg, seed, tp, X_lagged=lagged)
                else:
                    r = fn(rows, Xt, folds, res, self.pcfg, seed, tp)
                _json(out, {"applicable": r is not None, "seconds": time.time() - t0, **(r or {})})
                log(f"{name} {cname} {time.time() - t0:.0f}s")

    # ------------------------------------------------------------------ summary
    def score(self, t: Target, res: dict) -> dict:
        rows, folds = self.rows(t)
        test = np.concatenate([np.asarray(f["test"], int) for f in res["folds"]])
        y = rows.y[test]
        dates = rows.index[test]
        if dates.max() >= pd.Timestamp(self.ds.periods.final_oos_start):
            raise AssertionError("scoring touched the final OOS period")

        def cat(field, sub=None):
            parts = [
                np.asarray(f[field] if sub is None else f[field][sub], float) for f in res["folds"]
            ]
            return np.concatenate(parts)

        preds = {"model": cat("cal"), "model_raw": cat("raw")}
        for b in res["folds"][0]["baselines"]:
            preds[b] = cat("baselines", b)
        cal_all = {m: cat("cal_all", m) for m in res["folds"][0]["cal_all"]}
        naive = preds["naive"]
        metrics = {k: S.model_metrics(y, v, naive) for k, v in preds.items()}
        calib = {m: S.model_metrics(y, v, naive) for m, v in cal_all.items()}
        fixed = res["fixed_best"]
        refs = ["naive", "rule_vol", fixed] + (
            [res["own_baseline"]] if "own_baseline" in res else []
        )
        pairs = sorted({("model", r) for r in refs if r in preds and r != "model"})
        idx = S.block_indices(
            len(y),
            self.pcfg["bootstrap_reps"],
            self.pcfg["bootstrap_block"],
            self.pcfg["optuna"]["seed"],
        )
        boot = S.bootstrap(y, preds, pairs, idx, brier_for=("model",))
        alerts = np.concatenate([np.asarray(f["alerts"], bool) for f in res["folds"]])
        am = M.alert_metrics(y, alerts)
        exc = M.excursions(self.ds.prices, t.horizon).loc[dates]
        lead = rows.lead.loc[dates].to_numpy()
        tp_mask = alerts & (y == 1)
        am |= {
            "lead_time_mean": float(np.nanmean(lead[tp_mask])) if tp_mask.any() else None,
            "after_alert_max_up_median": float(exc["max_up"][alerts].median())
            if alerts.any()
            else None,
            "after_alert_max_down_median": float(exc["max_down"][alerts].median())
            if alerts.any()
            else None,
        }
        by_year = {}
        for f in res["folds"]:
            m = dates.year == f["year"]
            prev = float(y[m].mean())
            pr = M.pr_auc(y[m], preds["model"][m])
            by_year[str(f["year"])] = {
                "n": int(m.sum()),
                "events": int(y[m].sum()),
                "prevalence": prev,
                "pr_auc": pr,
                "lift": pr / prev if prev > 0 else float("nan"),
                **{f"pr_auc_{b}": M.pr_auc(y[m], preds[b][m]) for b in ("rule_vol", fixed)},
            }
        reg = regimes(self.ds.features).loc[dates]
        regime = {
            c: S.by_group(y, {"model": preds["model"]}, reg[c], "model") for c in ("vol", "trend")
        }
        chosen = [
            {
                "year": f["year"],
                **f["chosen"],
                "calibration": f["calibration"]["method"],
                "k": f["alert"]["k"],
                "search": f["search"],
            }
            for f in res["folds"]
        ]
        return {
            "target": t.tid,
            "key": t.key,
            "n_test": int(len(y)),
            "events": int(y.sum()),
            "prevalence": float(y.mean()),
            "test_period": [str(dates.min().date()), str(dates.max().date())],
            "metrics": metrics,
            "calibration_methods": calib,
            "bootstrap": boot,
            "alerts": am,
            "by_year": by_year,
            "regimes": regime,
            "chosen": chosen,
            "fixed_best": fixed,
            "_y": y,
            "_dates": dates,
            "_model": preds["model"],
        }

    def any_partner(self, t: Target) -> str | None:
        for tid, o in self.targets.items():
            if (o.scenario, o.horizon, o.direction) == (t.scenario, t.horizon, "any"):
                return tid
        return None

    def direction(self, scored: dict, dir_t: str, any_t: str, dir_name: str | None = None):
        """D1: directional score vs the non-directional (any) procedure's score on the
        directional label; D2: AUC of the directional score for "this side" among rows where
        exactly one side was touched. ``dir_name`` scores an agent candidate instead."""
        a, b = scored.get(dir_name or f"proc_{dir_t}"), scored.get(f"proc_{any_t}")
        if a is None or b is None:
            return None
        t = self.targets[dir_t]
        common = a["_dates"].intersection(b["_dates"])
        ia, ib = a["_dates"].get_indexer(common), b["_dates"].get_indexer(common)
        y = a["_y"][ia]
        pa, pb = a["_model"][ia], b["_model"][ib]
        idx = S.block_indices(
            len(y),
            self.pcfg["bootstrap_reps"],
            self.pcfg["bootstrap_block"],
            self.pcfg["optuna"]["seed"] + 1,
        )
        boot = S.bootstrap(y, {"directional": pa, "any": pb}, [("directional", "any")], idx)
        rows, _ = self.rows(t)
        cls = rows.cls.loc[common].to_numpy()
        one = np.isin(cls, ["up", "down"])
        is_dir = (cls[one] == t.direction).astype(int)
        auc = S.direction_auc(pa[one], is_dir)
        idx2 = S.block_indices(
            int(one.sum()),
            self.pcfg["bootstrap_reps"],
            self.pcfg["bootstrap_block"],
            self.pcfg["optuna"]["seed"] + 2,
        )
        draws = [S.direction_auc(pa[one][r], is_dir[r]) for r in idx2]
        d = boot["diff"]["directional-any"]
        return {
            "directional": dir_t,
            "any": any_t,
            "n": int(len(y)),
            "pr_auc_directional": S.fast_ap(y, pa),
            "pr_auc_any_score": S.fast_ap(y, pb),
            "diff_ci90": [d["lo"], d["hi"]],
            "p_le_0": d["p_le_0"],
            "n_one_sided_events": int(one.sum()),
            "share_directional": float(is_dir.mean()),
            "direction_auc": auc,
            "direction_auc_ci90": [
                float(np.nanquantile(draws, 0.05)),
                float(np.nanquantile(draws, 0.95)),
            ],
        }

    def stage_summary(self, log=print) -> dict:
        g = self.pcfg["gates"]
        scored = {name: self.score(t, res) for name, (t, res) in self.results().items()}
        ctrl = {}
        for f in sorted((self.dir / "controls").glob("*.json")):
            name, cname = f.stem.split("__")
            ctrl.setdefault(name, {})[cname] = _load(f)
        directions = {
            k: self.direction(scored, a, b) for k, (a, b, _) in self.pcfg["direction_tests"].items()
        }
        # Holm family (plan section 6): fixed before results.
        family = []
        for tid in self.targets:
            s = scored.get(f"proc_{tid}")
            if s is None:
                continue
            for ref in ("naive", s["fixed_best"]):
                family.append(
                    (f"proc_{tid} vs {ref}", s["bootstrap"]["diff"][f"model-{ref}"]["p_le_0"])
                )
        for name, s in scored.items():
            if name.startswith("agent_"):
                own = self.results()[name][1]["own_baseline"]
                family.append(
                    (f"{name} vs {own}", s["bootstrap"]["diff"][f"model-{own}"]["p_le_0"])
                )
        for k, (_, _, in_family) in self.pcfg["direction_tests"].items():
            if in_family and directions.get(k):
                family.append((f"{k} directional vs any", directions[k]["p_le_0"]))
        names, ps = [n for n, _ in family], [p for _, p in family]
        holm, bh = S.holm(ps), S.bh(ps)
        tests = [
            {"test": n, "p": p, "holm": h, "bh": b, "pass": h < self.pcfg["alpha"]}
            for n, p, h, b in zip(names, ps, holm, bh, strict=True)
        ]
        passed = {t["test"]: t["pass"] for t in tests}
        grades, agent_dirs = {}, {}
        for name, s in scored.items():
            c = ctrl.get(name, {})
            is_agent = name.startswith("agent_")
            res = self.results()[name][1]
            ref = res["own_baseline"] if is_agent else "naive"
            naive_ci_lo = s["bootstrap"]["diff"]["model-naive"]["lo"]
            bss_lo = s["bootstrap"]["brier_skill"]["model"]["lo"]
            years_better = sum(1 for v in s["by_year"].values() if v["lift"] > 1)
            checks = {
                "holm_vs_" + ref: passed.get(f"{name} vs {ref}", False),
                "beats_naive_ci": naive_ci_lo > 0,
                "ece": s["metrics"]["model"]["ece"] <= g["max_ece"],
                "brier_skill_ci": bss_lo > 0,
                "years_better": years_better >= g["min_years_better"],
                "permutation": c.get("permutation", {}).get("p", 1.0) <= g["permutation_p"],
            }
            regime_ok = all(
                v["lift"] >= g["min_regime_lift"]
                for grp in s["regimes"].values()
                for v in grp.values()
                if v["events"] >= g["min_regime_events"]
            )
            sample_ok = s["events"] >= g["min_events_total"] and all(
                v["events"] >= g["min_events_per_year"] for v in s["by_year"].values()
            )
            vx = c.get("vix", {})
            vix_dep = bool(vx.get("applicable")) and (
                vx.get("lift_loss_share_removed", 0) >= g["vix_lift_loss_share"]
            )
            vix_sync = bool(vx.get("applicable")) and vx["lagged_minus_asis_ci90"]["hi"] < 0
            rs = c.get("random_subsets", {})
            subset_claim = (
                rs.get("share_at_or_above", 1.0) <= g["random_subset_share"]
                if rs.get("applicable")
                else None
            )
            t = self.results()[name][0]
            directional = None
            if is_agent and t.direction in ("up", "down"):
                partner = self.any_partner(t)
                dd = self.direction(scored, t.tid, partner, name) if partner else None
                if dd is not None:
                    agent_dirs[name] = dd
                    directional = dd["p_le_0"] < 0.05 and (
                        dd["direction_auc_ci90"][0] > g["direction_auc_lo"]
                    )
            if not is_agent and t.direction in ("up", "down"):
                for k, (dt, _, in_fam) in self.pcfg["direction_tests"].items():
                    if dt == t.tid and directions.get(k):
                        dd = directions[k]
                        d1 = (
                            passed.get(f"{k} directional vs any") if in_fam else dd["p_le_0"] < 0.05
                        )
                        directional = (
                            bool(d1) and dd["direction_auc_ci90"][0] > g["direction_auc_lo"]
                        )
            core = all(
                checks[k]
                for k in (
                    "holm_vs_" + ref,
                    "beats_naive_ci",
                    "ece",
                    "brier_skill_ci",
                    "permutation",
                )
            )
            if not core or directional is False:
                grade = "기각"
            elif not (checks["years_better"] and regime_ok and sample_ok and not vix_dep):
                grade = "제한적"
            else:
                grade = "OOS 평가 후보"
            grades[name] = {
                "grade": grade,
                "checks": checks,
                "regime_ok": regime_ok,
                "sample_ok": sample_ok,
                "vix_dependent": vix_dep,
                "vix_sync_sensitive": vix_sync,
                "feature_selection_claim": subset_claim,
                "directional": directional,
                "years_better": years_better,
                "improves_on_phase3_best": s["bootstrap"]["diff"]
                .get(f"model-{s['fixed_best']}", {})
                .get("lo", -1)
                > 0,
            }
        out = {
            "run_id": self.run_id,
            "tests": tests,
            "grades": grades,
            "directions": directions,
            "agent_directions": agent_dirs,
            "scores": {
                k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")}
                for k, v in scored.items()
            },
            "controls": ctrl,
        }
        _json(self.dir / "summary.json", out)
        return out

    def run(self, stages=STAGES, only=None, log=print):
        for st in stages:
            log(f"== stage {st}")
            if st == "search":
                self.stage_search(only, log)
            elif st == "agents":
                self.stage_agents(log)
            elif st == "controls":
                self.stage_controls(log)
            elif st == "summary":
                self.stage_summary(log)
