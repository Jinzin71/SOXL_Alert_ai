"""Live briefing (decision record 23): secret masking, the LLM stage lock, the live-data guard,
the frozen-card reproduction, holidays, and mocked Yahoo / Gemini / Telegram responses. No network:
every transport is replaced by a fake."""

import copy
import datetime as dt
import json
import re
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
from soxl_alert.live import gemini, guard, livelog, nextday, secrets, telegram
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


def mock_market(last=dt.date(2026, 11, 6), n=1200, seed=7):
    """One fixed price path on 2019-01-02..2026-11-30, cut at ``last`` (so a later fetch sees
    the same values on the same dates, as real data would)."""
    all_dates = [d.date() for d in cal.sessions(dt.date(2019, 1, 2), dt.date(2026, 11, 30))]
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
    for rel in (CARD, PARAMS, nextday.TABLE, Path("config/label_scenarios.yaml")):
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
def ok_post(sent):
    def post(url, body, headers, timeout):
        sent.append(json.loads(body))
        return json.dumps({"ok": True, "result": {"message_id": len(sent)}}).encode()

    return post


def run(root, cfg, now=NOW, market=None, **kw):
    kw.setdefault("use_llm", False)
    return LB.run(root, cfg, now, env=ENV, getter=getter_for(market or mock_market()), **kw)


def kinds(root):
    return [e["kind"] for e in livelog.entries(root / livelog.REL)]


# ----------------------------------------------------------------------------- message format
def test_dry_run_writes_no_live_log_and_uses_the_new_format(root, cfg):
    res = run(root, cfg, use_llm=True, generate=echo_llm)
    assert res["status"] == "BRIEFED" and res["mode"] == "dry-run" and not res["sent"]
    assert not (root / livelog.REL).exists()  # nothing written to the live log
    assert Path(res["json"]).parent == root / "live" / "dryrun"
    out = json.loads(Path(res["json"]).read_text())
    msg = res["message"]
    assert msg.startswith("[SOXL 브리핑] 2026-11-06 (미국 종가 기준)")
    assert "3일 내 큰 변동 경보: " in msg and "다음 거래일 ±5% 이상: 같은 변동성 구간 과거 " in msg
    assert "AI 토론" in msg and "- 기술: " in msg and "요약: " in msg
    for gone in (
        "T7 원점수",
        "알아 둘 점",
        "관찰 ≥",
        "high_vol",
        "low_vol",
        "mid_vol",
        "uptrend",
        "downtrend",
        "확률은 보정되지 않았다",
        "방향을 맞히는 근거",
    ):
        assert gone not in msg
    assert re.search(r"VIX [\d.]+ \(1년 순위 \d+%\)", msg)
    assert out["fixed_notes"] and out["next_day"]["note"] == nextday.NOTE
    assert out["thresholds"]["warning"] > 0 and out["horizons"]["3d"]["raw_score"] is not None
    assert out["final_stage"] == out["horizons"]["3d"]["status"] and out["commentary"]["valid"]
    assert len(msg) <= 4000


def test_regime_and_stage_words_are_all_translated():
    assert set(LB.VOL_KO) == {"low_vol", "mid_vol", "high_vol", "unknown"}
    assert set(LB.TREND_KO) == {"uptrend", "downtrend", "unknown"}
    from soxl_alert.alerting import tiers

    assert set(LB.STAGE_KO) == set(tiers.NAMES.values())


def test_abstain_and_missing_commentary_lines():
    alert = {
        "as_of": "2026-11-06",
        "horizons": {"3d": {"status": "ABSTAIN", "reason": "x"}},
        "regime": None,
    }
    msg = LB.message(alert, {}, None, {"valid": False, "code": "unavailable"})
    assert "3일 내 큰 변동 경보: 판단 보류 (x)" in msg
    assert msg.splitlines()[-2:] == ["AI 토론", "없음 (LLM 호출 실패)"]


# ----------------------------------------------------------------------------- next-day table
def test_next_day_table_is_pinned_and_from_2010_2023_only():
    t = nextday.load(ROOT)
    assert t["period"]["last"] < "2024-01-02" and len(t["edges"]) == 4 and len(t["table"]) == 5
    assert sum(r["rows"] for r in t["table"]) == t["period"]["rows"]
    assert "close_fixed, 1, any" in t["target"] and "rv_20_rank_252" in t["rank"]
    assert [nextday.quintile(v, t["edges"]) for v in (0.0, t["edges"][0], 0.99)] == [1, 1, 5]


def test_tampered_table_is_refused(root):
    p = root / nextday.TABLE
    p.write_text(p.read_text().replace('"rows"', '"rows" ', 1))
    with pytest.raises(nextday.TableMismatch):
        nextday.load(root)


# ----------------------------------------------------------------------------- LLM lock
def facts_of(root, cfg):
    run(root, cfg)
    frames, _ = D.load(root)
    with guard.live_session():
        from soxl_alert.live import quant

        alert = quant.alert(root, cfg, frames, dt.date(2026, 11, 6))
        facts = quant.facts(cfg, frames, dt.date(2026, 11, 6), alert)
        table = nextday.load(root)
        ranks = quant.vol_ranks(cfg, frames, dt.date(2026, 11, 6))
        nd = nextday.today(table, quant.vol_rank(cfg, frames, dt.date(2026, 11, 6), ranks))
        nd["recent"] = nextday.recent(
            frames["soxl"], ranks, scenarios(root, cfg), dt.date(2026, 11, 6), table["edges"], 130
        )
    facts["next_day"] = LB.next_day_facts(nd)
    with guard.live_session():
        b = quant.barrier(frames["soxl"], scenarios(root, cfg), dt.date(2026, 11, 6))
    facts["quant"]["barrier_up_pct"] = b["up_pct"]
    facts["quant"]["barrier_down_pct"] = b["down_pct"]
    return facts


def scenarios(root, cfg):
    from soxl_alert.features.dataset import load_scenarios

    return load_scenarios(root / cfg["labels"]["scenarios_file"])[0]


def reply(stage, text):
    return json.dumps({"stage": stage, "opinion": text}, ensure_ascii=False), {}


