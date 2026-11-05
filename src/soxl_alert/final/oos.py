"""The one-time final OOS evaluation (docs/oos_protocol.md). Written and registered BEFORE the
final OOS period is opened; it is run only after the user's separate approval.

Order inside ``evaluate`` (nothing from the sealed period is loaded before step 5):
1. preflight: configuration still ``oos_evaluated: false``; no lock or result now or ever in the
   git history; clean git tree;
2. every registered hash still matches (all package code, configs incl. label definitions, data
   manifests, dependency lock, pyproject, protocols, model card) and the installed packages are
   the registered versions;
3. the approval phrase equals the one derived from the active registration;
4. the lock is created exclusively and committed to git;
5. only now the full dataset (``oos_access`` token) is built and the frozen model scored.

A failure after step 4 leaves the committed lock, so the evaluation cannot be repeated. A
deliberate administrator bypass (rewriting remote history, editing this module) cannot be
prevented by code; the remote branch history is the audit record.
"""

from __future__ import annotations

import hashlib
import importlib.metadata as md
import json
import os
import platform
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting import episodes as E
from soxl_alert.alerting import tiers as TI
from soxl_alert.alerting.freeze import apply_calibration, rebuild
from soxl_alert.data import calendar as cal
from soxl_alert.features.dataset import Dataset
from soxl_alert.optimize import scoring as S
from soxl_alert.optimize.calibration import slope_intercept
from soxl_alert.optimize.targets import targets_from_config
from soxl_alert.research.periods import FINAL_EVALUATION_TOKEN, final_oos_rows
from soxl_alert.validation import metrics as M
from soxl_alert.validation.evaluate import regimes

PKG = Path(__file__).resolve().parents[1]
PACKAGES = (
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "lightgbm",
    "xgboost-cpu",
    "optuna",
    "pyyaml",
)
REGISTERED_FILES = (
    "data/manifest.yaml",
    "data/store_manifest.json",
    "data/store_manifest_oos.json",
    "requirements-lock.txt",
    "pyproject.toml",
    "docs/oos_protocol.md",
    "docs/prospective_protocol.md",
)
HISTORY_PATHS = ("experiments/oos/LOCK", "experiments/oos/result.json")
DISCLAIMER = (
    "Passing the final OOS evaluation is NOT approval for live operation. It is one "
    "historical market path; live use requires the pre-registered prospective "
    "validation (docs/prospective_protocol.md) and a separate approval. The model "
    "predicts a large move without direction."
)


class EvaluationRefused(PermissionError):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def oos_dir(root: Path) -> Path:
    return root / "experiments" / "oos"


# --------------------------------------------------------------------------- registered material
def environment() -> dict:
    out = {"python": platform.python_version(), "packages": {}}
    for p in PACKAGES:
        try:
            out["packages"][p] = md.version(p)
        except md.PackageNotFoundError:
            out["packages"][p] = None
    return out


def code_files(pkg: Path = PKG) -> dict[str, str]:
    return {str(p.relative_to(pkg.parent)): _sha(p) for p in sorted(pkg.rglob("*.py"))}


def hashes(root: Path, card_path: Path) -> dict:
    files = {str(p.relative_to(root)): _sha(p) for p in sorted((root / "config").glob("*.yaml"))}
    for rel in REGISTERED_FILES:
        p = root / rel
        files[rel] = _sha(p) if p.exists() else None
    files[str(card_path.relative_to(root))] = _sha(card_path)
    return {"code": code_files(), "files": files, "environment": environment()}


