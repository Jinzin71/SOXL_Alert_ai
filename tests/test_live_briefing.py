"""Live briefing (decision record 23): secret masking, the LLM stage lock, the live-data guard,
the frozen-card reproduction, holidays, and mocked Yahoo / Gemini / Telegram responses. No network:
every transport is replaced by a fake."""

import copy
import datetime as dt
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from conftest import ROOT

from soxl_alert.config import load_config
from soxl_alert.data import calendar as cal
from soxl_alert.live import brief as LB
from soxl_alert.live import data as D
from soxl_alert.live import debate as DB
from soxl_alert.live import gemini, guard, livelog, secrets, telegram
from soxl_alert.live.params import CARD, PARAMS, FrozenT7

ENV = {
    "GEMINI_API_KEY": "AIzaFAKEKEY1234567890",
    "TELEGRAM_BOT_TOKEN": "123456:FAKE-TOKEN-abcdef",
    "TELEGRAM_CHAT_ID": "987654321",
}
NOW = dt.datetime(2026, 11, 6, 22, 30, tzinfo=dt.UTC)  # Friday after the close


# ----------------------------------------------------------------------------- mock market
def chart_payload(dates, close, volume, adj_factor=1.0, tz="America/New_York") -> bytes:
    ts = [int(dt.datetime.combine(d, dt.time(9, 30), dt.UTC).timestamp()) + 5 * 3600 for d in dates]
    c = np.asarray(close, float)
    return json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {"exchangeTimezoneName": tz},
                        "timestamp": ts,
                        "indicators": {
                            "quote": [
                                {
                                    "open": (c * 0.995).tolist(),
                                    "high": (c * 1.03).tolist(),
                                    "low": (c * 0.97).tolist(),
                                    "close": c.tolist(),
                                    "volume": np.asarray(volume, float).tolist(),
                                }
                            ],
                            "adjclose": [{"adjclose": (c * adj_factor).tolist()}],
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()


def mock_market(last=dt.date(2026, 11, 6), n=800, seed=7):
    """One fixed price path on 2023-01-03..2026-11-30, cut at ``last`` (so a later fetch sees
    the same values on the same dates, as real data would)."""
    all_dates = [d.date() for d in cal.sessions(dt.date(2023, 1, 3), dt.date(2026, 11, 30))]
    rng = np.random.default_rng(seed)
    keep = [i for i, d in enumerate(all_dates) if d <= last][-n:]
    out = {}
    for i, (k, sym) in enumerate(D.SYMBOLS.items()):
        vol = 0.045 if k == "soxl" else 0.012
        c = 40 * np.exp(np.cumsum(rng.normal(0.0004, vol, len(all_dates))))
        if k == "vix":
            t = np.arange(len(all_dates))
            c = 18 + 4 * np.abs(np.sin(t / 40)) + rng.normal(0, 0.5, len(all_dates))
        v = rng.lognormal(17, 0.35, len(all_dates)) * (1 + i)
        out[sym] = ([all_dates[i] for i in keep], c[keep], v[keep])
    return out


def getter_for(market):
    def get(url, timeout=30.0):
        sym = url.split("/chart/")[1].split("?")[0].replace("%5E", "^")
        dates, c, v = market[sym]
        return chart_payload(dates, c, v, adj_factor=0.98 if sym == "SOXL" else 1.0)

    return get


@pytest.fixture
def root(tmp_path):
    """A temporary project: the real card, parameters, config and label scenarios, and a
    reference file consistent with the mock market (the real one lists real closes)."""
    r = tmp_path / "proj"
    for rel in (CARD, PARAMS, Path("config/label_scenarios.yaml")):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, r / rel)
    m = mock_market()
    dates, c, _ = m["SOXL"]
    ref = {"close_raw": {str(d): float(x) for d, x in zip(dates[-70:-10], c[-70:-10], strict=True)}}
    (r / D.REFERENCE).write_text(json.dumps(ref))
    return r


@pytest.fixture
def cfg():
    return copy.deepcopy(load_config())


def echo_llm(prompt, max_tokens, env=None):
    """A fake model that repeats the T7 stage found in its input and writes no numbers."""
    import re

    stage = re.search(r'"stage": "([A-Z ]+)"', prompt).group(1)
    return json.dumps({"stage": stage, "opinion": "입력만 보고 해설한다."}), {"total_tokens": 5}


def good_llm(stage):
    def gen(prompt, max_tokens, env=None):
        return (
            json.dumps({"stage": stage, "opinion": f"오늘 단계는 {stage}이다. 입력 숫자만 본다."}),
            {"total_tokens": 10},
        )

    return gen


