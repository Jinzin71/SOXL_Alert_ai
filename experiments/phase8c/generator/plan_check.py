"""plan_core hash (core_hash_rule) and the static freeze-1 checks C1-C5, C8."""

import copy
import hashlib
import json
from pathlib import Path

PLAN = Path(__file__).resolve().parents[1] / "sim_plan_v2_4.json"
DEFERRED_K = ("K11_compute_cap", "K12_cell_list_sha256", "K20_cost_safety")
NA = "NOT_APPLICABLE"


def load_plan(path=PLAN):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def plan_core(plan):
    core = copy.deepcopy(plan)
    core.pop("status", None)
    core.pop("freeze_record", None)
    for k in DEFERRED_K:
        core["confirmation_items"].pop(k, None)
    return core


def core_bytes(plan):
    return json.dumps(
        plan_core(plan), sort_keys=True, ensure_ascii=True, separators=(",", ":")
    ).encode("utf-8")


def core_sha256(plan):
    return hashlib.sha256(core_bytes(plan)).hexdigest()


def _res(ok, reason=""):
    return {"result": "PASS" if ok else "FAIL", "reason": reason}


def c1(plan):
    dec = plan["decisions"]
    allowed_na = {
        "U4b_inconclusive_substates": dec["U4_format"] == "a_binary" or dec["U3_m"] == 0,
        "U9_reference_cell_ids": dec["U9_aggregation"] != "reference_scenario",
        "U15b_joint_test": not str(dec["U15_low_bar"]).startswith("iii"),
    }
    bad = [k for k, v in dec.items() if v is None]
    bad += [k for k, v in dec.items() if v == NA and not allowed_na.get(k, False)]
    return _res(not bad, "unset or misapplied NOT_APPLICABLE: " + ", ".join(bad) if bad else "")


def c2(plan):
    ok = (
        plan["decisions"]["U13_t7_mimic"] is False
        and not plan["models"]["t7_mimic_variant"]["enabled"]
    )
    return _res(ok, "" if ok else "T7-mimic enabled without approval")


def c3(plan):
    ki = plan["confirmation_items"]
    bad, deferred = [], []
    for k, v in ki.items():
        if k in DEFERRED_K:
            deferred.append(k)
            continue
        if v.get("value") is None or v.get("confirmed") is not True:
            bad.append(k)
    out = _res(not bad, "unset or unconfirmed: " + ", ".join(bad) if bad else "")
    out["deferred_to_freeze_2"] = deferred
    return out


def c4(plan):
    dec, cells, ki = plan["decisions"], plan["cells"], plan["confirmation_items"]
    res = {}
    res["L1"] = dec["U5_e_star"] > dec["U3_m"] and dec["U5_e_star"] in cells["effect_grid"]
    u12 = dec["U12_naive"]
    res["L2"] = "no evaluation or gap label" in u12
    res["L3"] = dec["U8_final_equals_selection"] is True
    res["L4"] = dec["U9_aggregation"] != "reference_scenario" and dec["U9_reference_cell_ids"] == NA
    res["L5"] = (not str(dec["U15_low_bar"]).startswith("iii")) and dec["U15b_joint_test"] == NA
    res["L6"] = (
        dec["U10_stopping"] == "fixed_length"
        and dec["U19_event_gate"] == "not_applicable"
        and "RETIRED" in plan["stopping"]["event_gate"]
    )
    res["L7"] = dec["U16_length_selection"] == "A_plus_B" and None not in (
        dec["U16_B_bound_level"],
        dec["U16_V_margin"],
    )
    res["L8"] = dec["U4_format"] == "a_binary" and dec["U4b_inconclusive_substates"] == NA
    res["L9"] = None not in (
        dec["U17_gamma"],
        dec["U17_size_rule"],
        dec["U17_pooled_margin"],
        dec["U17_size_adjusted_ranking"],
    ) and not dec["U17_size_rule"].startswith("R3")
    res["L10"] = dec["U20_D1_D2_rule"] == "per_length_window_average"
    res["L11"] = (
        dec["U3_m"] == 0
        and cells["null_set_Z_L"]["H0_cross_D0"] > 0
        and (ki["K21_cross_new_loss"]["value"] is not None)
    )
    out = {k: ("PASS" if v else "FAIL") for k, v in res.items()}
    out["L12"] = "DEFERRED (freeze 2: K12 equals generator output)"
    return {"result": "PASS" if all(res.values()) else "FAIL", "constraints": out}


def c5(plan):
    k9 = plan["confirmation_items"]["K9_methods"]["value"]
    um = plan["uncertainty_methods"]
    order_ok = k9 == um["candidates_fixed_order"]
    fam = um["families"]["HAC"] + um["families"]["bootstrap"]
    fam_ok = sorted(fam) == sorted(k9)
    lags = um["definitions"]["HAC"]["lag"]
    hac_ok = all(m in lags for m in um["families"]["HAC"])
    boot_ok = all(
        m.startswith(("MBB_L", "SB_L")) and m.split("_L")[1].isdigit()
        for m in um["families"]["bootstrap"]
    )
    defs_ok = all(
        key in um["definitions"][f]
        for f, keys in (
            ("HAC", ("autocovariance", "long_run_variance", "hln_factor", "bounds", "failure")),
            ("MBB", ("resampling", "reps", "quantile", "bounds", "failure")),
            ("SB", ("resampling", "reps", "quantile", "bounds", "failure")),
        )
        for key in keys
    )
    ok = order_ok and fam_ok and hac_ok and boot_ok and defs_ok
    return _res(ok, "" if ok else "K9 and method definitions disagree")


def c8(plan):
    ok = plan["open_design_issues"] == []
    return _res(ok, "" if ok else "open_design_issues not empty")


def freeze1_checks(plan):
    return {
        "C1": c1(plan),
        "C2": c2(plan),
        "C3": c3(plan),
        "C4": c4(plan),
        "C5": c5(plan),
        "C8": c8(plan),
        "not_checkable_at_freeze_1": {
            "C6": "needs generator output",
            "C7": "needs the cell list (K12)",
            "C9": "needs the execution approval",
            "C10": "needs the main code tree",
            "C11": "needs K11, K20 and pilot costs",
            "C12-C18": "need generator, pilot, freeze 2 or stage records",
        },
    }


if __name__ == "__main__":
    p = load_plan()
    print("PLAN_CORE_SHA256", core_sha256(p))
    print(json.dumps(freeze1_checks(p), indent=1))
