import datetime as dt
import json

from market_risk import collect, fetch, history, judge


def test_judge_levels():
    calm = {
        "hy_change_bp": -18,
        "hy_level": 3.71,
        "vix": 17.39,
        "vx2": 20.41,
        "spx": 7301,
        "ma50": 6980,
        "spx_chg_pct": 1.46,
    }
    assert judge.judge(calm)["level"] == "완화"
    stress = {
        "hy_change_bp": 35,
        "hy_level": 4.8,
        "vix": 30,
        "vx2": 26,
        "spx": 6500,
        "ma50": 6900,
        "spx_chg_pct": -2.5,
    }
    assert judge.judge(stress)["level"] == "위험"
    assert judge.judge({**calm, "vx2": None})["level"] == "보류"


def test_parse_fred_skips_dots():
    raw = b"observation_date,BAMLH0A0HYM2,BAMLH0A3HYC\n2026-12-16,3.89,13.70\n2026-12-17,.,13.54\n"
    out = fetch.parse_fred(raw)
    assert out["BAMLH0A0HYM2"] == [(dt.date(2026, 12, 16), 3.89)]
    assert out["BAMLH0A3HYC"][-1] == (dt.date(2026, 12, 17), 13.54)


def test_parse_vx_monthly_only_and_second_month():
    raw = (
        b"Product,Symbol,Expiration Date,Price\nVX,VX51/Z6,2026-12-23,19.6035\n"
        b"VX,VX/F7,2027-01-20,19.6035\nVX,VX/G7,2027-02-17,20.4094\nVXM,VXM/F7,2027-01-20,1\n"
    )
    curve = fetch.parse_vx(raw)
    assert [c[0] for c in curve] == ["VX/F7", "VX/G7"]
    assert fetch.second_month(curve, dt.date(2026, 12, 18))[0] == "VX/G7"
    assert collect.vx_label("VX/G7", dt.date(2026, 12, 19)) == ("27년 2월물", "2월물")


def test_parse_yahoo():
    payload = json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {"gmtoffset": -18000},
                        "timestamp": [1797978600, 1798065000],
                        "indicators": {"quote": [{"close": [1.0, None]}]},
                    }
                ]
            }
        }
    )
    assert len(fetch.parse_yahoo(payload.encode())) == 1


def test_vol_stats_after_inversion():
    rows = [("a", 23.6, 22.9), ("b", 20.9, 21.3), ("c", 17.4, 20.4)]
    s = collect.vol_stats(rows)
    assert s["title"] == "VIX 역전 해소 2거래일째" and s["inversion_days"] == 0


def test_seed_history_counts():
    h = history.load(history.SEED.parent / "missing.json")
    assert history.counts(h) == {"완화": 2, "주의": 8, "경계": 8, "위험": 6, "보류": 2}
