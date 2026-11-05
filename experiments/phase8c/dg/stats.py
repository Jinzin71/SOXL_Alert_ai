"""DG-only statistics on the Rao-Blackwellized truth terms g (never on d or y)."""

import math

import numpy as np
from scipy import fft as sfft


def iact_geyer(x):
    """Integrated autocorrelation time by Geyer's initial positive sequence.
    Returns None for a constant series."""
    x = np.asarray(x, dtype=np.float64)
    n = x.size
    xc = x - x.mean()
    size = 1 << (2 * n - 1).bit_length()
    f = sfft.rfft(xc, size)
    acov = sfft.irfft(f * np.conj(f), size)[:n] / n
    if acov[0] <= 0.0:
        return None
    rho = acov / acov[0]
    m = (n - 1) // 2
    gam = rho[0 : 2 * m : 2] + rho[1 : 2 * m + 1 : 2]
    nonpos = np.nonzero(gam <= 0.0)[0]
    k = int(nonpos[0]) if nonpos.size else gam.size
    tau = -1.0 + 2.0 * float(gam[:k].sum())
    return max(tau, 1.0)


def batch_se(x, b):
    """Non-overlapping batch-means SE of the mean; returns (se, n_batches)."""
    nb = x.size // b
    if nb < 2:
        return None, nb
    means = x[: nb * b].reshape(nb, b).mean(axis=1)
    return float(means.std(ddof=1) / math.sqrt(nb)), nb


def pow2_at_least(v):
    return 1 << max(0, math.ceil(math.log2(max(v, 1.0))))
