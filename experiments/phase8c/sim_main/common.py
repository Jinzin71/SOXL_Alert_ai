"""Paths, hashes and seeds of the P8C-SIM-v2.4 main code (plan_final e2d8f314...)."""

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

PHASE = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[3]
PLAN = PHASE / "sim_plan_v2_4.json"
CELL_LIST = PHASE / "v2_4_cell_list.json"
TRUTH_TABLE = PHASE / "v2_4_truth_table.json"
APPROVALS = PHASE / "sim_approvals.json"
FREEZE1 = PHASE / "v2_4_freeze1_record.json"
FREEZE2 = PHASE / "v2_4_freeze2_record.json"
GEN_RECORD = PHASE / "generator" / "logs" / "generator_record.json"
PILOT_RECORD = PHASE / "pilot" / "logs" / "pilot_record_r2.json"
RESULTS = PHASE / "sim_results_v2_4"
LOCK = Path(__file__).resolve().parent / "env_lock.txt"
CODE_DIRS = (
    "experiments/phase8c/sim_main",
    "experiments/phase8c/exact_truth",
    "experiments/phase8c/generator",
)
STAGES = ("S", "C", "V")
ALPHAS = (0.025, 0.05, 0.10)
M_GRID = (0.0, 0.0005, 0.001, 0.002)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dumps(obj):
    return (
        json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")


def seed_int(text):
    return int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)


def replicate_seed(plan_sha, stage, cell_id, rep):
    return seed_int(f"{plan_sha}|{stage}|{cell_id}|{rep}")


def bootstrap_seed(rep_seed, method_id):
    return seed_int(f"{rep_seed}|{method_id}")


def rng(seed):
    return np.random.Generator(np.random.PCG64(seed))


def git(*args, cwd=REPO):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def is_committed(path, cwd=REPO):
    """True iff the file is tracked and identical to HEAD (no staged or unstaged change)."""
    rel = str(Path(path).resolve().relative_to(Path(cwd).resolve()))
    if git("ls-files", "--error-unmatch", rel, cwd=cwd).returncode != 0:
        return False
    return git("diff", "--quiet", "HEAD", "--", rel, cwd=cwd).returncode == 0


def commit_count(path, cwd=REPO):
    rel = str(Path(path).resolve().relative_to(Path(cwd).resolve()))
    r = git("log", "--format=%H", "--", rel, cwd=cwd)
    return len([h for h in r.stdout.split() if h]) if r.returncode == 0 else 0


def is_shallow(cwd=REPO):
    """Follow-up audit N-2: a shallow clone hides earlier commits, so commit counts and
    the freeze-1 history cannot be trusted there."""
    r = git("rev-parse", "--is-shallow-repository", cwd=cwd)
    return r.returncode != 0 or r.stdout.strip() != "false"


def committed_check(path, once=False, cwd=REPO):
    """Committed and unchanged; with once=True also committed exactly once (records and
    the shard files they use are written once and never rewritten: second audit M-1,
    follow-up audit N-1). Always False with once=True in a shallow clone (N-2). A rewrite
    by `git commit --amend` or a forced push keeps the count at one and is left to the
    external anchors (reported hashes, execution package)."""
    if not is_committed(path, cwd):
        return False
    if not once:
        return True
    return not is_shallow(cwd) and commit_count(path, cwd) == 1


def code_tree(cwd=REPO):
    out = {}
    for d in CODE_DIRS:
        r = git("rev-parse", f"HEAD:{d}", cwd=cwd)
        out[d] = r.stdout.strip() if r.returncode == 0 else None
    return out


def head_commit(cwd=REPO):
    return git("rev-parse", "--short", "HEAD", cwd=cwd).stdout.strip()