# ----------------------------------------------------------------------------- secrets
def test_mask_removes_every_secret_and_the_telegram_url_form():
    s = f"key={ENV['GEMINI_API_KEY']} url=https://api.telegram.org/bot{ENV['TELEGRAM_BOT_TOKEN']}/x"
    s += f" chat={ENV['TELEGRAM_CHAT_ID']}"
    m = secrets.mask(s, ENV)
    assert all(v not in m for v in ENV.values()) and "/bot***/" in m
    assert secrets.mask("https://api.telegram.org/botANYTHING/sendMessage", {}) == (
        "https://api.telegram.org/bot***/sendMessage"
    )


def test_telegram_and_gemini_errors_are_masked():
    def boom(url, body, headers, timeout):
        raise OSError(f"failed {url} {headers} {body.decode()}")

    with pytest.raises(telegram.TelegramError) as e:
        telegram.send("hi", env=ENV, post=boom)
    assert all(v not in str(e.value) for v in ENV.values())
    with pytest.raises(gemini.GeminiUnavailable) as e2:
        gemini.generate("p", 10, env=ENV, post=boom)
    assert all(v not in str(e2.value) for v in ENV.values())


def test_only_the_three_named_secrets_exist():
    with pytest.raises(ValueError):
        secrets.get("OPENAI_API_KEY", {"OPENAI_API_KEY": "x"})
    with pytest.raises(secrets.MissingSecret):
        secrets.get("GEMINI_API_KEY", {})


def test_no_secret_value_in_source_or_workflow():
    for p in [
        *(ROOT / "src" / "soxl_alert" / "live").glob("*.py"),
        *(ROOT / ".github").rglob("*.yml"),
    ]:
        t = p.read_text(encoding="utf-8")
        assert "AIza" not in t and "bot" + "123" not in t, p


# ----------------------------------------------------------------------------- live guard
def test_live_session_refuses_every_training_path(cfg):
    from soxl_alert.alerting import tiers
    from soxl_alert.features.dataset import build_dataset
    from soxl_alert.models.baselines import LogReg
    from soxl_alert.optimize.calibration import Calibrator

    X = pd.DataFrame({"a": [0.0, 1.0, 2.0, 3.0]})
    y = np.array([0, 1, 0, 1])
    with guard.live_session():
        for call in (
            lambda: LogReg(columns=("a",)).fit(X, y),
            lambda: Calibrator("platt").fit(np.array([0.1, 0.9]), np.array([0, 1])),
            lambda: tiers.threshold([0.1, 0.2, 0.3], 0.15),
            lambda: build_dataset(cfg),
        ):
            with pytest.raises(guard.LiveDataMisuse):
                call()
    with pytest.raises(guard.LiveDataMisuse):  # live-marked data outside a session
        LogReg(columns=("a",)).fit(guard.mark_live(X.copy()), y)
    LogReg(columns=("a",)).fit(X, y)  # research data are unaffected


def test_research_loader_never_reads_data_live(tmp_path):
    from soxl_alert.data.loader import load_source

    (tmp_path / "data").mkdir()
    (tmp_path / "data/manifest.yaml").write_text(
        "sources:\n  x: {kind: csv, path: data/live/soxl.csv, columns: [date, close]}\n"
    )
    with pytest.raises(guard.LiveDataMisuse):
        load_source(tmp_path / "data/manifest.yaml", "x", tmp_path)


# ----------------------------------------------------------------------------- frozen card
def test_exported_parameters_reproduce_the_card_fingerprint():
    m = FrozenT7.load(ROOT)  # raises unless the stored rows give the card's SHA-256
    assert m.columns == json.loads((ROOT / CARD).read_text())["features"]


@pytest.mark.skipif(
    not (ROOT / "data" / "store_manifest.json").exists()
    or not (ROOT / "data" / "store_manifest_oos.json").exists(),
    reason="stores not available",
)
@pytest.mark.needs_raw_data
def test_frozen_card_reproduces_the_2024_2026_backtest(cfg):
    """Reproduction only (not new evidence): 710 rows, 60 alerts, 26 hits as in the S2 report."""
    from soxl_alert.develop import wf
    from soxl_alert.features.dataset import build_dataset
    from soxl_alert.optimize.targets import Target

    cfg["research"]["oos_evaluated"] = True
    ds = build_dataset(cfg, ROOT, last_bar=dt.date(2026, 11, 3))
    rows = wf.study_rows(ds, Target("T7", "barrier_vol", 3, "any"), dt.date(2026, 11, 3), 130)
    m = rows.index >= "2024-01-01"
    card = json.loads((ROOT / CARD).read_text())
    s = FrozenT7.load(ROOT).predict_proba(ds.features.loc[rows.index[m]])
    a = s >= card["thresholds"]["model"]["warning"]
    y = rows.y[m]
    assert (int(m.sum()), int(a.sum()), int((a & (y == 1)).sum())) == (710, 60, 26)
    assert round(a.mean(), 3) == 0.085 and round((a & (y == 1)).sum() / a.sum(), 3) == 0.433


