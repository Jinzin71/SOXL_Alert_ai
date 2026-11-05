"""Seed namespaces for SIM-DG-1 (R2.1 section 3.2, R2.2 section 7)."""

import hashlib

import numpy as np

SPEC_SHA256 = "8896dc7924a0d0a12e2d6ac7bec3e644d66929747dbdd45cfa193b980e48dbb5"


def seed_string(*parts, namespace="diag"):
    if namespace not in ("diag", "diag_timing", "diag_test"):
        raise ValueError("unknown namespace")
    return "|".join([namespace, SPEC_SHA256] + [str(p) for p in parts])


def rng_for(*parts, namespace="diag"):
    s = seed_string(*parts, namespace=namespace)
    seed = int(hashlib.sha256(s.encode("utf-8")).hexdigest()[:16], 16)
    return np.random.Generator(np.random.PCG64(seed))
