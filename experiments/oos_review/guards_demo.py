"""Synthetic-only demonstration of the one-time OOS guards (no real data, no real registration)."""
import copy, datetime as dt, json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/home/user/SOXL_Alert_ai/tests")
import pandas as pd
from test_features import series_frame
from soxl_alert.features.build import availability_violations, build_features
from soxl_alert.features.dataset import Dataset
from soxl_alert.labels.events import LabelScenario, all_labels
from soxl_alert.research.periods import ResearchPeriods, development_mask
from soxl_alert.config import load_config
from soxl_alert.alerting import freeze as F
from soxl_alert.final import oos as O

idx = pd.bdate_range("2011-01-03", "2016-12-30", name="date")
soxl = series_frame(idx, 11, vol=0.04)
feats, specs, disabled = build_features(soxl)
sc = [LabelScenario("bv", "barrier", "vol", vol_k=1.5, vol_window=20)]
labels = all_labels(soxl, sc, [1, 3])
periods = ResearchPeriods(dt.date(2016, 6, 1), embargo_sessions=3, warmup_sessions=130)
dev = development_mask(feats.index, labels["bv__h3__t1"], periods)
ds = Dataset(feats, specs, disabled, labels, dev, sc, [1, 3], availability_violations(feats.index, {}, specs), periods, {}, soxl)
cfg = copy.deepcopy(load_config())
cfg["phase5"]["targets"] = {"T7": ["bv", 3, "any"]}
cfg["phase5"]["optuna"].update(trials=3, startup_trials=2, families=["logreg"])
cfg["phase6"]["freeze"]["inner_years"] = [2013, 2014, 2015]
cfg["phase6"]["bootstrap_reps"] = 20

def setup(git=False):
    root = Path(tempfile.mkdtemp())
    out = root / "experiments/phase6/F6-x"; out.mkdir(parents=True)
    card = F.freeze(root, cfg, ds, out, log=lambda m: None)
    (root / "docs").mkdir(); (root / "docs/oos_protocol.md").write_text("p\n")
    if git:
        subprocess.run("git init -q && git add -A && git -c user.email=a@b -c user.name=t commit -qm init", shell=True, cwd=root, check=True)
    reg = json.loads(O.register(root, cfg, root / f"models/registry/{card['model_id']}/card.json", root / "docs/oos_protocol.md", "x").read_text())
    if git:
        subprocess.run("git add -A && git -c user.email=a@b -c user.name=t commit -qm reg", shell=True, cwd=root, check=True)
    return root, reg

calls = []
real_rows = O.final_oos_rows
def spy(*a, **k):
    calls.append(1); return real_rows(*a, **k)
O.final_oos_rows = spy
res = {}
root, reg = setup()
try: O.evaluate(root, cfg, ds, "APPROVED-OOS-wrong", require_clean_git=False)
except O.EvaluationRefused: pass
res["wrong_phrase_reads_sealed_rows"] = len(calls) > 0
# crash after lock
orig = O.score
O.score = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("crash"))
try: O.evaluate(root, cfg, ds, reg["approval_phrase"], require_clean_git=False)
except RuntimeError: pass
O.score = orig
res["lock_exists_after_crash"] = (root / "experiments/oos/LOCK").exists()
try:
    O.evaluate(root, cfg, ds, reg["approval_phrase"], require_clean_git=False); res["rerun_after_crash_blocked"] = False
except O.EvaluationRefused: res["rerun_after_crash_blocked"] = True
(root / "experiments/oos/LOCK").unlink()
calls.clear()
O.evaluate(root, cfg, ds, reg["approval_phrase"], require_clean_git=False)
res["rerun_after_manual_lock_delete_possible"] = len(calls) > 0
for f in ("LOCK", "result.json", "registration.json"): (root / "experiments/oos" / f).unlink()
reg2 = json.loads(O.register(root, cfg, root / "models/registry" / next(p.name for p in (root/"models/registry").iterdir()) / "card.json", root / "docs/oos_protocol.md", "x").read_text())
calls.clear()
O.evaluate(root, cfg, ds, reg2["approval_phrase"], require_clean_git=False)
res["reregister_after_evaluation_possible"] = len(calls) > 0
# git checks
groot, greg = setup(git=True)
(groot / "stray.txt").write_text("x")
try: O.evaluate(groot, cfg, ds, greg["approval_phrase"]); res["dirty_tree_refused"] = False
except O.EvaluationRefused as e: res["dirty_tree_refused"] = "git" in str(e)
(groot / "stray.txt").unlink()
O.evaluate(groot, cfg, ds, greg["approval_phrase"])
subprocess.run("git add -A && git -c user.email=a@b -c user.name=t commit -qm result", shell=True, cwd=groot, check=True)
subprocess.run("git rm -q experiments/oos/LOCK experiments/oos/result.json && git -c user.email=a@b -c user.name=t commit -qm undo", shell=True, cwd=groot, check=True)
calls.clear()
try: O.evaluate(groot, cfg, ds, greg["approval_phrase"]); res["rerun_after_committed_deletion_possible"] = len(calls) > 0
except O.EvaluationRefused: res["rerun_after_committed_deletion_possible"] = False
print(json.dumps(res, indent=1))