def oos_extent(root: Path, cfg: dict) -> dict:
    """Metadata only: which rows exist at the boundary and in the final-OOS store. Reads the date
    column and whether the close (value, for macro series) field is empty; no price is parsed,
    used or returned. Development rows come from the frozen development store, final-OOS rows
    from the separate OOS store."""
    from soxl_alert.data.loader import load_manifest
    from soxl_alert.data.store import _read_manifest

    start = pd.Timestamp(str(cfg["research"]["final_oos_start"]))
    stores = {role: _read_manifest(root, role) for role in ("dev", "oos")}
    sources = load_manifest(root / cfg["data"]["manifest"])
    t = targets_from_config(cfg)[cfg["phase6"]["evaluate"][0]]
    s0 = start.strftime("%Y-%m-%d")

    def complete_dates(entry, role) -> list[str]:
        store = stores[role]
        if "symbol" in entry:

            def keep_file(r):
                y = int(Path(r).stem)
                return y >= start.year if role == "oos" else y <= start.year

            rels = sorted(
                r
                for r in store["files"]
                if Path(r).parts[:2] == ("market", entry["symbol"])
                and Path(r).stem.isdigit()
                and keep_file(r)
            )
            col = "close"
        else:
            rels, col = [str(Path("macro") / f"{entry['macro']}.csv")], "value"
        out = []
        for r in rels:
            f = pd.read_csv(
                root / store["store_dir"] / r,
                usecols=["as_of_date", col],
                dtype=str,
                keep_default_na=False,
            )
            out += [
                d
                for d, v in zip(f["as_of_date"], f[col], strict=True)
                if (d >= s0 if role == "oos" else d < s0) and v.strip() != ""
            ]
        return sorted(set(out))

    fcfg = cfg["features"]
    primary = complete_dates(sources[fcfg["primary"]], "oos")
    if len(primary) <= t.horizon:
        raise EvaluationRefused("too few final-OOS sessions in the OOS store")
    dev_last = complete_dates(sources[fcfg["primary"]], "dev")[-1]
    gap = [
        str(d.date())
        for d in cal.sessions(
            (pd.Timestamp(dev_last) + pd.Timedelta(days=1)).date(),
            (pd.Timestamp(primary[0]) - pd.Timedelta(days=1)).date(),
        )
    ]
    last_label = primary[-1 - t.horizon]
    expected = [str(d.date()) for d in cal.sessions(start.date(), pd.Timestamp(primary[-1]).date())]
    aux_last = {
        k: (complete_dates(sources[sid], "oos") or [None])[-1]
        for k, sid in fcfg.get("auxiliary", {}).items()
    }
    return {
        "development_store": {
            "source_commit": stores["dev"].get("source_commit"),
            "synced_at": stores["dev"].get("synced_at"),
            "manifest_sha256": _sha(root / "data" / "store_manifest.json"),
            "last_row_before_oos": dev_last,
        },
        "oos_store": {
            "source_commit": stores["oos"].get("source_commit"),
            "synced_at": stores["oos"].get("synced_at"),
            "manifest_sha256": _sha(root / "data" / "store_manifest_oos.json"),
        },
        "boundary_missing_sessions": gap,
        "first_row": primary[0],
        "last_complete_bar": primary[-1],
        "last_label_row": last_label,
        "label_rule": f"a row t is evaluated when the {t.horizon} sessions after t are complete "
        "bars in the registered OOS store",
        "sessions_expected_to_last_bar": len(expected),
        "sessions_present": len(primary),
        "missing_sessions": sorted(set(expected) - set(primary)),
        "auxiliary_last_complete": aux_last,
        "auxiliary_cover_last_label_row": all(
            v is not None and v >= last_label for v in aux_last.values()
        ),
    }


