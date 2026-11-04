import datetime as dt

import numpy as np
import pandas as pd
import pytest

from soxl_alert.labels.events import label_end
from soxl_alert.research.periods import (
    FINAL_EVALUATION_TOKEN,
    ResearchPeriods,
    SealedPeriodError,
    development_mask,
    final_oos_rows,
)
from soxl_alert.validation.splits import leaks, purged_kfold, walk_forward

IDX = pd.bdate_range("2020-01-01", periods=300, name="date")
P = ResearchPeriods(final_oos_start=IDX[250].date(), embargo_sessions=3, warmup_sessions=20)


def test_development_mask_purges_windows_reaching_oos():
    t1 = label_end(IDX, 5)
    m = development_mask(IDX, t1, P)
    assert not m.iloc[:20].any()  # warm-up
    last_dev = int(np.flatnonzero(m)[-1])
    # window end (pos+5) plus embargo 3 must stay before position 250
    assert last_dev + 5 + 3 < 250 and last_dev + 1 + 5 + 3 >= 250
    assert not m.iloc[250:].any()


def test_final_oos_is_sealed():
    frame = pd.DataFrame({"x": range(300)}, index=IDX)
    with pytest.raises(SealedPeriodError):
        final_oos_rows(frame, P, "please")
    assert len(final_oos_rows(frame, P, FINAL_EVALUATION_TOKEN)) == 50


def test_from_config():
    cfg = {
        "research": {"final_oos_start": "2024-01-02", "embargo_sessions": 5},
        "indicators": {"warmup_sessions": 130},
    }
    p = ResearchPeriods.from_config(cfg)
    assert p.final_oos_start == dt.date(2024, 1, 2) and p.embargo_sessions == 5


def dev_frame(h):
    idx = IDX[:-h]
    return idx, label_end(IDX, h).loc[idx]


@pytest.mark.parametrize("h", [1, 3, 5])
def test_walk_forward_has_no_overlap_and_is_past_only(h):
    idx, t1 = dev_frame(h)
    folds = walk_forward(idx, t1, n_folds=4, min_train=100)
    assert len(folds) == 4
    covered = np.concatenate([f.test for f in folds])
    assert (np.diff(covered) == 1).all() and covered[0] == 100
    for f in folds:
        assert leaks(idx, t1, f) == 0
        assert f.train.max() < f.test.min()
        # exactly h training rows before the block are purged (their windows reach into it)
        assert f.test.min() - len(f.train) == h


def test_without_purge_there_would_be_leaks():
    idx, t1 = dev_frame(5)
    from soxl_alert.validation.splits import Fold

    naive = Fold(train=np.arange(0, 150), test=np.arange(150, 200))
    assert leaks(idx, t1, naive) == 5


def test_purged_kfold_embargo():
    idx, t1 = dev_frame(3)
    folds = purged_kfold(idx, t1, n_folds=5, embargo=4)
    for f in folds:
        assert leaks(idx, t1, f) == 0
        hi = f.test.max()
        after = f.train[f.train > hi]
        if len(after):
            assert after.min() > hi + 3 + 4  # last test window end (hi+3) + embargo
    middle = folds[2]
    assert (middle.train < middle.test.min()).any() and (middle.train > middle.test.max()).any()


def test_unknown_label_end_rejected():
    t1 = label_end(IDX, 5)  # last rows NaT
    with pytest.raises(ValueError):
        walk_forward(IDX, t1, 3, 100)