# ----------------------------------------------------------------------------- data
def test_parse_chart_adjusts_ohlc_and_keeps_the_traded_close():
    d = [dt.date(2026, 11, 5), dt.date(2026, 11, 6)]
    df = D.parse_chart(chart_payload(d, [10.0, 11.0], [1, 2], adj_factor=0.9))
    assert list(df.index.date) == d
    assert df["close"].tolist() == pytest.approx([9.0, 9.9]) and df["close_raw"].tolist() == [
        10.0,
        11.0,
    ]


def test_last_final_session_handles_close_holiday_and_weekend():
    assert D.last_final_session(dt.datetime(2026, 11, 6, 22, 30, tzinfo=dt.UTC)) == dt.date(
        2026, 11, 6
    )
    assert D.last_final_session(dt.datetime(2026, 11, 6, 20, 0, tzinfo=dt.UTC)) == dt.date(
        2026, 11, 5
    )  # 15:00 ET, before the close
    assert D.last_final_session(dt.datetime(2026, 11, 26, 22, 30, tzinfo=dt.UTC)) == dt.date(
        2026, 11, 25
    )  # Thanksgiving
    assert D.last_final_session(dt.datetime(2026, 11, 8, 22, 30, tzinfo=dt.UTC)) == dt.date(
        2026, 11, 6
    )  # Sunday


def test_fetch_writes_a_manifest_and_load_checks_it(root):
    m = D.fetch(root, NOW, get=getter_for(mock_market()))
    e = m["files"]["soxl.csv"]
    assert e["last"] == "2026-11-06" and len(e["sha256"]) == 64 and "adjusted" in e["adjustment"]
    frames, _ = D.load(root)
    assert guard.is_live(frames["soxl"])
    (root / D.LIVE_DIR / "soxl.csv").write_text("tampered")
    with pytest.raises(D.LiveDataError):
        D.load(root)


# ----------------------------------------------------------------------------- the briefing
def test_dry_run_with_mocked_gemini_keeps_the_t7_stage(root, cfg):
    res = LB.run(root, cfg, NOW, env=ENV, getter=getter_for(mock_market()), generate=echo_llm)
    assert res["status"] == "BRIEFED"
    out = json.loads(Path(res["json"]).read_text())
    stage = out["horizons"]["3d"]["status"]
    assert out["final_stage"] == stage and out["commentary"]["valid"]
    assert out["commentary"]["calls"] == 6
    for n in ("확률은 보정되지 않았다", "방향(급등/급락) 정보 없음", "매매 지시 아님"):
        assert n in res["message"]
    assert len(res["message"]) <= 4000 and not res["sent"]


def test_llm_cannot_change_the_stage_or_invent_numbers(root, cfg):
    getter = getter_for(mock_market())
    LB.run(root, cfg, NOW, env=ENV, getter=getter, use_llm=False, log_path=root / "a.jsonl")
    frames, _ = D.load(root)
    with guard.live_session():
        from soxl_alert.live import quant

        alert = quant.alert(root, cfg, frames, dt.date(2026, 11, 6))
        facts = quant.facts(cfg, frames, dt.date(2026, 11, 6), alert)
    stage = facts["quant"]["stage"]
    other = "HIGH ALERT" if stage != "HIGH ALERT" else "NORMAL"
    assert DB.run(facts, env=ENV, generate=good_llm(stage))["valid"]

    def wrong_stage(p, n, env=None):
        return json.dumps({"stage": other, "opinion": "단계를 올려야 한다."}), {}

    def names_other(p, n, env=None):
        return json.dumps({"stage": stage, "opinion": f"사실상 {other} 수준이다."}), {}

    def invents(p, n, env=None):
        return json.dumps({"stage": stage, "opinion": "확률은 87.3%로 보인다."}), {}

    for bad in (wrong_stage, names_other, invents):
        r = DB.run(facts, env=ENV, generate=bad)
        assert not r["valid"] and r["summary"] is None
    res = LB.run(
        root,
        cfg,
        NOW,
        env=ENV,
        getter=getter,
        fetch=False,
        generate=wrong_stage,
        log_path=root / "b.jsonl",
        out_dir=root / "o",
    )
    out = json.loads(Path(res["json"]).read_text())
    assert out["final_stage"] == stage and not out["commentary"]["valid"]
    assert "4역할 해설 없음" in res["message"] and other not in res["message"].split("알아 둘")[0]


