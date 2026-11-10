"""Restore-only recovery of the two committed data stores (decision record 31 addendum 3).

For each store the committed manifest names a SOXL_Alert commit and the SHA-256 of every file. The
files are read byte for byte from that commit (``git show <commit>:data/store/<file>``) into a
temporary directory, every SHA-256 is compared with the manifest, and only when all of them match
is the directory moved into place. Nothing new is fetched as data, no manifest is written, and an
existing store directory is never overwritten. ``sync-store`` is not used (it rewrites manifests).

  python experiments/S4/restore_store.py SOXL_ALERT_CHECKOUT
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STORES = ("data/store_manifest.json", "data/store_manifest_oos.json")


def restore(checkout: Path, manifest_rel: str) -> dict:
    man = json.loads((ROOT / manifest_rel).read_text(encoding="utf-8"))
    commit = man["source_commit"].split()[0]
    dest = ROOT / man["store_dir"]
    if dest.exists():
        raise SystemExit(f"{dest} exists; restore never overwrites a store")
    tmp = dest.with_name(dest.name + ".restoring")
    if tmp.exists():
        shutil.rmtree(tmp)
    bad = []
    for rel, meta in man["files"].items():
        r = subprocess.run(
            ["git", "-C", str(checkout), "show", f"{commit}:data/store/{rel}"], capture_output=True
        )
        if r.returncode != 0:
            bad.append((rel, "missing in commit"))
            continue
        got = hashlib.sha256(r.stdout).hexdigest()
        if got != meta["sha256"]:
            bad.append((rel, f"sha256 {got[:12]} != {meta['sha256'][:12]}"))
            continue
        out = tmp / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(r.stdout)
    if bad:
        shutil.rmtree(tmp, ignore_errors=True)
        raise SystemExit(
            f"{manifest_rel}: {len(bad)} file(s) do not match, nothing restored: {bad[:5]}"
        )
    tmp.rename(dest)
    return {
        "manifest": manifest_rel,
        "commit": commit,
        "store_dir": man["store_dir"],
        "files": len(man["files"]),
        "sha256_match": len(man["files"]),
    }


if __name__ == "__main__":
    for m in STORES:
        print(json.dumps(restore(Path(sys.argv[1]), m)))
