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
    "os",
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


REQUIRED_ENTRY_FIELDS = (
    "approval_text_verbatim",
    "approved_at_utc_date",
    "authority",
    "cell_list_sha256",
    "code_tree",
    "lock_sha256",
    "freeze_2_record_sha256",
)


def c9(entry, cell_sha, freeze2_sha, approvals_committed):
    """Second audit m-1, m-6: the user's entry must carry the verbatim approval text, the
    date, authority 'user', the cell-list hash and the freeze-2 record hash, and
    sim_approvals.json must be committed."""
    if entry is None:
        return {"result": PENDING, "reason": "no SIM-v2.4-execution entry"}
    bad = [f for f in REQUIRED_ENTRY_FIELDS if not entry.get(f)]
    if entry.get("authority") != "user":
        bad.append("authority must be 'user'")
    if entry.get("cell_list_sha256") != cell_sha:
        bad.append("cell_list_sha256 differs")
    if entry.get("freeze_2_record_sha256") != freeze2_sha:
        bad.append("freeze_2_record_sha256 differs")
    if not approvals_committed:
        bad.append("sim_approvals.json is not committed")
    return _r(not bad, "; ".join(bad))


def c3_full(plan):
    bad = [
        k
        for k, v in plan["confirmation_items"].items()
        if v.get("value") is None or v.get("confirmed") is not True
    ]
    return _r(not bad, ", ".join(bad))


def freeze_hashes(plan):
    """Audit M3: the files frozen in plan_final.freeze_record must still have the recorded
    SHA-256 (truth/strength table, generator record, pilot record, freeze-1 record,
    cell list)."""
    fr = plan.get("freeze_record", {})
    files = {
        "truth_table": cm.TRUTH_TABLE,
        "generator_record": cm.GEN_RECORD,
        "pilot_record": cm.PILOT_RECORD,
        "freeze_1_record": cm.FREEZE1,
        "cell_list": cm.CELL_LIST,
    }
    out = {}
    for key, path in files.items():
        want = fr.get(key, {}).get("sha256")
        have = cm.sha256_file(path) if Path(path).exists() else None
        out[key] = {"recorded": want, "file": have, "match": want is not None and want == have}
    return out


def c6(plan, grec, cells, truth):
    fh = freeze_hashes(plan)
    if not (fh["truth_table"]["match"] and fh["generator_record"]["match"]):
        return _r(False, "truth table or generator record differs from plan_final.freeze_record")
    probs = truth["problems"].values()
    conv = all(p.get("abs_change", 0.0) <= 1e-7 for p in probs)
    bad_status = [p for p in probs if p["status"] in ("NON_MONOTONE", "CONVERGENCE_FAIL")]
    reasons = all(c["status_reason"] for c in cells if c["generator_status"] != "OK")
    halted, stops, _, _ = ggen.stop_conditions(cells)
    ok = conv and not bad_status and reasons and not halted and grec["status"] == "COMPLETE"
    return _r(ok, json.dumps(stops) if not ok else "")


def regenerate_cell_list(plan, truth):
    """Rebuild the cell list from plan_core and the frozen truth table exactly as
    generator G wrote it (cells.build + statuses of the problems each cell needs)."""
    cl = gcells.build(plan)
    probs = truth["problems"]
    for c in cl:
        bad = [probs[p]["status"] for p in c["problems"] if probs[p]["status"] != "OK"]
        c["generator_status"] = bad[0] if bad else "OK"
        if c["generator_status"] == "STRUCTURALLY_UNREACHABLE":
            c["status_reason"] = "target outside the family's attainable range on the core range"
        else:
            c["status_reason"] = "" if not bad else "generator stop: " + bad[0]
    return gcells.serialize([{k: v for k, v in c.items() if k != "problems"} for c in cl])


