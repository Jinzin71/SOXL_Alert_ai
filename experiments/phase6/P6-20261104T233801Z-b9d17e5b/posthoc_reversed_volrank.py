"""POST-HOC, EXPLORATORY (not pre-registered): the pre-registered vol-rank alert baseline alerts on
HIGH volatility, which runs against the T7 label (its barrier scales with sigma20). This script
scores the reversed direction (alert on LOW rv_20_rank_252) with the same thresholds rule, rows and
bootstrap replicates, to inform the user's decision. It changes nothing in rate_study.json."""
import json
import sys

import numpy as np

from soxl_alert.alerting import tiers as TI
from soxl_alert.alerting.rates import Study
from soxl_alert.config import PROJECT_ROOT, load_config
from soxl_alert.features.dataset import build_dataset
from soxl_alert.optimize.scoring import block_indices

cfg = load_config()
st = Study(PROJECT_ROOT, cfg, build_dataset(cfg))
p6 = cfg["phase6"]
out = {}
for tid in ("T7", "T8"):
    d = st.target(tid)
    for p in d["per"]:
        p["ref_vr"] = -p["ref_vr"]
    d["vr"] = -d["vr"]
    idx = block_indices(len(d["y"]), p6["bootstrap_reps"], p6["bootstrap_block"], p6["bootstrap_seed"])
    res = {}
    for r in p6["alert_rates"]:
        tm, _ = st.tiers_for(d, "model", r)
        tv, _ = st.tiers_for(d, "volrank", r)
        mask = np.ones(len(d["y"]), bool)
        b = st.boot(d["y"], {"model": TI.is_alert(tm), "low_vol": TI.is_alert(tv)},
                    [("model", "low_vol")], idx)
        res[str(r)] = {"low_vol_day": st.day_metrics(d, tv, mask),
                       "low_vol_precision_ci": b["precision"]["low_vol"],
                       "model_minus_low_vol_ci": b["diff"]["model-low_vol"]}
    out[tid] = res
json.dump(out, sys.stdout, indent=1, default=float)