def test_llm_cannot_change_the_stage_numbers_or_claim_a_direction(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    other = "HIGH ALERT" if stage != "HIGH ALERT" else "NORMAL"
    nd = facts["next_day"]
    assert DB.run(facts, env=ENV, generate=good_llm(stage))["valid"]
    ok = f"과거 같은 구간의 큰 움직임 빈도는 {nd['event_rate_pct']}%였고 Sto 80 기준선과 비교한다."
    assert DB.run(facts, env=ENV, generate=lambda p, n, env=None: reply(stage, ok))["valid"]
    bad = (
        reply(other, "단계를 올려야 한다."),
        reply(stage, f"사실상 {other} 수준이다."),
        reply(stage, "확률은 87.3%로 보인다."),
        reply(stage, f"다음 거래일 큰 움직임 빈도는 {nd['event_rate_pct'] + 9}%다."),
        reply(stage, "내일은 상승할 가능성이 크다."),
        reply(stage, "하락 전망이 우세하다."),
    )
    for b in bad:  # every opinion round fails after its re-ask -> no opinions -> discarded
        r = DB.run(facts, env=ENV, generate=lambda p, n, env=None, b=b: b)
        assert (
            not r["valid"]
            and r["code"] == "rejected"
            and r["excluded"].keys() == set(DB.OPINION_ROLES)
        )
        assert len(r["rounds"]) == 8 and [x["attempt"] for x in r["rounds"]] == [1, 2] * 4


def test_a_violating_round_is_asked_once_more_and_may_recover(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    seen = []

    def gen(p, n, env=None):
        seen.append(p)
        if len(seen) == 2:  # the second round's first answer breaks a rule
            return reply(stage, "확률은 87.3%다.")
        return reply(stage, "입력만 보고 해설한다.")

    r = DB.run(facts, env=ENV, generate=gen)
    assert r["valid"] and r["calls"] == 7 and DB.MAX_RULE_CALLS == 12
    assert "직전 답이 규칙을 어겼다" in seen[2] and "87.3" in seen[2]


def test_final_stage_is_t7_even_when_commentary_is_discarded(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    other = "HIGH ALERT" if stage != "HIGH ALERT" else "NORMAL"
    res = run(
        root,
        cfg,
        fetch=False,
        use_llm=True,
        generate=lambda p, n, env=None: reply(other, "단계를 올려야 한다."),
    )
    out = json.loads(Path(res["json"]).read_text())
    assert out["final_stage"] == stage and not out["commentary"]["valid"]
    assert out["commentary"]["reason"] and "AI 토론\n없음 (" in res["message"]
    assert other not in res["message"]


def test_gemini_failure_retries_once_then_numbers_only(root, cfg):
    calls = []

    def flaky(url, body, headers, timeout):
        calls.append(1)
        raise TimeoutError("timed out")

    with pytest.raises(gemini.GeminiUnavailable):
        gemini.generate("p", 10, env=ENV, post=flaky)
    assert len(calls) == 2
    res = run(
        root,
        cfg,
        use_llm=True,
        generate=lambda p, n, env=None: gemini.generate(p, n, env=env, post=flaky),
    )
    assert res["status"] == "BRIEFED" and "없음 (LLM 호출 실패)" in res["message"]


# ----------------------------------------------------------------------------- send, retry, log
def test_dry_run_then_send_on_the_same_day(root, cfg):
    run(root, cfg)
    sent = []
    res = run(root, cfg, send=True, post=ok_post(sent))
    assert res["status"] == "BRIEFED" and res["sent"] and len(sent) == 1
    assert sent[0]["chat_id"] == ENV["TELEGRAM_CHAT_ID"]
    line = livelog.entries(root / livelog.REL)[-1]
    assert line["kind"] == "brief" and line["sent"] and len(line["message_sha256"]) == 64
    assert line["quintile"] in range(1, 6) and line["stage"] == res["stage"]


def test_retry_run_is_silent_after_a_brief_and_never_sends_twice(root, cfg):
    sent = []
    run(root, cfg, send=True, post=ok_post(sent))
    before = (root / livelog.REL).read_text()
    retry = dt.datetime(2026, 11, 7, 0, 30, tzinfo=dt.UTC)  # Saturday 00:30 UTC = Fri 20:30 ET
    res = run(root, cfg, now=retry, send=True, retry=True, post=ok_post(sent))
    assert res["status"] == "ALREADY_BRIEFED" and len(sent) == 1
    assert (root / livelog.REL).read_text() == before  # nothing written


def test_retry_run_briefs_after_a_delayed_first_run(root, cfg):
    sent = []
    late = mock_market(last=dt.date(2026, 11, 5))
    assert run(root, cfg, send=True, market=late, post=ok_post(sent))["status"] == "NO_DATA"
    retry = dt.datetime(2026, 11, 7, 0, 30, tzinfo=dt.UTC)
    res = run(root, cfg, now=retry, send=True, retry=True, post=ok_post(sent))
    assert res["status"] == "BRIEFED" and len(sent) == 1
    assert kinds(root).count("brief") == 1 and kinds(root).count("no_data") == 1


def test_a_briefed_day_ends_already_briefed_and_writes_no_no_data_line(root, cfg):
    sent = []
    run(root, cfg, send=True, post=ok_post(sent))
    before = (root / livelog.REL).read_bytes()
    sat = dt.datetime(2026, 11, 7, 22, 30, tzinfo=dt.UTC)  # Saturday: same latest bar
    for now in (NOW + dt.timedelta(hours=1), sat):  # manual send again, weekend send
        r = run(root, cfg, now=now, send=True, post=ok_post(sent))
        assert r == {"status": "ALREADY_BRIEFED", "date": "2026-11-06", "sent": False}
    assert len(sent) == 1 and (root / livelog.REL).read_bytes() == before
    assert kinds(root).count("no_data") == 0


def test_a_real_delay_is_no_data(root, cfg):
    late = mock_market(last=dt.date(2026, 11, 5))  # Friday's bar not there yet
    r = run(root, cfg, send=True, market=late, post=ok_post([]))
    assert r["status"] == "NO_DATA" and "2026-11-06" in r["reason"]
    assert kinds(root) == ["no_data"]


def test_yahoo_retries_429_and_5xx_with_exponential_wait_only(root):
    import urllib.error

    waits, calls = [], []

    def make(codes):
        def get(url, timeout=30.0):
            calls.append(url)
            if codes:
                code = codes.pop(0)
                raise urllib.error.HTTPError(url, code, "x", {}, None)
            return b"ok"

        return get

    assert D.get_with_retry("u", make([429, 503]), waits.append) == b"ok" and waits == [2, 4]
    with pytest.raises(urllib.error.HTTPError):
        D.get_with_retry("u", make([404]), waits.append)  # not retried
    waits.clear()
    with pytest.raises(urllib.error.HTTPError):
        D.get_with_retry("u", make([500, 502, 503, 504]), waits.append)
    assert waits == [2, 4, 8]  # three retries at most
    assert D.USER_AGENT.startswith("soxl-alert/")


def test_overlap_mismatch_stops_with_a_masked_error(root, cfg):
    ref = json.loads((root / D.REFERENCE).read_text())
    k = sorted(ref["close_raw"])[0]
    ref["close_raw"][k] *= 1.02
    (root / D.REFERENCE).write_text(json.dumps(ref))
    with pytest.raises(secrets.SafeError, match="differs from the development store"):
        run(root, cfg, send=True, post=ok_post([]))
    last = livelog.entries(root / livelog.REL)[-1]
    assert last["kind"] == "error" and all(v not in json.dumps(last) for v in ENV.values())


def test_outcomes_are_scored_once_and_the_report_waits_for_the_sample(root, cfg):
    log = root / livelog.REL
    d3 = dt.datetime(2026, 11, 3, 22, 30, tzinfo=dt.UTC)
    run(
        root,
        cfg,
        now=d3,
        send=True,
        market=mock_market(last=dt.date(2026, 11, 3)),
        post=ok_post([]),
    )
    run(root, cfg, send=True, post=ok_post([]))
    es = livelog.entries(log)
    outs = [e for e in es if e["kind"] == "outcome"]
    t8 = [e for e in es if e["kind"] == "outcome_t8"]
    assert [o["date"] for o in outs] == ["2026-11-03"] and outs[0]["t1"] == "2026-11-06"
    assert [o["date"] for o in t8] == ["2026-11-03"] and t8[0]["quintile"] in range(1, 6)
    assert t8[0]["y"] == int(abs(t8[0]["next_return"]) >= 0.05)
    run(root, cfg, send=True, post=ok_post([]))  # same day again: no re-score
    assert kinds(root).count("outcome") == 1 and kinds(root).count("outcome_t8") == 1
    assert livelog.verify(log) == len(livelog.entries(log))
    rep = livelog.report(log)
    assert rep["status"] == "판정 불가, 서술용" and rep["scored_days"] == 1
    assert rep["commentary_valid_share"] == 0.0 and rep["next_day_t8"]["scored_days"] == 1
    text = log.read_text().splitlines()
    text[0] = text[0].replace('"brief"', '"brief", "x": 1')
    log.write_text("\n".join(text) + "\n")
    with pytest.raises(livelog.LogBroken):
        livelog.verify(log)


# ----------------------------------------------------------------------------- recent 3 years
def live_inputs(root, cfg, market=None, as_of=dt.date(2026, 11, 6)):
    D.fetch(root, NOW, get=getter_for(market or mock_market()))
    frames, _ = D.load(root)
    from soxl_alert.live import quant

    with guard.live_session():
        ranks = quant.vol_ranks(cfg, frames, as_of)
    return frames, ranks


def hand_recent(soxl, ranks, edges, as_of, warmup=130, window=756):
    """An independent count: next close vs today's, the table edges, the last 756 known rows."""
    c = soxl["close"]
    ret = c.shift(-1) / c - 1
    df = pd.DataFrame({"ret": ret, "rank": ranks.reindex(c.index)})
    df["pos"] = np.arange(len(df))
    ok = df[(df.pos >= warmup) & df.ret.notna() & df["rank"].notna()]
    ok = ok[ok.index < pd.Timestamp(as_of)].iloc[-window:]
    q = np.searchsorted(edges, ok["rank"].to_numpy(), side="left") + 1
    qt = np.searchsorted(edges, ranks.loc[pd.Timestamp(as_of)], side="left") + 1
    sel = ok[q == qt]
    big = sel.ret.abs() >= 0.05
    return len(ok), len(sel), big.mean(), (sel.ret >= 0.05).mean(), (sel.ret <= -0.05).mean()


def test_recent_window_uses_the_fixed_edges_and_756_known_rows(root, cfg):
    frames, ranks = live_inputs(root, cfg)
    table = nextday.load(root)
    before = (root / nextday.TABLE).read_bytes()
    with guard.live_session():
        rc = nextday.recent(
            frames["soxl"], ranks, scenarios(root, cfg), NOW.date(), table["edges"], 130
        )
    assert (root / nextday.TABLE).read_bytes() == before  # the table is only read
    assert rc["window_rows"] == 756 and rc["window_complete"]
    assert rc["window_last"] == "2026-11-05"  # today has no next-day result yet
    sess = [d.date() for d in cal.sessions(dt.date(2023, 1, 1), dt.date(2026, 11, 5))]
    assert rc["window_first"] == str(sess[-756])
    assert rc["quintile"] == nextday.today(table, ranks.iloc[-1])["quintile"]
    n_win, n, ev, up, down = hand_recent(frames["soxl"], ranks, table["edges"], NOW.date())
    assert n_win == 756 and rc["rows"] == n and rc["insufficient"] == (n < 30)
    assert rc["event_rate_pct"] == round(100 * ev)
    assert (rc["up_rate_pct"], rc["down_rate_pct"]) == (round(100 * up), round(100 * down))
    # other edges give another answer: the fixed ones are the ones used
    other = nextday.recent(
        frames["soxl"], ranks, scenarios(root, cfg), NOW.date(), [0.2, 0.4, 0.6, 0.8], 130
    )
    assert other["rows"] != rc["rows"] or other["quintile"] != rc["quintile"]


def test_recent_window_is_short_when_history_is_short(root, cfg):
    frames, ranks = live_inputs(root, cfg, market=mock_market(n=700))
    with guard.live_session():
        rc = nextday.recent(
            frames["soxl"],
            ranks,
            scenarios(root, cfg),
            NOW.date(),
            nextday.load(root)["edges"],
            130,
        )
    # 700 bars: ranks from bar 272 on, today excluded -> 700 - 271 - 1 = 428 rows
    assert rc["window_rows"] == 428 and not rc["window_complete"]


def test_short_sample_is_marked_and_its_rates_stay_out_of_the_message_and_llm(root, cfg):
    frames, ranks = live_inputs(root, cfg)
    rare = ranks.copy()
    rare.iloc[:] = 0.05  # everything in Q1 ...
    rare.iloc[-12:] = 0.99  # ... except today and the eleven sessions before it (Q5)
    with guard.live_session():
        rc = nextday.recent(
            frames["soxl"], rare, scenarios(root, cfg), NOW.date(), nextday.load(root)["edges"], 130
        )
    assert rc["quintile"] == 5 and rc["rows"] == 11 and rc["insufficient"]
    nd = {
        "vol_rank": 0.99,
        "quintile": 5,
        "event_rate_pct": 42,
        "up_rate_pct": 23,
        "down_rate_pct": 19,
        "recent": rc,
    }
    alert = {"as_of": "2026-11-06", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    line = LB.message(alert, {}, nd, {"valid": False}).splitlines()[3]
    assert line == "다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 표본 부족 (11행)"
    f = LB.next_day_facts(nd)
    assert f["recent_rows"] == 11 and f["recent_sample_short"]
    assert not any(k.startswith("recent_") and k.endswith("_pct") for k in f)


def test_next_day_line_format():
    alert = {"as_of": "2026-11-06", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    base = {"vol_rank": 0.9, "quintile": 5, "event_rate_pct": 42, "up_rate_pct": 23}
    base["down_rate_pct"] = 19
    rc = {"rows": 87, "insufficient": False, "event_rate_pct": 56, "up_rate_pct": 34}
    rc["down_rate_pct"] = 22
    lines = LB.message(alert, {}, {**base, "recent": rc}, {"valid": False}).splitlines()
    assert lines[3] == (
        "다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 56% (최근 상승 34% / 하락 22%)"
    )
    none = LB.message(alert, {}, {**base, "recent": None}, {"valid": False}).splitlines()[3]
    assert none == "다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 계산 불가"


def test_guard_admits_only_the_listed_descriptive_statistic(root, cfg):
    from soxl_alert.alerting import tiers
    from soxl_alert.features.dataset import build_dataset
    from soxl_alert.models.baselines import LogReg
    from soxl_alert.optimize.calibration import Calibrator

    frames, ranks = live_inputs(root, cfg)
    soxl = frames["soxl"]
    assert guard.is_live(soxl) and guard.DESCRIPTIVE == {
        "recent_next_day_frequency",
        "t7_barrier_width",
    }
    X = pd.DataFrame({"a": [0.0, 1.0, 2.0, 3.0]})
    y = np.array([0, 1, 0, 1])
    with guard.live_session():
        guard.allow_descriptive("recent_next_day_frequency", soxl)
        rc = nextday.recent(
            soxl, ranks, scenarios(root, cfg), NOW.date(), nextday.load(root)["edges"], 130
        )
        assert rc["role"] == "descriptive"
        for name in ("threshold choice", "model fit", "calibration fit", "recent_frequency"):
            with pytest.raises(guard.LiveDataMisuse):
                guard.allow_descriptive(name, soxl)
        for call in (  # the training side is still closed in the same session
            lambda: LogReg(columns=("a",)).fit(X, y),
            lambda: Calibrator("platt").fit(np.array([0.1, 0.9]), np.array([0, 1])),
            lambda: tiers.threshold([0.1, 0.2, 0.3], 0.15),
            lambda: tiers.threshold(ranks.dropna().to_numpy(), 0.15),
            lambda: build_dataset(cfg),
        ):
            with pytest.raises(guard.LiveDataMisuse):
                call()
    with pytest.raises(guard.LiveDataMisuse):  # and outside it, for live-marked data
        tiers.threshold(guard.mark_live(pd.Series([0.1, 0.2, 0.3])), 0.15)


def test_fetch_asks_for_1200_sessions_and_t7_score_ignores_the_length(root, cfg):
    urls = []
    get = getter_for(mock_market())

    def spy(url, timeout=30.0):
        urls.append(url)
        return get(url, timeout)

    D.fetch(root, NOW, get=spy)
    start = dt.datetime.fromtimestamp(int(re.search(r"period1=(\d+)", urls[0]).group(1)), dt.UTC)
    sess = cal.sessions(dt.date(2019, 1, 1), NOW.date())
    assert start.date() == sess[-D.HISTORY_SESSIONS].date() and D.HISTORY_SESSIONS == 1200
    assert D.HISTORY_SESSIONS >= 756 + 1 + 272 + 130
    frames, _ = D.load(root)
    assert len(frames["soxl"]) == 1200
    from soxl_alert.live import quant

    short = {k: guard.mark_live(v.iloc[-800:].copy()) for k, v in frames.items()}
    with guard.live_session():
        a = quant.alert(root, cfg, frames, NOW.date())["horizons"]["3d"]
        b = quant.alert(root, cfg, short, NOW.date())["horizons"]["3d"]
    assert a["raw_score"] == pytest.approx(b["raw_score"], abs=1e-12) and a["status"] == b["status"]


def test_recent_values_never_move_the_stage_and_reach_json_and_live_log(root, cfg, monkeypatch):
    res = run(root, cfg)  # dry-run
    out = json.loads(Path(res["json"]).read_text())
    rc = out["next_day"]["recent"]
    assert out["next_day"]["recent_note"] == nextday.RECENT_NOTE and rc["window_rows"] == 756
    assert "최근 3년" in res["message"]
    fake = {**rc, "event_rate_pct": 99, "up_rate_pct": 99, "down_rate_pct": 0, "rows": 500}
    fake["insufficient"] = False
    with monkeypatch.context() as mp:
        mp.setattr(nextday, "recent", lambda *a, **k: fake)
        res2 = run(root, cfg)  # dry-run with absurd recent values
    out2 = json.loads(Path(res2["json"]).read_text())
    assert out2["final_stage"] == out["final_stage"]
    assert out2["horizons"]["3d"]["raw_score"] == out["horizons"]["3d"]["raw_score"]
    assert "최근 3년 99%" in res2["message"]
    run(root, cfg, send=True, post=ok_post([]))
    brief = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][0]
    assert brief["recent_rows"] == rc["rows"] and brief["recent_window_rows"] == 756
    assert brief["recent_event_rate_pct"] == rc["event_rate_pct"]
    assert brief["recent_up_rate_pct"] == rc["up_rate_pct"]
    assert brief["recent_down_rate_pct"] == rc["down_rate_pct"]
    assert brief["recent_sample_short"] == rc["insufficient"]


def test_llm_may_quote_recent_numbers_but_not_invent_or_forecast(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    nd = facts["next_day"]
    assert nd["recent_window_sessions"] == 756 and "recent_rows" in nd
    if not nd["recent_sample_short"]:
        ok = f"최근 3년 같은 구간 빈도는 {nd['recent_event_rate_pct']}%였다."
        assert DB.run(facts, env=ENV, generate=lambda p, n, env=None: reply(stage, ok))["valid"]
        made_up = nd["recent_event_rate_pct"] + 7
        bad_num = reply(stage, f"최근 3년 빈도는 {made_up}%였다.")
        r = DB.run(facts, env=ENV, generate=lambda p, n, env=None: bad_num)
        assert not r["valid"] and r["code"] == "rejected"
    bad_dir = reply(stage, "최근 빈도로 보면 내일은 하락할 것 같다.")
    r = DB.run(facts, env=ENV, generate=lambda p, n, env=None: bad_dir)
    assert not r["valid"] and "direction claim" in r["reason"]


# ----------------------------------------------------------------------------- record 27
FIRST_RUN = json.loads((ROOT / "tests/fixtures/live/gemini_first_run_2026-11-09.json").read_text())


def api_doc(text_parts, finish="STOP", thoughts=None, prompt=900, out=150):
    """A generateContent response document (field names from the Gemini API reference)."""
    usage = {"promptTokenCount": prompt, "candidatesTokenCount": out}
    if thoughts is not None:
        usage["thoughtsTokenCount"] = thoughts
    usage["totalTokenCount"] = prompt + out + (thoughts or 0)
    return {
        "candidates": [{"content": {"role": "model", "parts": text_parts}, "finishReason": finish}],
        "usageMetadata": usage,
    }


def first_run_doc(i):
    r = FIRST_RUN["replies"][i]
    u = r["usage"]
    doc = api_doc([{"text": r["reply"]}], r["usage"]["finish_reason"], None, u["prompt_tokens"])
    doc["usageMetadata"] = {
        "promptTokenCount": u["prompt_tokens"],
        "candidatesTokenCount": u["output_tokens"],
        "totalTokenCount": u["total_tokens"],
    }
    return doc


def scripted_gemini(docs, bodies):
    """gemini.generate over a fake transport answering ``docs`` in turn (last one repeats)."""
    import functools

    queue = list(docs)

    def post(url, body, headers, timeout):
        bodies.append(json.loads(body))
        doc = queue.pop(0) if len(queue) > 1 else queue[0]
        return json.dumps(doc(json.loads(body)) if callable(doc) else doc).encode()

    return functools.partial(gemini.generate, post=post)


def good_doc(body):
    import re as _re

    stage = _re.search(r'"stage": "([A-Z ]+)"', body["contents"][0]["parts"][0]["text"]).group(1)
    reply = json.dumps({"stage": stage, "opinion": "입력 숫자만 본다."}, ensure_ascii=False)
    return api_doc([{"text": reply}])


def test_request_sets_minimal_thinking_json_mime_and_2048_tokens():
    b = gemini.request_body("p", 2048, "gemini-3.6-flash")["generationConfig"]
    assert b["maxOutputTokens"] == 2048 and b["responseMimeType"] == "application/json"
    assert b["thinkingConfig"] == {"thinkingLevel": "MINIMAL"}
    assert gemini.DEFAULT_MODEL == "gemini-3.6-flash" and DB.MAX_OUTPUT_TOKENS == 2048
    for model, level in (
        ("gemini-3.5-flash-lite", "MINIMAL"),
        ("gemini-3-flash-preview", "MINIMAL"),
        ("gemini-3.8-flash", "LOW"),
        ("gemini-3.1-pro-preview", "LOW"),
    ):
        assert gemini.request_body("p", 10, model)["generationConfig"]["thinkingConfig"] == {
            "thinkingLevel": level
        }
    for model in ("gemini-2.5-flash", "gemini-2.5-pro", "some-new-model"):  # unknown: nothing sent
        assert "thinkingConfig" not in gemini.request_body("p", 10, model)["generationConfig"]
    assert DB.MAX_CALLS == 24 and DB.MAX_RULE_CALLS == 12


def test_first_run_replies_are_truncations_retried_with_a_doubled_limit(root, cfg):
    facts = facts_of(root, cfg)
    bodies = []
    docs = [first_run_doc(i) for i in range(4)]  # the four real replies, then the last repeats
    r = DB.run(facts, env=ENV, generate=scripted_gemini(docs, bodies))
    # every role is cut twice per ask (4 calls each): all four left out -> discarded as truncated
    assert not r["valid"] and r["code"] == "truncated" and r["truncated_calls"] == 16
    tech = [x for x in r["rounds"] if x["role"] == "technical"]
    assert [(x["attempt"], x["truncation_retry"], x["max_output_tokens"]) for x in tech] == [
        (1, 0, 2048),
        (1, 1, 4096),
        (2, 0, 2048),
        (2, 1, 4096),
    ]
    assert [x["reply"] for x in tech] == [f["reply"] for f in FIRST_RUN["replies"]]
    assert all(x["truncated"] and "MAX_TOKENS" in x["errors"][0] for x in tech)
    assert [b["generationConfig"]["maxOutputTokens"] for b in bodies[:4]] == [
        2048,
        4096,
        2048,
        4096,
    ]
    assert all(
        b["generationConfig"]["thinkingConfig"]["thinkingLevel"] == "MINIMAL" for b in bodies
    )
    assert tech[0]["usage"]["finish_reason"] == "MAX_TOKENS"
    assert tech[0]["usage"]["total_tokens"] == 1459


def test_a_truncated_reply_recovers_on_the_doubled_limit(root, cfg):
    facts = facts_of(root, cfg)
    bodies = []
    r = DB.run(facts, env=ENV, generate=scripted_gemini([first_run_doc(0), good_doc], bodies))
    assert r["valid"] and r["truncated_calls"] == 1 and r["calls"] == 7
    assert r["rounds"][0]["truncated"] and r["rounds"][1]["max_output_tokens"] == 4096


def test_thought_parts_are_dropped_and_thinking_tokens_recorded(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    reply = json.dumps({"stage": stage, "opinion": "입력 숫자만 본다."}, ensure_ascii=False)
    doc = api_doc(
        [
            {"text": '`: 5, `vol_rank`: 0.9722 ... {"stage": "HIGH ALERT"}', "thought": True},
            {"text": reply},
        ],
        thoughts=312,
    )
    text, usage = gemini.generate("p", 2048, ENV, post=lambda *a: json.dumps(doc).encode())
    assert text == reply and usage["thinking_tokens"] == 312
    assert usage["thought_parts_dropped"] == 1 and usage["finish_reason"] == "STOP"
    r = DB.run(facts, env=ENV, generate=scripted_gemini([doc], []))
    assert r["valid"] and r["rounds"][0]["usage"]["thinking_tokens"] == 312


def test_a_reply_in_a_json_code_block_is_accepted(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    block = "```json\n" + json.dumps({"stage": stage, "opinion": "입력만 본다."}) + "\n```"
    r = DB.run(facts, env=ENV, generate=scripted_gemini([api_doc([{"text": block}])], []))
    assert r["valid"] and r["calls"] == 6


# telegram
def http_error(code, description):
    import io
    import urllib.error

    body = json.dumps({"ok": False, "error_code": code, "description": description}).encode()
    return urllib.error.HTTPError(
        "https://api.telegram.org/bot" + ENV["TELEGRAM_BOT_TOKEN"] + "/sendMessage",
        code,
        "Forbidden" if code == 403 else "Bad Request",
        {},
        io.BytesIO(body),
    )


def failing_post(code, description):
    def post(url, body, headers, timeout):
        raise http_error(code, description)

    return post


@pytest.mark.parametrize(
    ("code", "description", "words"),
    [
        (403, "Forbidden: bot can't initiate conversation with a user", "Start"),
        (403, "Forbidden: bots can't send messages to bots", "봇 자신의 id"),
        (403, "Forbidden: bot was blocked by the user", "차단"),
        (400, "Bad Request: chat not found", "chat id"),
    ],
)
def test_telegram_http_errors_carry_the_description_and_a_korean_hint(code, description, words):
    with pytest.raises(telegram.TelegramError) as ei:
        telegram.send("x", env=ENV, post=failing_post(code, description))
    msg = str(ei.value)
    assert msg == f"Telegram HTTP {code}: {description}"
    h = telegram.hint_from_text(msg)
    assert h and words in h
    import io

    out = io.StringIO()
    assert LB.print_failure_hint(secrets.safe(ei.value, ENV), out) == h
    assert out.getvalue().startswith("::error title=텔레그램 전송 실패::")
    for v in ENV.values():
        assert v not in out.getvalue()


def test_telegram_description_is_masked_and_unknown_errors_get_no_hint():
    bad = f"Unauthorized: token {ENV['TELEGRAM_BOT_TOKEN']} chat {ENV['TELEGRAM_CHAT_ID']}"
    with pytest.raises(telegram.TelegramError) as ei:
        telegram.send("x", env=ENV, post=failing_post(401, bad))
    assert ENV["TELEGRAM_BOT_TOKEN"] not in str(ei.value)
    assert ENV["TELEGRAM_CHAT_ID"] not in str(ei.value)
    assert telegram.hint_from_text(str(ei.value)) is None


def test_a_failed_send_leaves_no_brief_line_so_a_rerun_sends(root, cfg):
    desc = "Forbidden: bot can't initiate conversation with a user"
    with pytest.raises(Exception) as ei:
        run(root, cfg, send=True, post=failing_post(403, desc))
    assert desc in str(ei.value) and LB.failure_hint(ei.value)
    assert kinds(root) == ["error"]
    assert desc in livelog.entries(root / livelog.REL)[0]["error"]
    sent = []
    res = run(root, cfg, send=True, post=ok_post(sent))
    assert res["sent"] and len(sent) == 1
    assert kinds(root).count("brief") == 1


# barrier width
def test_alert_line_shows_todays_t7_barrier_by_the_label_code(root, cfg):
    res = run(root, cfg, send=True, post=ok_post([]))
    out = json.loads(Path(res["json"]).read_text())
    b = out["t7_barrier"]
    frames, _ = D.load(root)
    c = frames["soxl"]["close"]
    sigma = np.log(c).diff().iloc[-20:].std(ddof=1)  # independent: 2 x sigma_20 x sqrt(3)
    assert b["up_pct"] == round(100 * 2 * sigma * np.sqrt(3), 1) == -b["down_pct"]
    assert b["label"] == "barrier_vol, 3, any" and b["role"] == "descriptive"
    stage = LB.STAGE_KO[out["final_stage"]]
    assert f"3일 내 큰 변동 경보: {stage} (기준 ±{round(b['up_pct'])}%)" in res["message"]
    brief = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][0]
    assert (brief["barrier_up_pct"], brief["barrier_down_pct"]) == (b["up_pct"], b["down_pct"])
    assert out["facts"]["quant"]["barrier_up_pct"] == b["up_pct"]


def test_barrier_never_moves_the_stage_and_asymmetric_barriers_read_plus_minus(
    root, cfg, monkeypatch
):
    from soxl_alert.live import quant

    res = run(root, cfg)
    out = json.loads(Path(res["json"]).read_text())
    monkeypatch.setattr(quant, "barrier", lambda *a, **k: {"up_pct": 31.2, "down_pct": -24.4})
    res2 = run(root, cfg)
    out2 = json.loads(Path(res2["json"]).read_text())
    assert out2["final_stage"] == out["final_stage"]
    assert out2["horizons"]["3d"]["raw_score"] == out["horizons"]["3d"]["raw_score"]
    assert "(기준 +31% / −24%)" in res2["message"]


def test_llm_may_quote_the_barrier_but_not_change_it(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    up = facts["quant"]["barrier_up_pct"]
    ok = reply(stage, f"오늘 3일 기준 폭은 ±{round(up)}%다.")
    assert DB.run(facts, env=ENV, generate=lambda p, n, env=None: ok)["valid"]
    bad = reply(stage, f"오늘 3일 기준 폭은 ±{round(up) + 13}%다.")
    assert not DB.run(facts, env=ENV, generate=lambda p, n, env=None: bad)["valid"]


def test_names_with_digits_are_not_numbers_but_bare_numbers_still_are(root, cfg):
    facts = facts_of(root, cfg)
    stage = facts["quant"]["stage"]
    ok = reply(stage, "T7 단계는 입력 그대로이고 MA20과 rv_20을 함께 본다.")
    assert DB.run(facts, env=ENV, generate=lambda p, n, env=None: ok)["valid"]
    bad = reply(stage, "T7 기준으로 7% 움직일 수 있다.")
    r = DB.run(facts, env=ENV, generate=lambda p, n, env=None: bad)
    assert not r["valid"] and "number 7" in r["reason"]


# ----------------------------------------------------------------------------- external scheduler
def gh_expr(expr: str, event: str, mode: str):
    """Evaluate the workflow's ${{ }} expression for an event and input (GitHub's && / || return
    an operand, as Python's and / or do; '' is falsy in both)."""
    body = expr.strip().removeprefix("${{").removesuffix("}}")
    body = body.replace("&&", " and ").replace("||", " or ").replace("!(", " not (")
    body = body.replace("github.event_name", "EVENT").replace("inputs.mode", "MODE")
    body = body.replace("steps.pre.outputs.ready", "'true'").replace("always()", "True")
    return eval(body, {"EVENT": event, "MODE": mode})  # noqa: S307 (fixed test expressions)


def test_workflow_modes_and_the_single_backup_schedule():
    import yaml

    wf = yaml.safe_load((ROOT / ".github/workflows/live-brief.yml").read_text())
    on = wf[True]
    assert on["schedule"] == [{"cron": "0 1 * * 2-6"}]  # 01:00 UTC Tue-Sat = 10:00 KST
    assert on["workflow_dispatch"]["inputs"]["mode"]["options"] == ["send", "dry-run", "retry"]
    assert wf["concurrency"] == {"group": "live-brief", "cancel-in-progress": False}
    steps = {s.get("name", s.get("uses")): s for s in wf["jobs"]["brief"]["steps"]}
    env = steps["Brief"]["env"]
    commit = next(v for k, v in steps.items() if k and k.startswith("Commit the live log"))["if"]
    cases = {  # (event, input) -> (MODE, RETRY, live log committed)
        ("workflow_dispatch", "send"): ("send", "", True),
        ("workflow_dispatch", "retry"): ("send", "--retry", True),
        ("workflow_dispatch", "dry-run"): ("dry-run", "", False),
        ("schedule", ""): ("send", "--retry", True),
    }
    for (event, mode), want in cases.items():
        got = (
            gh_expr(env["MODE"], event, mode),
            gh_expr(env["RETRY"], event, mode),
            bool(gh_expr("${{ " + commit + " }}", event, mode)),
        )
        assert got == want, (event, mode, got)
    assert "soxl-alert brief --$MODE $RETRY" in steps["Brief"]["run"]


def test_send_then_retry_then_backup_sends_once(root, cfg):
    sent = []
    res = run(root, cfg, send=True, post=ok_post(sent))
    assert res["status"] == "BRIEFED" and len(sent) == 1
    log = (root / livelog.REL).read_bytes()
    for now in (NOW + dt.timedelta(hours=1), NOW + dt.timedelta(hours=2, minutes=30)):
        r = run(root, cfg, now=now, send=True, retry=True, post=ok_post(sent))  # retry, backup
        assert r == {"status": "ALREADY_BRIEFED", "date": "2026-11-06", "sent": False}
    assert len(sent) == 1 and (root / livelog.REL).read_bytes() == log


def test_a_retry_that_replaced_a_cancelled_pending_send_still_sends_once(root, cfg):
    """Concurrency cancels a pending run when a newer one queues; the retry that takes the place
    of a cancelled send sends the day itself, and a later send does not send it again."""
    sent = []
    r = run(root, cfg, send=True, retry=True, post=ok_post(sent))
    assert r["status"] == "BRIEFED" and len(sent) == 1
    r2 = run(root, cfg, now=NOW + dt.timedelta(hours=1), send=True, post=ok_post(sent))
    assert r2["status"] == "ALREADY_BRIEFED" and len(sent) == 1
    assert kinds(root).count("brief") == 1


# ----------------------------------------------------------------------------- record 28
REJECTED_1109 = json.loads(
    (ROOT / "tests/fixtures/live/gemini_2026-11-09_quant_rejected.json").read_text()
)


def facts_v4_of_1109():
    """The 2026-11-09 LLM input converted to live-v4: no raw score or thresholds, periods as
    values, no year in key names (decision record 28)."""
    f = copy.deepcopy(REJECTED_1109["facts_live_v3"])
    q = f["quant"]
    for k in ("raw_score", "threshold_watch", "threshold_warning", "threshold_high_alert"):
        q.pop(k)
    for k in ("precision", "alert_rate", "recall"):
        q[f"backtest_{k}"] = q.pop(f"backtest_2024_2026_{k}")
    q["backtest_period"] = {"start_year": 2024, "end_year": 2026}
    f["next_day"]["history_period"] = {"start_year": 2010, "end_year": 2023}
    return f


def role_llm(answers):
    """Fake model answering by round: answers[key] is a list of opinions (the last repeats);
    keys technical / quant / regime / critic / rebuttal / summary."""
    import re as _re

    count = {}

    def gen(p, n, env=None):
        stage = _re.search(r'"stage": "([A-Z ]+)"', p).group(1)
        if "요약하라" in p:
            key = "summary"
        elif "반론하라" in p:
            key = "rebuttal"
        else:
            key = next(
                k
                for k, m in (
                    ("technical", "임무: E밴드"),
                    ("quant", "임무: 경보 단계"),
                    ("regime", "임무: SOXL 실현"),
                    ("critic", "임무: 다른 해석"),
                )
                if m in p
            )
        i = count.get(key, 0)
        count[key] = i + 1
        ans = answers.get(key, ["입력 숫자만 본다."])
        text = ans[min(i, len(ans) - 1)]
        if text.startswith("{"):
            return text, {"finish_reason": "STOP"}
        return json.dumps({"stage": stage, "opinion": text}, ensure_ascii=False), {}

    return gen


def originals(role):
    return [r["reply"] for r in REJECTED_1109["replies"] if r["role"] == role]


def test_llm_input_has_no_score_or_thresholds_and_periods_are_values(root, cfg):
    facts = facts_of(root, cfg)
    flat = json.dumps(facts)
    for gone in ("raw_score", "threshold_watch", "threshold_warning", "threshold_high_alert"):
        assert gone not in flat
    assert not re.search(r"_20\d\d", " ".join(facts["quant"]))  # no year inside a key name
    assert facts["quant"]["backtest_period"] == {"start_year": 2024, "end_year": 2026}
    assert {"backtest_precision", "backtest_alert_rate", "backtest_recall"} <= set(facts["quant"])
    assert facts["next_day"]["history_period"] == {"start_year": 2010, "end_year": 2023}
    assert facts["next_day"]["recent_window_sessions"] == 756
    assert DB.PROMPT_VERSION == "live-v4"
    assert (
        "오늘 단계 외의 단계 이름(WATCH, WARNING, HIGH ALERT, ABSTAIN 등)은 쓰지 않는다."
        in DB.RULES
    )
    res = run(root, cfg, send=True, post=ok_post([]))  # ... but the JSON and the log keep them
    out = json.loads(Path(res["json"]).read_text())
    assert out["horizons"]["3d"]["raw_score"] is not None and out["thresholds"]["watch"] > 0
    assert "raw_score" not in out["facts"].get("quant", {})
    brief = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][0]
    assert brief["t7_raw_score"] == out["horizons"]["3d"]["raw_score"]


def test_the_1109_quant_replies_drop_only_quant_and_the_rest_is_shown():
    facts = facts_v4_of_1109()
    stage = facts["quant"]["stage"]
    tech = originals("technical")[0]
    q1, q2 = originals("quant")
    assert DB.check_reply(json.loads(tech), facts, DB.allowed_numbers(facts)) == []
    # the first reply's only error was the year; with the period as a value it passes (its 0.002576
    # and 0.1005 pass only by the existing two-decimal tolerance: 0.00 and 0.10 are input values)
    assert DB.check_reply(json.loads(q1), facts, DB.allowed_numbers(facts)) == []
    assert "names another stage 'WATCH'" in DB.check_reply(
        json.loads(q2), facts, DB.allowed_numbers(facts)
    )
    gen = role_llm({"technical": [tech], "quant": [q2, q2]})  # WATCH twice -> quant left out
    c = DB.run(facts, env=ENV, generate=gen)
    assert c["valid"] and c["partial"] and set(c["excluded"]) == {"quant"}
    assert c["role_valid"] == {
        "technical": True,
        "quant": False,
        "regime": True,
        "critic": True,
        "rebuttal": True,
        "summary": True,
    }
    assert c["opinions"]["technical"] == json.loads(tech)["opinion"]
    alert = {"as_of": "2026-11-09", "horizons": {"3d": {"status": stage}}, "regime": None}
    lines = LB.message(alert, {}, None, c).splitlines()
    i = lines.index("AI 토론")
    assert lines[i + 1].startswith("- 기술: 종가는 56.2로")
    assert lines[i + 2] == "- 퀀트: 제외 (규칙 위반)"
    assert lines[i + 3].startswith("- 국면: ") and lines[i + 4].startswith("- 비판: ")
    assert lines[i + 5].startswith("- 비판 반박: ") and lines[i + 6].startswith("요약: ")
    for bad in ("WATCH", "0.002576", "0.1005"):  # nothing of a failed reply is shown
        assert bad not in "\n".join(lines)
    s = LB.commentary_summary(c)
    assert "유효 (일부 제외)" in s and "퀀트 제외(" in s and "기술 통과" in s


def test_fewer_than_two_passed_opinions_discards_everything():
    facts = facts_v4_of_1109()
    q2 = originals("quant")[1]  # names WATCH: fails for every role
    tech = originals("technical")
    gen = role_llm({"technical": tech, "quant": [q2], "regime": [q2]})
    gen2 = role_llm({"technical": tech, "quant": [q2], "regime": [q2], "critic": [q2]})
    two = DB.run(facts, env=ENV, generate=gen)
    assert two["valid"] and set(two["excluded"]) == {"quant", "regime"}  # 2 left: still shown
    one = DB.run(facts, env=ENV, generate=gen2)
    assert not one["valid"] and one["code"] == "rejected" and "fewer than 2" in one["reason"]
    assert one["opinions"] == {} and not any(one["role_valid"].values())
    alert = {"as_of": "2026-11-09", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    assert LB.message(alert, {}, None, one).splitlines()[-1] == (
        "없음 (LLM 출력의 단계·수치·표현이 규칙과 달라 버렸다)"
    )


def test_a_failed_summary_discards_everything_and_a_failed_rebuttal_only_itself():
    facts = facts_v4_of_1109()
    q2 = originals("quant")[1]
    no_sum = DB.run(facts, env=ENV, generate=role_llm({"summary": [q2]}))
    assert not no_sum["valid"] and no_sum["code"] == "rejected" and no_sum["summary"] is None
    no_reb = DB.run(facts, env=ENV, generate=role_llm({"rebuttal": [q2]}))
    assert no_reb["valid"] and no_reb["partial"] and set(no_reb["excluded"]) == {"rebuttal"}
    assert no_reb["role_valid"]["rebuttal"] is False and no_reb["rebuttal"] is None
    alert = {"as_of": "2026-11-09", "horizons": {"3d": {"status": "NORMAL"}}, "regime": None}
    assert "- 비판 반박: 제외 (규칙 위반)" in LB.message(alert, {}, None, no_reb)


def test_role_validity_reaches_the_live_log_and_the_report(root, cfg):
    stage_gen = role_llm({"quant": ["확률은 87.3%다."]})  # quant fails twice -> left out
    run(root, cfg, send=True, post=ok_post([]), use_llm=True, generate=stage_gen)
    brief = [e for e in livelog.entries(root / livelog.REL) if e["kind"] == "brief"][0]
    assert brief["commentary_valid"] and brief["commentary_roles"]["quant"] is False
    rep = livelog.report(root / livelog.REL)
    assert rep["commentary_role_valid_share"]["quant"] == 0.0
    assert rep["commentary_role_valid_share"]["technical"] == 1.0


def test_dry_run_on_a_briefed_day_runs_to_the_end_and_writes_nothing_to_the_log(root, cfg):
    sent = []
    run(root, cfg, send=True, post=ok_post(sent))
    before = (root / livelog.REL).read_bytes()
    later = NOW + dt.timedelta(hours=3)
    res = run(root, cfg, now=later, use_llm=True, generate=echo_llm)  # dry-run
    assert res["status"] == "BRIEFED" and res["mode"] == "dry-run" and not res["sent"]
    assert Path(res["json"]).parent == root / "live" / "dryrun"
    out = json.loads(Path(res["json"]).read_text())
    assert out["as_of"] == "2026-11-06" and out["commentary"]["valid"]
    assert "AI 토론" in res["message"] and "- 기술: " in res["message"]
    assert "해설 검증: 유효" in res["commentary_summary"]
    assert (root / livelog.REL).read_bytes() == before and len(sent) == 1