def c7(plan, cells_bytes, cells, grec, truth):
    """Audit m4: regenerate the cell list and compare bytes; hash = K12 = the generator's
    K12 candidate; every cell has a pre-assigned role."""
    k12 = plan["confirmation_items"]["K12_cell_list_sha256"]["value"]
    h = cm.sha256_bytes(cells_bytes)
    regen_ok = regenerate_cell_list(plan, truth) == cells_bytes
    k12_ok = h == k12 == grec.get("K12_candidate_sha256")
    roles_ok = all(c["role"] in ("SIZE_BOUNDARY", "POWER", "REPORT_ONLY") for c in cells)
    ok = regen_ok and k12_ok and roles_ok
    return {
        **_r(ok, "" if ok else f"regen={regen_ok} k12={k12_ok} roles={roles_ok}"),
        "regeneration_identical": regen_ok,
    }


def c4_full(f1_c4, plan, cells_bytes, grec):
    """L12 checked for real at freeze 2: K12 equals the generator output."""
    out = {"result": f1_c4["result"], "constraints": dict(f1_c4["constraints"])}
    k12 = plan["confirmation_items"]["K12_cell_list_sha256"]["value"]
    l12 = k12 == grec.get("K12_candidate_sha256") == cm.sha256_bytes(cells_bytes)
    out["constraints"]["L12"] = "PASS" if l12 else "FAIL"
    if not l12:
        out["result"] = "FAIL"
    return out


def all_seeds(plan, cells, plan_sha, core):
    """Every S, C and V replicate seed of the cell list (V at every length, since the
    length is chosen later) and every pilot seed (namespaces pilot and pilot_r2)."""
    out = []
    for c in cells:
        if c["generator_status"] != "OK":
            continue
        for st, reps in c["reps_per_stage"].items():
            for r in range(reps):
                out.append(cm.replicate_seed(plan_sha, st, c["cell_id"], r))
    units = ["MBB_L10", "MBB_L20", "MBB_L40", "MBB_L60", "SB_L20", "SB_L40"]
    for ns in ("pilot", "pilot_r2"):
        for n in plan["cells"]["lengths"]:
            out += [cm.seed_int("|".join([ns, core, "gen", str(n), str(i)])) for i in range(60)]
            out.append(cm.seed_int("|".join([ns, core, "series", str(n), "0"])))
            for u in units:
                out += [cm.seed_int("|".join([ns, core, u, str(n), str(i)])) for i in range(6)]
    return out


def seed_collisions(seeds):
    import numpy as np

    arr = np.asarray(seeds, dtype=np.uint64)
    uniq = np.unique(arr)
    return {
        "seeds": int(arr.size),
        "distinct": int(uniq.size),
        "collisions": int(arr.size - uniq.size),
    }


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


def import_violations(repo=cm.REPO):
    """Imports outside the approved tree and the standard/numeric libraries (C10)."""
    bad = []
    for f in code_files(repo):
        imps, _ = _imports(f)
        for i in imps:
            if i.startswith("."):
                continue
            root = i.split(".")[0]
            inside = i.startswith(
                (
                    "experiments.phase8c.sim_main",
                    "experiments.phase8c.exact_truth",
                    "experiments.phase8c.generator",
                )
            )
            if root not in ALLOWED_IMPORT_ROOTS or (root == "experiments" and not inside):
                bad.append(f"{f.name}:{i}")
    return bad


def c10(entry, repo=cm.REPO):
    clean = cm.git("status", "--porcelain", "--", *cm.CODE_DIRS, cwd=repo).stdout.strip() == ""
    bad_imports = import_violations(repo)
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


def c12(grec, prec, collisions=None):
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
    col_ok = collisions is None or collisions["collisions"] == 0
    ok = no_ocrc and ns and col_ok
    out = _r(ok, "" if ok else f"schema={no_ocrc} namespace={ns} seeds={collisions}")
    out["seed_collision_check"] = collisions
    return out


def record_names():
    from .stages import RECORD

    return [RECORD[st] for st in ("S", "C", "V")]


