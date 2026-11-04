"""Time-ordered splits with purging and embargo (plan sections 4 and 7).

A row t carries a label window [t, t1] (t1 = session t+h). Two rows leak into each other when their
windows overlap, so:

- **purge**: a training row is dropped when its window [t, t1] overlaps the test block's span
  [first test date, last test t1];
- **embargo**: training rows starting within ``embargo`` sessions after the test block are also
  dropped (only matters when training data lies after the test block, as in k-fold).

``walk_forward`` trains on the past only (expanding window). ``purged_kfold`` uses data on both
sides of each test block, for in-sample model selection inside the development period.
Random shuffles are never produced.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Fold:
    train: np.ndarray  # integer positions
    test: np.ndarray

    def describe(self, index: pd.DatetimeIndex) -> dict:
        return {
            "train": [str(index[self.train[0]].date()), str(index[self.train[-1]].date())],
            "test": [str(index[self.test[0]].date()), str(index[self.test[-1]].date())],
            "n_train": int(len(self.train)),
            "n_test": int(len(self.test)),
        }


def _positions(index: pd.DatetimeIndex, t1: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Row positions and label-end positions. A label end may lie after the last row (e.g. in the
    purged gap before the OOS period); its position is then where it would be inserted, which
    keeps every comparison a comparison of dates."""
    if not index.is_monotonic_increasing or index.has_duplicates:
        raise ValueError("index must be strictly increasing")
    ends = pd.DatetimeIndex(t1.reindex(index))
    if ends.isna().any():
        raise ValueError("every row needs a label end date (drop rows whose label is unknown)")
    if (ends < index).any():
        raise ValueError("label end before its row date")
    end = index.searchsorted(ends, side="left")
    # An end date between two rows maps to the later row: conservative (purges more, never less).
    return np.arange(len(index)), end


def _purged_train(pos, end, test_lo, test_hi_end, embargo, candidates) -> np.ndarray:
    overlap = (pos <= test_hi_end) & (end >= test_lo)
    after = (pos > test_hi_end) & (pos <= test_hi_end + embargo)
    return candidates[~(overlap | after)[candidates]]


def walk_forward(
    index: pd.DatetimeIndex,
    t1: pd.Series,
    n_folds: int,
    min_train: int,
    embargo: int = 0,
) -> list[Fold]:
    """Expanding-window folds: equal consecutive test blocks after ``min_train`` rows."""
    pos, end = _positions(index, t1)
    if min_train >= len(pos):
        raise ValueError("min_train leaves no test data")
    blocks = np.array_split(pos[min_train:], n_folds)
    folds = []
    for block in blocks:
        lo, hi = block[0], block[-1]
        train = _purged_train(pos, end, lo, end[hi], embargo, pos[pos < lo])
        folds.append(Fold(train=train, test=block))
    return folds


def purged_kfold(index: pd.DatetimeIndex, t1: pd.Series, n_folds: int, embargo: int) -> list[Fold]:
    """Contiguous (unshuffled) k-fold with purging and embargo."""
    pos, end = _positions(index, t1)
    folds = []
    for block in np.array_split(pos, n_folds):
        lo, hi = block[0], block[-1]
        candidates = pos[(pos < lo) | (pos > hi)]
        folds.append(Fold(_purged_train(pos, end, lo, end[hi], embargo, candidates), block))
    return folds


def leaks(index: pd.DatetimeIndex, t1: pd.Series, fold: Fold) -> int:
    """Number of training rows whose label window overlaps the test block's span."""
    pos, end = _positions(index, t1)
    lo, hi_end = fold.test[0], end[fold.test[-1]]
    tr = fold.train
    return int(((pos[tr] <= hi_end) & (end[tr] >= lo)).sum())


def walk_forward_years(index: pd.DatetimeIndex, t1: pd.Series, test_years: list[int]) -> list[Fold]:
    """One fold per calendar year: test = that year's rows, train = all earlier rows whose label
    window ends before the year's first row (purged). Training never sees later data."""
    pos, end = _positions(index, t1)
    folds = []
    for year in test_years:
        block = pos[index.year == year]
        if len(block) == 0:
            raise ValueError(f"no rows in test year {year}")
        lo, hi = block[0], block[-1]
        train = _purged_train(pos, end, lo, end[hi], 0, pos[pos < lo])
        if len(train) == 0:
            raise ValueError(f"no training rows before {year}")
        folds.append(Fold(train=train, test=block))
    return folds
