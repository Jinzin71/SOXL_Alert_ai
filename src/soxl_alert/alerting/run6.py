"""Phase 6-2..6-4 run: the study, its OOS-perturbation invariance check, and a causality check of
the feature/label pipeline. Writes ``experiments/phase6/<run>/``. Never reads final-OOS rows."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.alerting.rates import Study, perturb_oos
from soxl_alert.features.build import build_features
from soxl_alert.features.dataset import Dataset, frame_sha256, load_scenarios
from soxl_alert.labels.events import all_labels


def _default(o):
    if isinstance(o, np.integer | np.bool_):
        return o.item()
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, default=_default, ensure_ascii=False)


def pipeline_invariance(cfg: dict, root: Path, ds: Dataset, seed: int = 1) -> dict:
    """Rebuild features and labels with random OHLCV in every source's final-OOS rows; the
    development rows must be identical (features look backwards, labels end before the OOS)."""
    from soxl_alert.data.loader import load_source

    rng = np.random.default_rng(seed)
    manifest = root / cfg["data"]["manifest"]
    fcfg = cfg["features"]
    start = pd.Timestamp(ds.periods.final_oos_start)

    def scramble(frame: pd.DataFrame) -> pd.DataFrame:
        f = frame.copy()
        m = f.index >= start
        for c in ("open", "high", "low", "close"):
            if c in f:
                f.loc[m, c] = rng.uniform(1, 100, int(m.sum()))
        if "volume" in f:
            f.loc[m, "volume"] = rng.uniform(1e6, 1e8, int(m.sum()))
        return f

    soxl = scramble(load_source(manifest, fcfg["primary"], root, cfg=cfg).frame)
    aux = {
        k: scramble(load_source(manifest, sid, root, cfg=cfg).frame)
        for k, sid in fcfg.get("auxiliary", {}).items()
    }
    feats, _, _ = build_features(soxl, aux, cfg["indicators"]["chart"])
    scenarios, horizons = load_scenarios(root / cfg["labels"]["scenarios_file"])
    labels = all_labels(soxl, scenarios, horizons)
    dev = ds.dev_mask.to_numpy()
    a, b = ds.features[dev], feats.loc[ds.features.index[dev]]
    la = ds.labels[dev].select_dtypes("number")
    lb = labels.loc[ds.labels.index[dev], la.columns]
    return {
        "dev_rows": int(dev.sum()),
        "features_equal": bool(a.equals(b)),
        "labels_equal": bool(la.equals(lb)),
        "features_sha256": [frame_sha256(a), frame_sha256(b)],
    }


def run(root: Path, cfg: dict, ds: Dataset, invariance: bool = True, log=print) -> Path:
    cfg_hash = hashlib.sha256(
        json.dumps(
            {k: cfg[k] for k in ("phase6", "phase5", "research", "labels")},
            sort_keys=True,
            default=str,
        ).encode()
    ).hexdigest()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"P6-{stamp}-{cfg_hash[:8]}"
    out = root / "experiments" / "phase6" / run_id
    out.mkdir(parents=True)
    from soxl_alert.optimize.run import git_state

    meta = {
        "run_id": run_id,
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": git_state(root),
        "config_sha256": cfg_hash,
        "phase6_config": cfg["phase6"],
        "final_oos_start": str(ds.periods.final_oos_start),
        "oos_evaluated": cfg["research"]["oos_evaluated"],
    }
    (out / "meta.json").write_text(
        json.dumps(meta, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log(f"run {run_id}")
    result = Study(root, cfg, ds).run()
    text = canonical(result)
    (out / "rate_study.json").write_text(
        json.dumps(json.loads(text), indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    log("study done")
    if invariance:
        again = canonical(Study(root, cfg, perturb_oos(ds)).run())
        inv = {
            "study_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "perturbed_study_sha256": hashlib.sha256(again.encode()).hexdigest(),
            "pipeline": pipeline_invariance(cfg, root, ds),
        }
        inv["study_identical"] = inv["study_sha256"] == inv["perturbed_study_sha256"]
        (out / "oos_invariance.json").write_text(json.dumps(inv, indent=1) + "\n", encoding="utf-8")
        log(
            f"invariance: study {inv['study_identical']}, features "
            f"{inv['pipeline']['features_equal']}, labels {inv['pipeline']['labels_equal']}"
        )
    return out