def c13(ctx, committed=cm.committed_check, shallow=None):
    """Records present in stage order; each committed exactly once and unchanged; each
    carrying the current hashes; and each record's decision fields equal a fresh
    computation from the shards (second audit M-1). Nothing is generated here."""
    from . import stages

    rdir = ctx.record_dir or ctx.outdir
    recs = [rdir / n for n in record_names()]
    present = [p.exists() for p in recs]
    order_ok = present == sorted(present, reverse=True)
    bad = []
    if cm.is_shallow() if shallow is None else shallow:
        bad.append("shallow clone: commit counts cannot be trusted (follow-up audit N-2)")
    for st, p in zip(("S", "C", "V"), recs, strict=True):
        if not p.exists():
            continue
        if not committed(p, once=True):
            bad.append(f"{p.name}: not committed exactly once")
            continue
        bad += stages.record_problems(ctx, st, cm.load_json(p), committed)
    ok = order_ok and not bad
    return _r(ok, "" if ok else f"order={order_ok} {bad}")


def c15(
    outdir,
    plan,
    plan_sha,
    cell_sha,
    code_tree,
    lock_sha,
    record_dir=None,
    committed=cm.committed_check,
):
    """No change after outputs: every shard and record carries the current plan, cell
    list, code tree and lock (the approved ones when an entry exists); shard method
    lists and B match the committed selection / length records (audit m6); every
    record's shard manifest matches the shard files."""
    bad = []
    if not outdir.exists():
        return _r(True)
    k6 = plan["confirmation_items"]["K6_bootstrap_reps"]["value"]
    k9 = plan["confirmation_items"]["K9_methods"]["value"]
    rdir = Path(record_dir) if record_dir else outdir
    names = record_names()
    sel_p, len_p = rdir / names[0], rdir / names[1]
    sel = cm.load_json(sel_p) if sel_p.exists() else None
    lrec = cm.load_json(len_p) if len_p.exists() else None

    def methods_for(stage, length):
        if stage == "S":
            return k9
        if stage == "C" and sel is not None:
            r = sel["per_length"].get(str(length), {})
            return [m for m in (r.get("primary"), r.get("sensitivity")) if m]
        if stage == "V" and lrec is not None:
            return lrec.get("methods_at_selected_length")
        return None

    want = {
        "plan_sha256": plan_sha,
        "cell_list_sha256": cell_sha,
        "code_tree": code_tree,
        "lock_sha256": lock_sha,
    }
    for p in sorted(outdir.glob("*/shard_*.json")):
        if p.name.endswith(".meta.json"):
            continue
        try:
            b = cm.load_json(p)
        except (OSError, ValueError):
            continue  # damaged shard: not an output, recomputed by the runner
        for k, v in want.items():
            if b.get(k) != v:
                bad.append(f"{p.parent.name}/{p.name}: {k}")
        for r in b.get("cells", []):
            length = int(r["cell_id"].rsplit("|", 1)[1])
            m = methods_for(b["stage"], length)
            if m is None or r["methods"] != m or r["B"] != k6[b["stage"]]:
                bad.append(f"{p.parent.name}/{p.name}: methods or B of {r['cell_id']}")
                break
    for name in names:
        p = rdir / name
        if not p.exists():
            continue
        r = cm.load_json(p)
        for k, v in want.items():
            if r.get(k) != v:
                bad.append(f"{name}: {k}")
        for item in r.get("shards", []):
            base = outdir / item["stage"] / f"shard_{item['shard']:05d}"
            sp = base.with_suffix(".json")
            if not sp.exists() or cm.sha256_file(sp) != item["result_sha256"]:
                bad.append(f"{name}: shard {item['stage']}/{item['shard']} changed")
                continue
            files = [sp, base.with_suffix(".meta.json")]
            if base.with_suffix(".lo05.npy.gz").exists():
                files.append(base.with_suffix(".lo05.npy.gz"))
            if not all(committed(f, once=True) for f in files):
                bad.append(
                    f"{name}: shard {item['stage']}/{item['shard']} not committed "
                    "exactly once (follow-up audit N-1)"
                )
    return _r(not bad, "; ".join(bad[:20]))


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