# --------------------------------------------------------------------------- git and history
def _git(root: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def git_clean(root: Path) -> bool:
    r = _git(root, "status", "--porcelain")
    return r.returncode == 0 and r.stdout.strip() == ""


def evaluated_in_history(root: Path) -> bool:
    r = _git(root, "log", "--all", "--format=%H", "--", *HISTORY_PATHS)
    return r.returncode == 0 and r.stdout.strip() != ""


def _already_evaluated(root: Path, use_git: bool) -> str | None:
    d = oos_dir(root)
    if any((d / Path(p).name).exists() for p in HISTORY_PATHS):
        return "a lock or result file exists"
    if use_git and evaluated_in_history(root):
        return "the git history contains an OOS lock or result (evaluation already started)"
    return None


# --------------------------------------------------------------------------- registration
def register(root: Path, cfg: dict, card_path: Path, commit: str, use_git: bool = True) -> Path:
    """Create a new registration (new id and hashes, NO approval phrase; only date metadata of the
    final-OOS store is read). An earlier registration is kept
    as ``registration_superseded_<n>.json``. Refused once an evaluation has started."""
    if cfg["research"]["oos_evaluated"]:
        raise EvaluationRefused("the final OOS has already been evaluated")
    why = _already_evaluated(root, use_git)
    if why:
        raise EvaluationRefused(f"registration refused: {why}")
    d = oos_dir(root)
    d.mkdir(parents=True, exist_ok=True)
    active = d / "registration.json"
    supersede_active(root)
    body = {
        "registered_utc": _now(),
        "commit_before_registration": commit,
        "card_path": str(card_path.relative_to(root)),
        "hashes": hashes(root, card_path),
        "oos_period": oos_extent(root, cfg),
        "status": "active",
    }
    if body["oos_period"]["boundary_missing_sessions"]:
        raise EvaluationRefused("sessions missing between the development and OOS stores")
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    body["registration_id"] = f"REG-{digest[:16]}"
    body["approval"] = {"issued": False, "phrase_sha256": None, "issued_utc": None}
    active.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    return active


def issue_approval(root: Path, cfg: dict) -> str:
    """Issue the approval phrase for the active registration, ONCE, for the human approver. Only
    its SHA-256 is stored; the phrase is returned to be shown to the user. Called only by the
    explicit ``oos-issue-approval`` command, never by registration or evaluation."""
    import secrets

    if cfg["research"]["oos_evaluated"] or _already_evaluated(root, True):
        raise EvaluationRefused("the final OOS evaluation has already been run")
    path = oos_dir(root) / "registration.json"
    if not path.exists():
        raise EvaluationRefused("no active registration")
    reg = json.loads(path.read_text(encoding="utf-8"))
    if reg["approval"]["issued"]:
        raise EvaluationRefused("an approval phrase was already issued for this registration")
    phrase = f"APPROVED-OOS-{reg['registration_id'][4:12]}-{secrets.token_hex(6)}"
    reg["approval"] = {
        "issued": True,
        "issued_utc": _now(),
        "phrase_sha256": hashlib.sha256(phrase.encode()).hexdigest(),
    }
    path.write_text(json.dumps(reg, indent=1) + "\n", encoding="utf-8")
    return phrase


def supersede_active(root: Path) -> Path | None:
    """Keep the active registration as ``registration_superseded_<n>.json`` (status superseded).
    Issues no new registration and no approval phrase."""
    d = oos_dir(root)
    active = d / "registration.json"
    if not active.exists():
        return None
    old = json.loads(active.read_text(encoding="utf-8"))
    n = len(list(d.glob("registration_superseded_*.json"))) + 1
    old |= {"status": "superseded", "superseded_utc": _now()}
    out = d / f"registration_superseded_{n}.json"
    out.write_text(json.dumps(old, indent=1) + "\n", encoding="utf-8")
    active.unlink()
    return out


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def preflight(root: Path, cfg: dict, approval: str, use_git: bool = True) -> dict:
    if cfg["research"]["oos_evaluated"]:
        raise EvaluationRefused("config says the final OOS has already been evaluated")
    why = _already_evaluated(root, use_git)
    if why:
        raise EvaluationRefused(f"the final OOS evaluation has already been run: {why}")
    if use_git and not git_clean(root):
        raise EvaluationRefused("git tree is not clean")
    reg_path = oos_dir(root) / "registration.json"
    if not reg_path.exists():
        raise EvaluationRefused("no active registration")
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    now = hashes(root, root / reg["card_path"])
    changed = sorted(
        [
            f"code:{k}"
            for k in set(now["code"]) | set(reg["hashes"]["code"])
            if now["code"].get(k) != reg["hashes"]["code"].get(k)
        ]
        + [
            f"file:{k}"
            for k in set(now["files"]) | set(reg["hashes"]["files"])
            if now["files"].get(k) != reg["hashes"]["files"].get(k)
        ]
        + (["environment"] if now["environment"] != reg["hashes"]["environment"] else [])
    )
    if changed:
        raise EvaluationRefused(f"registered material changed: {changed[:10]}")
    if oos_extent(root, cfg) != reg["oos_period"]:
        raise EvaluationRefused("the final-OOS rows in the store differ from the registration")
    if not reg.get("approval", {}).get("issued"):
        raise EvaluationRefused("no approval phrase has been issued for the active registration")
    if hashlib.sha256(approval.encode()).hexdigest() != reg["approval"]["phrase_sha256"]:
        raise EvaluationRefused("approval phrase does not match the active registration")
    return reg


# --------------------------------------------------------------------------- evaluation
def evaluate(
    root: Path,
    cfg: dict,
    approval: str,
    dataset_factory: Callable[[], Dataset] | None = None,
    use_git: bool = True,
) -> Path:
    reg = preflight(root, cfg, approval, use_git)
    d = oos_dir(root)
    lock = d / "LOCK"
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, "w") as fh:
        fh.write(
            json.dumps({"started_utc": _now(), "registration_id": reg["registration_id"]}) + "\n"
        )
    if use_git:
        rel = str(lock.relative_to(root))
        ok = (
            _git(root, "add", rel).returncode == 0
            and _git(
                root, "commit", "-m", f"OOS evaluation lock {reg['registration_id']}", "--", rel
            ).returncode
            == 0
        )
        if not ok:
            raise EvaluationRefused("could not commit the lock; nothing was loaded (lock kept)")
    if dataset_factory is None:
        from soxl_alert.features.dataset import build_dataset

        def dataset_factory():
            return build_dataset(cfg, root, oos_access=FINAL_EVALUATION_TOKEN)

    ds = dataset_factory()
    card = json.loads((root / reg["card_path"]).read_text(encoding="utf-8"))
    result = score(cfg, ds, card, reg["oos_period"])
    result["registration_id"] = reg["registration_id"]
    result["finished_utc"] = _now()
    out = d / "result.json"
    out.write_text(
        json.dumps(result, indent=1, ensure_ascii=False, default=float) + "\n", encoding="utf-8"
    )
    return out


