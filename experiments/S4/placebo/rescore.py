"""Re-score the stage-0 placebo attempts under the rules of decision record 31 addendum 3 (R2 pass
comparator best_of_rules_and_null, interval lower end > 0, block R1 20 / R2 40). The attempts are
NOT re-run: their committed fold alerts are paired again against the comparators rebuilt with the
current code. Synthetic random walks only; no market data.

  python experiments/S4/placebo/rescore.py SEED RUN_DIR
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from soxl_alert.config import load_config
from soxl_alert.develop import s4
from soxl_alert.develop.s3 import folds_from_json

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import PLAN, Synthetic, random_walk  # noqa: E402

HERE = Path(__file__).resolve().parent


def rescore(seed: int, run_dir: Path) -> list[dict]:
    d = random_walk(seed).loc[: PLAN["roles"]["selection"]["data_last_bar"]]
    cfg = load_config()
    rows = []
    for target in s4.TARGETS:
        L = s4.prepare(Synthetic(d), PLAN, target, "selection", cfg)
        cf = s4.comparator_folds(L, target, float(PLAN["r_star"]))
        m = {k: s4.wf.period_metrics(L.rows, v) for k, v in cf.items()}
        name = s4.pick_comparator(
            target,
            m,
            int(PLAN["comparators"]["simple_rules"]["best_rule_min_alert_days"]),
            str(PLAN["targets"][target]["comparator"]),
        )
        c = s4.pooled(cf[name])
        rule = s4.pass_rule_for(PLAN, target)
        base = run_dir / f"seed{seed}" / "experiments/S4/attempts"
        for res_file in sorted(base.glob(f"{target}*/result.json")):
            res = json.loads(res_file.read_text())
            a = s4.pooled(folds_from_json(res["folds"]))
            if not np.array_equal(a["test"], c["test"]):
                raise AssertionError("rows differ")
            y = L.rows.y[a["test"]]
            pr = s4.paired(y, a["years"], c["alerts"], a["alerts"], rule)
            row = {
                "seed": seed,
                "target": target,
                "attempt": res["attempt"],
                "precision": pr["attempt"]["precision"],
                "alert_days": pr["attempt"]["alert_days"],
                "comparator": name,
                "comparator_precision": pr["comparator"]["precision"],
                "delta": pr["delta"],
                "ci90": [pr["ci90"]["lo90"], pr["ci90"]["hi90"]] if pr["ci90"] else None,
                "positive_years": pr["positive_years"],
                "passed": pr["passed"],
                "old_rule_passed": res["paired"]["passed"],
                "block": rule["bootstrap"]["block"],
            }
            rows.append(row)
            print(json.dumps(row), flush=True)
    return rows


if __name__ == "__main__":
    seed = int(sys.argv[1])
    out = rescore(seed, Path(sys.argv[2]))
    (HERE / f"rescore_seed{seed}.json").write_text(json.dumps(out, indent=1) + "\n")