def c17(plan, frec1, plan_sha, frec2, shallow=None):
    if cm.is_shallow() if shallow is None else shallow:
        return _r(
            False,
            "shallow clone refused: the freeze-1 history and commit counts "
            "cannot be trusted (follow-up audit N-2)",
        )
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
    f2 = freeze2_problems(plan, frec2, plan_sha, core)
    ok = ok and not f2
    fh = freeze_hashes(plan)
    ok = ok and all(v["match"] for v in fh.values())
    return {
        **_r(ok, ""),
        "top_level_changed": top,
        "confirmation_items_changed": ci,
        "freeze_record_hashes": fh,
        "freeze_2_record_problems": f2,
    }


def freeze2_problems(plan, frec2, plan_sha, core):
    """Second audit m-6: every field of the freeze-2 record must agree with plan_final
    (K11, K12, K20, plan_core, the frozen file hashes); its own SHA-256 is bound by the
    execution entry (C9)."""
    ci = plan["confirmation_items"]
    want = {
        "plan_final_sha256": plan_sha,
        "plan_core_sha256": core,
        "values": {
            "K11_cpu_h": ci["K11_compute_cap"]["value"],
            "K12": ci["K12_cell_list_sha256"]["value"],
            "K20": ci["K20_cost_safety"]["value"],
        },
        "hashes": plan.get("freeze_record"),
    }
    return [k for k, v in want.items() if frec2.get(k) != v]


def light_context(plan, plan_sha, cells, truth, outdir, cell_sha, tree, lock, record_dir):
    """A context for recomputing records from shards (no tables: nothing is generated)."""
    from .shards import Context

    return Context(
        plan=plan,
        plan_sha=plan_sha,
        cells=cells,
        truth=truth,
        tables=None,
        outdir=outdir,
        cell_list_sha=cell_sha,
        code_tree=tree,
        lock_sha=lock,
        guard=lambda: None,
        record_dir=record_dir,
        generator_record_sha=cm.sha256_file(cm.GEN_RECORD),
    )


def validate(
    outdir=None, approvals=None, committed=cm.committed_check, seed_check=True, record_dir=None
):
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
    record_dir = Path(record_dir) if record_dir else cm.PHASE
    f1 = plan_check.freeze1_checks(plan)
    cell_sha = cm.sha256_bytes(cells_bytes)
    c10_res = c10(entry)
    tree = entry.get("code_tree") if entry else c10_res["code_tree"]
    lock = entry.get("lock_sha256") if entry else c10_res["lock_sha256"]
    core = plan_check.core_sha256(plan)
    collisions = seed_collisions(all_seeds(plan, cells, plan_sha, core)) if seed_check else None
    checks = {
        "C1": f1["C1"],
        "C2": f1["C2"],
        "C3": c3_full(plan),
        "C4": c4_full(f1["C4"], plan, cells_bytes, grec),
        "C5": f1["C5"],
        "C6": c6(plan, grec, cells, truth),
        "C7": c7(plan, cells_bytes, cells, grec, truth),
        "C8": f1["C8"],
        "C9": c9(entry, cell_sha, cm.sha256_file(cm.FREEZE2), committed(cm.APPROVALS)),
        "C10": c10_res,
        "C11": c11(plan, prec),
        "C12": c12(grec, prec, collisions),
        "C13": c13(
            light_context(plan, plan_sha, cells, truth, outdir, cell_sha, tree, lock, record_dir),
            committed,
        ),
        "C14": c14(),
        "C15": c15(outdir, plan, plan_sha, cell_sha, tree, lock, record_dir, committed),
        "C16": c16(),
        "C17": c17(plan, frec1, plan_sha, frec2),
        "C18": _r(isinstance(grec.get("mc_cross_check"), dict) and grec["mc_cross_check"]["pass"]),
    }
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
