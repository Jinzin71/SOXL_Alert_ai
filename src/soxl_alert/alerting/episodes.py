"""Alert episodes and actual-event clusters (docs/phase6_plan.md 12-1).

An episode is a maximal run of consecutive alert days within one group (outer year); a non-alert
or ABSTAIN day ends it. A cluster is a maximal run of consecutive event days (label 1) within one
group. An episode hits a cluster when they share at least one day. Primary rule (dedup): episodes
in time order; an episode is credited only for clusters not credited to an earlier episode;
episodes overlapping only already-credited clusters are duplicates.
"""

from __future__ import annotations

import numpy as np


def runs(mask, groups) -> list[tuple[int, int]]:
    """(start, end) inclusive positions of maximal True runs that do not cross a group change."""
    mask = np.asarray(mask, bool)
    groups = np.asarray(groups)
    out, start = [], None
    for i, m in enumerate(mask):
        boundary = i > 0 and groups[i] != groups[i - 1]
        if start is not None and (not m or boundary):
            out.append((start, i - 1))
            start = None
        if m and start is None:
            start = i
    if start is not None:
        out.append((start, len(mask) - 1))
    return out


def episode_metrics(alert, y, groups) -> dict:
    alert = np.asarray(alert, bool)
    y = np.asarray(y, int)
    eps = runs(alert, groups)
    clusters = runs(y == 1, groups)
    cluster_of = np.full(len(y), -1)
    for k, (a, b) in enumerate(clusters):
        cluster_of[a : b + 1] = k
    credited: set[int] = set()
    hit_dedup = hit_raw = dup = 0
    hits_per_cluster = np.zeros(len(clusters), int)
    for a, b in eps:
        touched = {int(c) for c in cluster_of[a : b + 1] if c >= 0}
        for c in touched:
            hits_per_cluster[c] += 1
        if touched:
            hit_raw += 1
            new = touched - credited
            if new:
                hit_dedup += 1
                credited |= new
            else:
                dup += 1
    lengths = [b - a + 1 for a, b in eps]
    n_ep, n_cl = len(eps), len(clusters)
    return {
        "episodes": n_ep,
        "episode_len_mean": float(np.mean(lengths)) if lengths else float("nan"),
        "episode_len_max": int(max(lengths)) if lengths else 0,
        "episode_precision": hit_dedup / n_ep if n_ep else float("nan"),
        "episode_precision_incl_duplicates": hit_raw / n_ep if n_ep else float("nan"),
        "duplicate_episodes": dup,
        "clusters": n_cl,
        "cluster_recall": len(credited) / n_cl if n_cl else float("nan"),
        "clusters_hit_by_several_episodes": int((hits_per_cluster > 1).sum()),
    }