def sample_status(events: int, days: int, min_events: int, min_days: int) -> str:
    return "OK" if events >= min_events and days >= min_days else "INSUFFICIENT_SAMPLE"


def verdict(criteria: dict) -> str:
    """criteria: name -> "PASS" | "FAIL" | "INSUFFICIENT_SAMPLE" (fixed rule, config)."""
    v = set(criteria.values())
    if "FAIL" in v:
        return "FAIL"
    if "INSUFFICIENT_SAMPLE" in v:
        return "INCONCLUSIVE"
    return "PASS"


def score(cfg: dict, ds: Dataset, card: dict, period: dict | None = None) -> dict:
    p6 = cfg["phase6"]
    rules = p6["oos_sample_rules"]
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
    if period is not None and (
        str(idx.min().date()) != period["first_row"]
        or str(idx.max().date()) != period["last_label_row"]
    ):
        return {"status": "ABORTED", "reason": "evaluated rows differ from the registered period"}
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
    overall = sample_status(int(yy.sum()), int(valid.sum()), rules["overall_min_events"], 0)
    year_status = {}
    for yr in rules["full_years"]:
        v = by_year.get(str(yr), {"events": 0, "days": 0})
        year_status[str(yr)] = sample_status(
            v["events"], v["days"], rules["full_year_min_events"], rules["full_year_min_days"]
        )
    pv = by_year.get(str(rules["partial_year"]), {"events": 0, "days": 0})
    partial = sample_status(
        pv["events"], pv["days"], rules["partial_year_min_events"], rules["partial_year_min_days"]
    )

    def judged(passed: bool, status: str) -> str:
        return (
            "PASS"
            if status == "OK" and passed
            else ("INSUFFICIENT_SAMPLE" if status != "OK" else "FAIL")
        )

    precision = alert_metrics["model"]["precision"]
    crit = {
        "1_pr_auc_vs_naive": judged(dn["lo"] > 0 and holm < 0.05, overall),
        "2_brier_skill_and_ece": judged(
            pm["brier_skill_vs_naive"] > 0 and pm["ece"] <= p6["degraded_ece"], overall
        ),
        "3_precision_ge_1_5_base": judged(
            precision == precision and precision is not None and precision >= 1.5 * base_rate,
            overall,
        ),
    }
    for yr, status in year_status.items():
        lift = by_year.get(yr, {}).get("lift")
        crit[f"4_lift_gt_1_{yr}"] = judged(lift is not None and lift > 1, status)
    final = verdict(crit)
    vs = {
        "rule_vol_pr_auc_diff": boot["diff"]["model-rule_vol"],
        "volrank_high_precision_diff": pboot["diff"]["model-volrank_high"],
        "volrank_low_precision_diff_posthoc": pboot["diff"]["model-volrank_low"],
    }
    beats_registered = (
        vs["rule_vol_pr_auc_diff"]["lo"] > 0 and vs["volrank_high_precision_diff"]["lo"] > 0
    )
    recommendation = {
        "PASS": "T7 candidate for prospective validation"
        if beats_registered
        else "simple rule candidate for prospective validation (T7 not distinguishable from the "
        "registered baselines)",
        "FAIL": "withhold adoption",
        "INCONCLUSIVE": "HOLD (insufficient sample; not a finding of poor performance)",
    }[final]
    return {
        "status": "COMPLETE",
        "model_id": card["model_id"],
        "operational_approval": "NOT_GRANTED",
        "model_type": "DIRECTIONLESS_LARGE_MOVE_ALERT",
        "evidence_scope": "SINGLE_HISTORICAL_MARKET_PATH",
        "disclaimer": DISCLAIMER,
        "oos_start": str(idx.min().date()),
        "oos_end": str(idx.max().date()),
        "prospective_validation": "PRE-REGISTERED (docs/prospective_protocol.md), NOT STARTED",
        "final_verdict": final,
        "criteria": crit,
        "sample": {
            "overall": overall,
            "full_years": year_status,
            "partial_year": {
                str(rules["partial_year"]): partial,
                "role": "descriptive only, not in the criteria",
            },
            "insufficient": overall != "OK" or any(s != "OK" for s in year_status.values()),
        },
        "rows": {
            "days": int(valid.sum()),
            "abstain_days": int((~valid).sum()),
            "events": int(yy.sum()),
            "base_rate": base_rate,
        },
        "pr_auc_lift": pm["pr_auc"] / base_rate if base_rate > 0 else None,
        "probability": prob_metrics,
        "bootstrap": boot,
        "holm_p_vs_naive": holm,
        "calibration_slope_intercept": slope_intercept(yy, preds["model"]),
        "alerts": alert_metrics,
        "precision_bootstrap": pboot,
        "by_year": by_year,
        "by_vol": by_vol,
        "by_trend": by_trend,
        "versus_baselines": vs,
        "operational_recommendation": recommendation,
    }
