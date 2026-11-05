"""Cell list of P8C-SIM-v2.4 built from the frozen plan (cell_list_spec). No y, d or methods."""

import json

FAMILIES = ("F1", "F2", "F3", "F4")
PAIRS = (("F1", "F2"), ("F3", "F4"), ("F1", "F4"), ("F2", "F3"))
INFOS = ("different", "shared")
X_TARGETED = ("X01", "X02", "X03", "X04", "X05", "X07", "X08")


def fmt(v):
    return "0" if v == 0 else repr(float(v))


def processes(plan):
    """Process parameter dicts for the exact-truth kernels (main and sensitivity)."""
    pr = plan["processes"]
    out = {}
    for pid, (rho, rate, sigma) in pr["ar1_conditions"].items():
        out[pid] = {"kind": "ar", "rho": rho, "rate": rate, "sigma": sigma}
    for pid, rc in pr["regime_conditions"].items():
        out[pid] = {
            "kind": "rs",
            "rho": 0.97,
            "sigma": 0.6,
            "rate": 0.13,
            "kappa": 3.0,
            "p_tc": rc["p_turb_to_calm"],
            "p_ct": rc["p_calm_to_turb"],
        }
    base = dict(out["P09"])
    out["X01"] = {**base, "kappa": 2.0}
    out["X02"] = {**base, "kappa": 5.0}
    out["X03"] = {**base, "p_ct": 0.01 * 0.10 / 0.90}
    out["X04"] = {**base, "p_ct": 0.01 * 0.40 / 0.60}
    out["X07"] = {**base, "rho": 0.90}
    out["X08"] = {**base, "rho": 0.99}
    return out


def dynamics_of(pid):
    """X05 and X06 use P09 dynamics."""
    return "P09" if pid in ("X05", "X06") else pid


def _groups(info, pid, d):
    fam = "AR_P01_P08" if pid <= "P08" else "RS_P09_P10"
    return {"information": info, "process_family": fam, "degradation": d}


def _stages(plan, block, scenario, null_sx):
    k5 = plan["confirmation_items"]["K5_replicates"]["value"]
    if block == "Z":
        return ["S", "C", "V"], {"S": k5["S_null"], "C": k5["C_null"], "V": k5["V_null"]}
    if block == "PW" and scenario:
        return ["S", "C", "V"], {
            "S": k5["S_scenario"],
            "C": k5["C_power"],
            "V": k5["V_power"],
        }
    if block == "PW":
        return ["C", "V"], {"C": k5["C_power"], "V": k5["V_power"]}
    if block == "D3":
        return ["C", "V"], {"C": k5["C_D3"], "V": k5["V_D3"]}
    return ["C"], {"C": k5["C_sens_H0"] if null_sx else k5["C_sens_H1"]}


def build(plan):
    """List of cell dicts (without generator status) and the problem id each needs."""
    lengths = plan["cells"]["lengths"]
    effects = plan["cells"]["effect_grid"]
    estar = plan["decisions"]["U5_e_star"]
    main = sorted(p for p in processes(plan) if p.startswith("P"))
    cells = []

    def add(block, pid, info, family, target, d, n, problems, scenario=False, null_sx=False):
        stages, reps = _stages(plan, block, scenario, null_sx)
        cid = "|".join([block, pid, info, family, target, d, str(n)])
        role = {"Z": "SIZE_BOUNDARY", "PW": "POWER"}.get(block, "REPORT_ONLY")
        grp = _groups(info, pid, d) if block in ("Z", "PW") else None
        cells.append(
            {
                "cell_id": cid,
                "block": block,
                "process": pid,
                "information": info,
                "family": family,
                "degradation": d,
                "length": n,
                "target": target,
                "role": role,
                "in_scenario_set": scenario,
                "groups": grp,
                "stages": stages,
                "reps_per_stage": reps,
                "problems": problems,
            }
        )

    for n in lengths:
        for pid in main:
            add("Z", pid, "different", "none", "0", "D0", n, [])
            add("Z", pid, "different", "none", "0", "D2", n, [f"H0EQ_D2|{pid}|{n}"])
            for info in INFOS:
                for a, b in PAIRS:
                    probs = [f"D0|{pid}|{a}|{fmt(0.001)}", f"D0|{pid}|{b}|{fmt(0.001)}"]
                    add("Z", pid, info, f"{a}-{b}", "0", "D0", n, probs)
            for info in INFOS:
                for f in FAMILIES:
                    for e in effects:
                        for d in ("D0", "D1", "D2"):
                            prob = (
                                f"D0|{pid}|{f}|{fmt(e)}"
                                if d == "D0"
                                else (f"{d}|{pid}|{f}|{fmt(e)}|{n}")
                            )
                            sc = info == "different" and e == estar
                            add("PW", pid, info, f, fmt(e), d, n, [prob], scenario=sc)
            add("D3", pid, "different", "F1x2", "computed", "D3", n, [f"D3|{pid}"])
        for x in X_TARGETED:
            for f in FAMILIES:
                for e in effects:
                    add("SX", x, "different", f, fmt(e), "D0", n, [f"SX|{x}|{f}|{fmt(e)}"])
            add("SX", x, "different", "none", "0", "D0", n, [], null_sx=True)
        add("SX", "X06", "different", "none", "computed", "D0", n, ["X06"])
    cells.sort(key=lambda c: c["cell_id"])
    return cells


def problem_specs(cells):
    """Unique problems: id -> spec dict."""
    specs = {}
    for c in cells:
        for pid in c["problems"]:
            if pid in specs:
                continue
            parts = pid.split("|")
            kind = parts[0]
            if kind in ("D0", "SX"):
                specs[pid] = {
                    "kind": "D0" if kind == "D0" else ("D0U" if parts[1] == "X05" else "D0"),
                    "process": parts[1],
                    "family": parts[2],
                    "target": float(parts[3]),
                }
            elif kind in ("D1", "D2"):
                specs[pid] = {
                    "kind": kind,
                    "process": parts[1],
                    "family": parts[2],
                    "target": float(parts[3]),
                    "length": int(parts[4]),
                }
            elif kind == "H0EQ_D2":
                specs[pid] = {"kind": kind, "process": parts[1], "length": int(parts[2])}
            elif kind == "D3":
                specs[pid] = {"kind": "D3", "process": parts[1]}
            elif kind == "X06":
                specs[pid] = {"kind": "X06", "process": "X06"}
            else:
                raise ValueError(pid)
    return specs


def serialize(obj):
    return (
        json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
