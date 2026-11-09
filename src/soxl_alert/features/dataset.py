"""Phase 2 dataset: features for every session, labels for the development period only.

Final-OOS labels are never written to disk here; they are produced by the final evaluation.
Features are written for all dates because live alerts need today's features (features contain no
outcomes). Outputs are deterministic and their sha256 is recorded in the Phase 2 report.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import yaml

from soxl_alert.config import PROJECT_ROOT
from soxl_alert.data.loader import load_source
from soxl_alert.features.build import (
    DisabledGroup,
    FeatureSpec,
    availability_violations,
    build_features,
)
from soxl_alert.labels.events import LabelScenario, all_labels
from soxl_alert.live.guard import refuse_training
from soxl_alert.research.periods import ResearchPeriods, development_mask

FLOAT_FORMAT = "%.10g"


@dataclass
class Dataset:
    features: pd.DataFrame
    specs: list[FeatureSpec]
    disabled: list[DisabledGroup]
    labels: pd.DataFrame  # all dates; callers must go through dev_mask
    dev_mask: pd.Series
    scenarios: list[LabelScenario]
    horizons: list[int]
    violations: pd.DataFrame
    periods: ResearchPeriods
    sources: dict[str, dict]
    prices: pd.DataFrame | None = None  # primary OHLCV (research basis), for MFE/MAE
    sealed_before: pd.Timestamp | None = None  # rows from this date were withheld at load time


def load_scenarios(path: Path) -> tuple[list[LabelScenario], list[int]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    scs = [LabelScenario.from_dict(n, d) for n, d in doc["scenarios"].items()]
    return scs, [int(h) for h in doc["horizons"]]


def build_dataset(
    cfg: dict,
    root: Path = PROJECT_ROOT,
    oos_access: str | None = None,
    last_bar: dt.date | None = None,
) -> Dataset:
    """Sealed by default: only rows before the final-OOS start are loaded (the sealed rows are not
    read into memory). ``oos_access`` is for the one-time final evaluation only. ``last_bar``
    withholds every row dated after it (follow-up studies, through ``StudyContext``)."""
    from soxl_alert.research.periods import seal_cutoff

    refuse_training("dataset build")
    manifest = root / cfg["data"]["manifest"]
    fcfg = cfg["features"]
    sealed_before = seal_cutoff(cfg, oos_access)
    kw = {"cfg": cfg, "oos_access": oos_access, "last_bar": last_bar}
    soxl = load_source(manifest, fcfg["primary"], root, **kw)
    aux = {
        k: load_source(manifest, sid, root, **kw) for k, sid in fcfg.get("auxiliary", {}).items()
    }
    features, specs, disabled = build_features(
        soxl.frame, {k: v.frame for k, v in aux.items()}, cfg["indicators"]["chart"]
    )
    avail = {"soxl": soxl.frame.get("available_at")}
    avail |= {k: v.frame.get("available_at") for k, v in aux.items()}
    violations = availability_violations(
        features.index, avail, specs, cfg["research"]["decision_time_et"]
    )
    scenarios, horizons = load_scenarios(root / cfg["labels"]["scenarios_file"])
    labels = all_labels(soxl.frame, scenarios, horizons)
    periods = ResearchPeriods.from_config(cfg)
    longest = labels[f"{scenarios[0].name}__h{max(horizons)}__t1"]
    dev = development_mask(features.index, longest, periods)
    sources = {"soxl": soxl.meta.to_dict()} | {k: v.meta.to_dict() for k, v in aux.items()}
    return Dataset(
        features,
        specs,
        disabled,
        labels,
        dev,
        scenarios,
        horizons,
        violations,
        periods,
        sources,
        soxl.frame[["open", "high", "low", "close", "volume"]],
        sealed_before,
    )


def _csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(float_format=FLOAT_FORMAT, date_format="%Y-%m-%d").encode("utf-8")


def frame_sha256(frame: pd.DataFrame) -> str:
    return hashlib.sha256(_csv_bytes(frame)).hexdigest()


def write_outputs(ds: Dataset, out_dir: Path) -> dict[str, str]:
    """Write features (all dates) and development labels; return {file: sha256}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "features.csv": ds.features,
        "labels_dev.csv": ds.labels.loc[ds.dev_mask],
    }
    hashes = {}
    for name, frame in files.items():
        data = _csv_bytes(frame)
        (out_dir / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    return hashes
