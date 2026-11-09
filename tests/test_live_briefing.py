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
    assert "3일 내 큰 변동 경보: " in msg and "다음 거래일 ±5% 이상: 과거 같은 변동성 구간 " in msg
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
        nd = nextday.today(nextday.load(root), quant.vol_rank(cfg, frames, dt.date(2026, 11, 6)))
    facts["next_day"] = {
        k: nd[k] for k in ("vol_rank", "quintile", "event_rate_pct", "up_rate_pct", "down_rate_pct")
    }
    return facts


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
    for b in bad:
        r = DB.run(facts, env=ENV, generate=lambda p, n, env=None, b=b: b)
        assert not r["valid"] and r["code"] == "rejected"
        assert len(r["rounds"]) == 2 and [x["attempt"] for x in r["rounds"]] == [1, 2]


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
    assert r["valid"] and r["calls"] == 7 and DB.MAX_CALLS == 12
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


def test_no_new_bar_sends_nothing_and_logs_no_data(root, cfg):
    sent = []
    run(root, cfg, send=True, post=ok_post(sent))
    sat = dt.datetime(2026, 11, 7, 22, 30, tzinfo=dt.UTC)  # Saturday: same latest bar
    assert run(root, cfg, now=sat, send=True, post=ok_post(sent))["status"] == "NO_DATA"
    assert len(sent) == 1 and kinds(root).count("no_data") == 1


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
