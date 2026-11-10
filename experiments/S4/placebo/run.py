"""Stage-0 placebo for study S4 (decision record 31 addendum): the S4 procedure on SYNTHETIC random
walks. No market data are read and the firewall is not used; ``s4.dataset`` is replaced by a
synthetic series. On a random walk returns have no memory, so a "pass" here is a false pass.

  python experiments/S4/placebo/run.py attempts SEED OUT_DIR   planned attempts 1-3 of both targets
  python experiments/S4/placebo/run.py comparators             comparator precision, five seeds
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from soxl_alert.config import PROJECT_ROOT, load_config
from soxl_alert.develop import s4
from soxl_alert.features.build import build_features
from soxl_alert.study.config import load_study

HERE = Path(__file__).resolve().parent
PLAN = load_study(PROJECT_ROOT, "S4").raw["development_plan"]
# no SOXX/QQQ/SPY/VIX in the synthetic set, so the market group is left out
STANDARD = ["bands", "price", "rsi", "stochastic", "volatility", "volume"]
EXTRA = ["trend_strength", "ma_slope"]
CONFIGS = [
    ("all groups", STANDARD, EXTRA),
    ("ma_slope + trend_strength", [], EXTRA),
    ("chart only", ["bands", "rsi", "stochastic"], EXTRA),
]


class Synthetic:
    def __init__(self, ohlcv):
        self.features, self.specs, _ = build_features(ohlcv)
        self.prices = ohlcv


def random_walk(seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-03-11", "2026-11-03", name="date")
    n = len(idx)
    close = 20 * np.exp(np.cumsum(rng.normal(0.0003, 0.04, n)))
    open_ = close * np.exp(rng.normal(0, 0.01, n))
    high = np.maximum(open_, close) * (1 + rng.uniform(0, 0.03, n))
    low = np.minimum(open_, close) * (1 - rng.uniform(0, 0.03, n))
    vol = rng.integers(1_000_000, 50_000_000, n).astype(float)
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol}, index=idx
    )


def attempts(seed: int, out: Path) -> None:
    out = out / f"seed{seed}"
    (out / "experiments/S4").mkdir(parents=True, exist_ok=True)
    (out / s4.REL).write_text("")
    d = random_walk(seed)
    s4.plan = lambda root=None: PLAN
    s4.dataset = lambda root, cap: Synthetic(d.loc[: pd.Timestamp(cap)])
    s4.gitutil.tree_clean = lambda root: True
    s4.gitutil.committed_and_clean = lambda root, rel: True
    s4.gitutil.history = lambda root, rel: []
    s4.code_tree = lambda root=None: "tree"
    s4.gitutil.git = lambda *a: type("R", (), {"stdout": "placebo\n"})()
    rows = []
    for target in s4.TARGETS:
        comp = json.loads(s4.cmd_comparators(target, out).read_text())
        for i, (name, groups, extra) in enumerate(CONFIGS, 1):
            cfg = {
                "label": target,
                "families": list(PLAN["attempt_space"]["families"]),
                "groups": groups,
                "extra_groups": extra,
                "objective": "p5_lift",
                "stability_penalty": 0.5,
                "trials": 40,
                "startup_trials": 10,
                "calibration_methods": ["none", "platt", "isotonic"],
                "r_star": 0.15,
                "seed": 20261110,
            }
            f = out / f"cfg_{target}_{i}.json"
            f.write_text(json.dumps(cfg))
            t0 = time.time()
            s4.cmd_declare(target, i, f, name, out)
            e = s4.cmd_attempt(target, i, out)
            row = {"seed": seed, "target": target, "attempt": name, "status": e["status"]}
            row |= {"error": e["error"], "base_rate": comp["base_rate"], **(e["summary"] or {})}
            row["seconds"] = round(time.time() - t0)
            rows.append(row)
            print(json.dumps(row), flush=True)
            if e["early_stop_after"]["stopped"]:
                break
    (out / "summary.json").write_text(json.dumps(rows, indent=1) + "\n")


def comparators(seeds=(404, 1, 2, 3, 4)) -> None:
    cfg = load_config()
    out = []
    for seed in seeds:
        d = random_walk(seed).loc[: PLAN["roles"]["selection"]["data_last_bar"]]
        row = {"seed": seed}
        for target in s4.TARGETS:
            loaded = s4.prepare(Synthetic(d), PLAN, target, "selection", cfg)
            cf = s4.comparator_folds(loaded, target, float(PLAN["r_star"]))
            m = {k: s4.wf.period_metrics(loaded.rows, v) for k, v in cf.items()}
            row[target] = {"base_rate": round(next(iter(m.values()))["base_rate"], 4)} | {
                k: {
                    "precision": round(v["precision"], 4) if v["alert_days"] else None,
                    "alert_days": v["alert_days"],
                }
                for k, v in m.items()
            }
        out.append(row)
        print(json.dumps(row), flush=True)
    (HERE / "comparators_random_walk.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "attempts":
        attempts(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        comparators()
