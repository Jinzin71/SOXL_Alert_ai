"""pre_execution_validation C1-C18 for plan_final.

Status: NOT_READY if any check fails; READY_FOR_USER_APPROVAL if every check passes
except the parts that need the user's SIM-v2.4-execution entry (C9, and the hash
match of C10); READY only with that entry. Nothing here generates or computes a cell.
"""

import ast
import json
import sys
from pathlib import Path

from ..generator import cells as gcells
from ..generator import generate as ggen
from ..generator import plan_check
from . import common as cm

PENDING = "PENDING_USER_APPROVAL"
ALLOWED_IMPORT_ROOTS = {
    "numpy",
    "scipy",
    "math",
    "json",
    "time",
    "io",
    "gzip",
    "hashlib",
    "subprocess",
    "pathlib",
    "dataclasses",
    "statistics",
    "multiprocessing",
    "argparse",
    "sys",
    "ast",
    "copy",
    "experiments",
}
FORBIDDEN_STRINGS = (
    "data/raw",
    "sync-store",
    "experiments/S2",
    "soxl_alert_store",
    "access_log",
    "data/manifest",
)
FORBIDDEN_IMPORT_PREFIXES = ("soxl", "socket", "urllib", "http", "requests", "pandas")
OCRC_KEYS = ("pass_rate", "size_hat", "coverage", "SE_win", "power_rate", "PASS_rate")


def _r(ok, reason=""):
    return {"result": "PASS" if ok else "FAIL", "reason": reason}


def execution_entry(plan_sha, approvals=None):
    approvals = approvals if approvals is not None else cm.load_json(cm.APPROVALS)
    hits = [
        e
        for e in approvals["entries"]
        if e.get("item") == "SIM-v2.4-execution"
        and e.get("decision") == "approved"
        and e.get("plan_final_sha256") == plan_sha
    ]
    return hits[-1] if hits else None


def c3_full(plan):
    bad = [
        k
        for k, v in plan["confirmation_items"].items()
        if v.get("value") is None or v.get("confirmed") is not True
    ]
    return _r(not bad, ", ".join(bad))


def c6(plan, grec, cells, truth):
    probs = truth["problems"].values()
    conv = all(p.get("abs_change", 0.0) <= 1e-7 for p in probs)
    bad_status = [p for p in probs if p["status"] in ("NON_MONOTONE", "CONVERGENCE_FAIL")]
    reasons = all(c["status_reason"] for c in cells if c["generator_status"] != "OK")
    halted, stops, _, _ = ggen.stop_conditions(cells)
    ok = conv and not bad_status and reasons and not halted and grec["status"] == "COMPLETE"
    return _r(ok, json.dumps(stops) if not ok else "")


def c7(plan, cells_bytes, cells, grec):
    k12 = plan["confirmation_items"]["K12_cell_list_sha256"]["value"]
    h_ok = cm.sha256_bytes(cells_bytes) == k12
    roles_ok = all(c["role"] in ("SIZE_BOUNDARY", "POWER", "REPORT_ONLY") for c in cells)
    rebuilt = [(c["cell_id"], c["role"]) for c in gcells.build(plan)]
    same = rebuilt == [(c["cell_id"], c["role"]) for c in cells]
    regen = grec["outputs"]["v2_4_cell_list.json"]["regeneration_identical"]
    return _r(
        h_ok and roles_ok and same and regen,
        "" if h_ok and roles_ok and same and regen else "cell list hash/roles/regeneration",
    )


