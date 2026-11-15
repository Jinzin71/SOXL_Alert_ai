"""T7 stage and alert rate by volatility quintile (decision record 35 addendum 3), report only:
the table arithmetic on synthetic rows, the abstain rules, and (with the raw stores) that the
2024~ reference reproduces the 2024-2026 backtest figures the briefing already quotes."""

import json

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT, raw_available

from soxl_alert.alerting import tiers as TI
from soxl_alert.live import quant
from soxl_alert.reports import t7_vol_quintiles as T

EDGES = [0.2, 0.4, 0.6, 0.8]


def test_the_table_counts_alerts_hits_and_abstains():
    rank = np.array([0.1, 0.1, 0.1, 0.5, 0.5, 0.9, 0.9, 0.9])
    y = np.array([1, 0, 1, 1, 0, 1, 0, 0], float)
    st = np.array(
        [TI.WARNING, TI.HIGH_ALERT, TI.NORMAL, TI.WATCH, TI.WARNING, TI.NORMAL, TI.ABSTAIN, 0]
    )
    t = {r["quintile"]: r for r in T.table(rank, y, st, EDGES)}
    q1 = t[1]
    assert (q1["rows"], q1["scored"], q1["events"], q1["alert_days"], q1["hits"]) == (3, 3, 2, 2, 1)
    assert q1["alert_rate"] == pytest.approx(2 / 3) and q1["precision"] == 0.5
    assert q1["recall"] == 0.5 and q1["high_alert_days"] == 1
    assert t[3]["alert_days"] == 1 and t[3]["hits"] == 0 and t[3]["watch_days"] == 1
    q5 = t[5]
    assert q5["abstain"] == 1 and q5["scored"] == 2 and q5["alert_rate"] == 0.0
    assert q5["precision"] is None and q5["recall"] == 0.0
    assert t[2]["rows"] == 0 and t[2]["base_rate"] is None
    assert t["all"]["rows"] == 8 and t["all"]["alert_days"] == 3


def test_stages_follow_the_engine_abstain_rules():
    card = {
        "features": ["a", "b"],
        "support": {"a": [0, 1], "b": [0, 1]},
        "thresholds": {"model": {"watch": 0.3, "warning": 0.5, "high_alert": 0.8}},
    }

    class M:
        def predict_proba(self, f):
            return f["s"].to_numpy()

    f = pd.DataFrame(
        {"a": [0.5, np.nan, 2.0, 0.5], "b": [0.5, 0.5, 2.0, 0.5], "s": [0.9, 0.9, 0.9, 0.4]}
    )
    st = T.stages(f, card, M(), max_outside=1).tolist()
    assert st == [TI.HIGH_ALERT, TI.ABSTAIN, TI.ABSTAIN, TI.WATCH]
    assert T.stages(f, card, M(), max_outside=2).tolist()[2] == TI.HIGH_ALERT


def test_the_stored_result_is_descriptive_and_matches_the_quoted_backtest():
    d = json.loads((ROOT / T.OUT).read_text(encoding="utf-8"))
    assert "Descriptive only" in d["note"] and "in-sample" in d["note"]
    dev, ref = d["periods"]
    assert dev["last"] < "2024-01-02" <= ref["first"]
    allr = ref["table"][-1]
    b = quant.BACKTEST_2024_2026
    assert allr["alert_rate"] == pytest.approx(b["alert_rate"], abs=5e-5)
    assert allr["precision"] == pytest.approx(b["precision"], abs=5e-5)
    assert allr["recall"] == pytest.approx(b["recall"], abs=5e-5)
    assert allr["base_rate"] == pytest.approx(b["base_rate"], abs=5e-5)
    # the observation the report checks: Q5 alerts least in both periods
    for p in (dev, ref):
        rates = [r["alert_rate"] for r in p["table"][:5]]
        assert rates[4] == min(rates) and rates[4] < 0.05


@pytest.mark.skipif(
    not raw_available("soxl_alert_store", "soxl_alert_store_oos"), reason="raw stores not present"
)
def test_the_stored_result_is_reproduced_from_the_stores():
    from soxl_alert.config import load_config

    assert T.compute(ROOT, load_config()) == json.loads((ROOT / T.OUT).read_text("utf-8"))
