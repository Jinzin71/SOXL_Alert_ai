"""SIM-DG-1 timing measurement in the separate seed namespace diag_timing.

Records wall-clock seconds only. No statistic of pi, p or g is computed or stored;
the batch/IACT routines are timed on a dummy standard-normal array unrelated to g.
"""

import json
import time
from pathlib import Path

from . import kernels as K
from . import seeds as SD
from . import stats as ST

OUT = Path(__file__).resolve().parent / "logs" / "timing.json"
N = 2**20
UNITS_TOTAL = 400  # 10 processes x 2 information x 20 units
POPS_PER_UNIT = 2
CAP_SESSIONS = 6.8e9


def tick(fn):
    t = time.perf_counter()
    fn()
    return time.perf_counter() - t


def main():
    procs = K.load_processes()
    proc = procs["P10_rs_very_persistent"]  # heaviest generation (regimes)
    a_fixed = 0.05  # timing only; not a calibrated value
    times = {}
    pred_box = {}
    times["predictor_build_s"] = tick(lambda: pred_box.setdefault("p", K.Predictor(proc, a_fixed)))
    pred = pred_box["p"]
    rng = SD.rng_for("unit", "P10", "different", "D0|F1|s3", namespace="diag_timing")

    def one_unit_pop():
        pi, pn, pc = K.build_base(rng, N, proc, a_fixed, pred, "different")
        K.truth_terms(K.distort(pc, "F1", 2.0, proc["rate"]), pn, pi)

    times["population_and_terms_2p20_s"] = tick(one_unit_pop)
    dummy = SD.rng_for("dummy", namespace="diag_timing").standard_normal(N)

    def stats_routine():
        ST.iact_geyer(dummy)
        ST.batch_se(dummy, 4096)
        ST.batch_se(dummy, 8192)

    times["stats_routine_2p20_s"] = tick(stats_routine)
    zbig, rbig = K.gen_latent(SD.rng_for("acal_like", namespace="diag_timing"), 2**22 + 3, proc)
    times["q_pi_eval_2p22_s"] = tick(lambda: K.event_prob(K.q_values(zbig, rbig, a_fixed, proc)))
    pn = pred(zbig[:N], rbig[:N])
    times["distort_2p20_s"] = tick(lambda: K.distort(pn, "F3", 1.5, proc["rate"]))
    times["latent_gen_2p22_s"] = tick(
        lambda: K.gen_latent(SD.rng_for("gen", namespace="diag_timing"), 2**22 + 3, proc)
    )

    per_pop = times["population_and_terms_2p20_s"] + times["stats_routine_2p20_s"]
    est_dg1 = UNITS_TOTAL * POPS_PER_UNIT * per_pop
    est_acal = 10 * (
        times["latent_gen_2p22_s"] + 61 * times["q_pi_eval_2p22_s"] + times["predictor_build_s"]
    )
    est_dg2 = 20 * (times["population_and_terms_2p20_s"] + 8 * 21 * times["distort_2p20_s"] * 1.5)
    est_all_2p20 = est_dg1 + est_acal + est_dg2
    per_session = per_pop / N
    est_cap = CAP_SESSIONS * per_session
    timing_sessions = (N + 3) + 2 * (2**22 + 3)
    out = {
        "namespace": "diag_timing",
        "note": "wall-clock seconds only; no statistic of pi, p or g computed or stored",
        "wall_seconds": {k: round(v, 3) for k, v in times.items()},
        "estimates_minutes": {
            "all_units_at_2p20": round(est_all_2p20 / 60, 1),
            "dg1_part": round(est_dg1 / 60, 1),
            "a_calibration_part": round(est_acal / 60, 1),
            "dg2_part": round(est_dg2 / 60, 1),
            "full_6p8e9_sessions": round(est_cap / 60, 1),
        },
        "timing_generated_sessions": timing_sessions,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print("TIMING", json.dumps(out["estimates_minutes"]), flush=True)
    print("THRESHOLD_2H_ALL_UNITS_2P20", "OK" if est_all_2p20 <= 7200 else "EXCEEDS", flush=True)


if __name__ == "__main__":
    main()