def _imports(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    out, strings = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            out.append("." * node.level + (node.module or ""))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            strings.append(node.value)
    return out, strings


def code_files(repo=cm.REPO):
    files = []
    for d in cm.CODE_DIRS:
        files += [p for p in sorted((repo / d).rglob("*.py")) if "tests" not in p.parts]
    return files


def c10(entry, repo=cm.REPO):
    clean = cm.git("status", "--porcelain", "--", *cm.CODE_DIRS, cwd=repo).stdout.strip() == ""
    bad_imports = []
    for f in code_files(repo):
        imps, _ = _imports(f)
        for i in imps:
            root = i.lstrip(".").split(".")[0]
            if i.startswith("."):
                continue
            if root not in ALLOWED_IMPORT_ROOTS or (
                root == "experiments"
                and not i.startswith(
                    (
                        "experiments.phase8c.sim_main",
                        "experiments.phase8c.exact_truth",
                        "experiments.phase8c.generator",
                    )
                )
            ):
                bad_imports.append(f"{f.name}:{i}")
    lock_ok = lock_matches()
    out = {
        "clean_tree": clean,
        "imports_inside_tree": not bad_imports,
        "lock_matches": lock_ok,
        "code_tree": cm.code_tree(repo),
        "lock_sha256": cm.sha256_file(cm.LOCK),
    }
    if not (clean and not bad_imports and lock_ok):
        out.update(_r(False, f"clean={clean} bad_imports={bad_imports} lock={lock_ok}"))
        return out
    if entry is None:
        out.update({"result": PENDING, "reason": "hash match needs the execution entry"})
        return out
    ok = (
        entry.get("code_tree") == out["code_tree"]
        and entry.get("lock_sha256") == out["lock_sha256"]
    )
    out.update(_r(ok, "" if ok else "code tree or lock hash differs from the execution entry"))
    return out


def lock_matches():
    import numpy
    import scipy

    want = dict(line.split("==") for line in cm.LOCK.read_text().split() if "==" in line)
    have = {
        "python": ".".join(map(str, sys.version_info[:3])),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
    }
    return all(have.get(k) == v for k, v in want.items())


def c11(plan, prec):
    k11 = plan["confirmation_items"]["K11_compute_cap"]["value"]
    f = plan["confirmation_items"]["K20_cost_safety"]["value"]["safety_factor"]
    pred = prec["cost_model"]["main_plus_repro_cpu_h"]["two_most_expensive_upper"]
    return _r(f * pred <= k11, f"{f} x {pred:.2f} vs {k11}")


def c12(grec, prec):
    keys = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                keys.add(str(k))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(prec)
    walk(grec)
    no_ocrc = not any(o.lower() in k.lower() for k in keys for o in OCRC_KEYS)
    ns = prec.get("seed_namespace") == "pilot_r2" and grec.get("approval") == "SIM-v2.4-G"
    return _r(no_ocrc and ns, "" if no_ocrc and ns else "schema or namespace")


def c13_c15(outdir, plan_sha, cell_sha):
    """Stage records (if any) in order and carrying current hashes; shard results (if
    any) carry the current plan and cell-list hashes (no change after outputs)."""
    recs = [
        outdir / n
        for n in ("selection_record.json", "length_record.json", "verification_record.json")
    ]
    present = [p.exists() for p in recs]
    order_ok = present == sorted(present, reverse=True)
    hashes_ok = all(cm.load_json(p).get("plan_sha256") == plan_sha for p in recs if p.exists())
    shard_ok = True
    for p in sorted(outdir.glob("*/shard_*.json")) if outdir.exists() else []:
        b = cm.load_json(p)
        shard_ok &= b.get("plan_sha256") == plan_sha and b.get("cell_list_sha256") == cell_sha
    return _r(order_ok and hashes_ok, "record order or hashes"), _r(shard_ok, "shard hashes")


def c14():
    """V's methods and length come only from the committed length record (stages.methods_for)."""
    from . import stages

    src = Path(stages.__file__).read_text()
    ok = 'lrec["selected_length"]' in src and 'lrec["methods_at_selected_length"]' in src
    return _r(ok, "" if ok else "V inputs not bound to the length record")


def c16(repo=cm.REPO):
    bad = []
    for f in code_files(repo):
        imps, strings = _imports(f)
        if any(i.split(".")[0].lower().startswith(FORBIDDEN_IMPORT_PREFIXES) for i in imps):
            bad.append(f.name)
        if f.name not in ("validate.py", "forbidden_check.py") and any(
            s in st for st in strings for s in FORBIDDEN_STRINGS
        ):
            bad.append(f.name)
    return _r(not bad, ", ".join(bad))


def c17(plan, frec1, plan_sha, frec2):
    core = plan_check.core_sha256(plan)
    r = cm.git("show", "53810bb:experiments/phase8c/sim_plan_v2_4.json")
    f1 = json.loads(r.stdout) if r.returncode == 0 else None
    if f1 is None:
        return _r(False, "freeze-1 plan not readable from git")
    top = sorted(k for k in set(f1) | set(plan) if f1.get(k) != plan.get(k))
    ci = sorted(
        k
        for k in set(f1["confirmation_items"]) | set(plan["confirmation_items"])
        if f1["confirmation_items"].get(k) != plan["confirmation_items"].get(k)
    )
    ok = (
        core == frec1["plan_core_sha256"]
        and set(top) <= {"status", "freeze_record", "confirmation_items"}
        and set(ci) <= {"K11_compute_cap", "K12_cell_list_sha256", "K20_cost_safety"}
    )
    ok = ok and plan_sha == frec2["plan_final_sha256"]
    return {**_r(ok, ""), "top_level_changed": top, "confirmation_items_changed": ci}


def validate(outdir=None, approvals=None):
    plan_bytes = cm.PLAN.read_bytes()
    plan = json.loads(plan_bytes)
    plan_sha = cm.sha256_bytes(plan_bytes)
    cells_bytes = cm.CELL_LIST.read_bytes()
    cells = json.loads(cells_bytes)
    truth = cm.load_json(cm.TRUTH_TABLE)
    grec, prec = cm.load_json(cm.GEN_RECORD), cm.load_json(cm.PILOT_RECORD)
    frec1, frec2 = cm.load_json(cm.FREEZE1), cm.load_json(cm.FREEZE2)
    entry = execution_entry(plan_sha, approvals)
    outdir = Path(outdir) if outdir else cm.RESULTS
    f1 = plan_check.freeze1_checks(plan)
    c13, c15 = c13_c15(outdir, plan_sha, cm.sha256_bytes(cells_bytes))
    checks = {
        "C1": f1["C1"],
        "C2": f1["C2"],
        "C3": c3_full(plan),
        "C4": f1["C4"],
        "C5": f1["C5"],
        "C6": c6(plan, grec, cells, truth),
        "C7": c7(plan, cells_bytes, cells, grec),
        "C8": f1["C8"],
        "C9": _r(True) if entry else {"result": PENDING, "reason": "no SIM-v2.4-execution entry"},
        "C10": c10(entry),
        "C11": c11(plan, prec),
        "C12": c12(grec, prec),
        "C13": c13,
        "C14": c14(),
        "C15": c15,
        "C16": c16(),
        "C17": c17(plan, frec1, plan_sha, frec2),
        "C18": _r(isinstance(grec.get("mc_cross_check"), dict) and grec["mc_cross_check"]["pass"]),
    }
    if entry is not None:
        ok_e = entry.get("cell_list_sha256") == cm.sha256_bytes(cells_bytes)
        checks["C9"] = _r(ok_e, "" if ok_e else "execution entry cell-list hash differs")
    results = [v["result"] for v in checks.values()]
    if "FAIL" in results:
        status = "NOT_READY"
    elif PENDING in results:
        status = "READY_FOR_USER_APPROVAL"
    else:
        status = "READY"
    return {
        "status": status,
        "plan_final_sha256": plan_sha,
        "freeze_2_record_plan_final": frec2["plan_final_sha256"],
        "cell_list_sha256": cm.sha256_bytes(cells_bytes),
        "checks": checks,
    }
