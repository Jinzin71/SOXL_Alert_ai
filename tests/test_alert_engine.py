"""Alert engine on real development dates (skipped when the store or the frozen card is absent)."""

import datetime as dt

import pytest
from conftest import ROOT

from soxl_alert.alerting.engine import OOSSealed, run_alert, to_markdown

CARDS = sorted((ROOT / "models" / "registry").glob("T7-*/card.json"))
pytestmark = pytest.mark.skipif(
    not CARDS or not (ROOT / "data" / "store_manifest.json").exists(),
    reason="store or frozen model not available",
)


@pytest.fixture(scope="module")
def env():
    from soxl_alert.config import load_config
    from soxl_alert.features.dataset import build_dataset

    cfg = load_config()
    return cfg, build_dataset(cfg)


def test_development_date_end_to_end_and_csv_input_agree(env, tmp_path):
    from soxl_alert.config import PROJECT_ROOT
    from soxl_alert.data.loader import load_source

    cfg, ds = env
    a = run_alert(ROOT, cfg, ds, dt.date(2023, 12, 14))
    h = a["horizons"]["3d"]
    assert h["status"] in ("NORMAL", "WATCH", "WARNING", "HIGH ALERT")
    assert 0 <= h["move_probability"] <= 1
    assert a["direction"]["up_probability"] is None
    assert any("in-sample" in w for w in a["warnings"])
    assert "SOXL" in to_markdown(a)
    f = cfg["features"]
    s = load_source(PROJECT_ROOT / cfg["data"]["manifest"], f["primary"], PROJECT_ROOT).frame
    s = s[s.index <= "2023-12-14"][["open", "high", "low", "close", "volume"]]
    s.index.name = "date"
    path = tmp_path / "soxl.csv"
    s.to_csv(path)
    assert run_alert(ROOT, cfg, ds, dt.date(2023, 12, 14), input_csv=path) == a


def test_sealed_and_missing_inputs(env, tmp_path):
    cfg, ds = env
    import copy

    sealed = copy.deepcopy(cfg)
    sealed["research"]["oos_evaluated"] = False  # the guard as it stood before the evaluation
    with pytest.raises(OOSSealed):
        run_alert(ROOT, sealed, ds, dt.date(2024, 1, 2))
    with pytest.raises(ValueError):
        run_alert(ROOT, cfg, ds, dt.date(2023, 12, 16))  # Saturday
    from soxl_alert.config import PROJECT_ROOT
    from soxl_alert.data.loader import load_source

    f = cfg["features"]
    s = load_source(PROJECT_ROOT / cfg["data"]["manifest"], f["primary"], PROJECT_ROOT).frame
    s = s[s.index <= "2023-12-12"][["open", "high", "low", "close", "volume"]]
    s.index.name = "date"
    path = tmp_path / "stale.csv"
    s.to_csv(path)
    a = run_alert(ROOT, cfg, ds, dt.date(2023, 12, 14), input_csv=path)
    assert a["horizons"]["3d"]["status"] == "ABSTAIN"
    assert "no bar" in a["horizons"]["3d"]["reason"]