def test_gemini_failure_retries_once_then_numbers_only(root, cfg):
    calls = []

    def flaky(url, body, headers, timeout):
        calls.append(1)
        raise TimeoutError("timed out")

    with pytest.raises(gemini.GeminiUnavailable):
        gemini.generate("p", 10, env=ENV, post=flaky)
    assert len(calls) == 2

    def gen(p, n, env=None):
        return gemini.generate(p, n, env=env, post=flaky)

    res = LB.run(root, cfg, NOW, env=ENV, getter=getter_for(mock_market()), generate=gen)
    assert res["status"] == "BRIEFED" and "4역할 해설 없음" in res["message"]


def test_send_uses_telegram_once_and_logs_the_message_hash(root, cfg):
    sent = []

    def post(url, body, headers, timeout):
        sent.append(json.loads(body))
        return json.dumps({"ok": True, "result": {"message_id": 5}}).encode()

    res = LB.run(
        root,
        cfg,
        NOW,
        send=True,
        use_llm=False,
        env=ENV,
        getter=getter_for(mock_market()),
        post=post,
    )
    assert res["sent"] and len(sent) == 1 and sent[0]["chat_id"] == ENV["TELEGRAM_CHAT_ID"]
    line = livelog.entries(root / livelog.REL)[-1]
    assert line["kind"] == "brief" and line["sent"] and len(line["message_sha256"]) == 64
    assert line["stage"] == res["stage"]


def test_no_new_bar_sends_nothing_and_logs_no_data(root, cfg):
    getter = getter_for(mock_market())
    LB.run(root, cfg, NOW, use_llm=False, env=ENV, getter=getter)
    sat = dt.datetime(2026, 11, 7, 22, 30, tzinfo=dt.UTC)  # Saturday: same latest bar
    res = LB.run(root, cfg, sat, send=True, use_llm=False, env=ENV, getter=getter)
    assert res["status"] == "NO_DATA" and not res["sent"]
    late = getter_for(mock_market(last=dt.date(2026, 11, 5)))  # delay: Friday bar missing
    res2 = LB.run(root, cfg, NOW, send=True, use_llm=False, env=ENV, getter=late)
    assert res2["status"] == "NO_DATA"
    kinds = [e["kind"] for e in livelog.entries(root / livelog.REL)]
    assert kinds.count("no_data") == 2 and kinds.count("brief") == 1


def test_overlap_mismatch_stops_with_a_masked_error(root, cfg):
    ref = json.loads((root / D.REFERENCE).read_text())
    k = sorted(ref["close_raw"])[0]
    ref["close_raw"][k] *= 1.02
    (root / D.REFERENCE).write_text(json.dumps(ref))
    with pytest.raises(secrets.SafeError, match="differs from the development store"):
        LB.run(root, cfg, NOW, use_llm=False, env=ENV, getter=getter_for(mock_market()))
    last = livelog.entries(root / livelog.REL)[-1]
    assert last["kind"] == "error" and all(v not in json.dumps(last) for v in ENV.values())


# ----------------------------------------------------------------------------- live log
def test_outcomes_are_scored_once_and_the_report_waits_for_the_sample(root, cfg):
    m = mock_market()
    log = root / livelog.REL
    LB.run(
        root,
        cfg,
        dt.datetime(2026, 11, 3, 22, 30, tzinfo=dt.UTC),
        use_llm=False,
        env=ENV,
        getter=getter_for(mock_market(last=dt.date(2026, 11, 3))),
    )
    LB.run(root, cfg, NOW, use_llm=False, env=ENV, getter=getter_for(m))
    outs = [e for e in livelog.entries(log) if e["kind"] == "outcome"]
    assert [o["date"] for o in outs] == ["2026-11-03"] and outs[0]["t1"] == "2026-11-06"
    LB.run(root, cfg, NOW, use_llm=False, env=ENV, getter=getter_for(m))  # same day: no re-score
    assert len([e for e in livelog.entries(log) if e["kind"] == "outcome"]) == 1
    assert livelog.verify(log) == len(livelog.entries(log))
    rep = livelog.report(log)
    assert rep["status"] == "판정 불가, 서술용" and rep["scored_days"] == 1
    text = log.read_text().splitlines()
    text[0] = text[0].replace('"brief"', '"brief", "x": 1')
    log.write_text("\n".join(text) + "\n")
    with pytest.raises(livelog.LogBroken):
        livelog.verify(log)
