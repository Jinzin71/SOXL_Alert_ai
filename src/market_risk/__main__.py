"""CLI: python -m market_risk {collect,render,send,message}.

Daily flow: collect -> (Claude writes narrative.json) -> render -> send.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from market_risk import collect, render, telegram
from market_risk import history as hist_mod

NARRATIVE_KEYS = (
    "headline",
    "subline",
    "credit_note",
    "scenario_title",
    "scenario_line1",
    "scenario_line2",
    "news_sources",
    "history_note",
    "day_note",
)


def _json(p) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="market_risk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--out", required=True)
    r = sub.add_parser("render")
    r.add_argument("--snapshot", required=True)
    r.add_argument("--narrative", required=True)
    r.add_argument("--history", required=True)
    r.add_argument("--out", required=True)
    s = sub.add_parser("send")
    s.add_argument("--out", required=True)
    s.add_argument("--caption", default="")
    sub.add_parser("gamma")
    m = sub.add_parser("message")
    m.add_argument("text")
    a = ap.parse_args(argv)

    if a.cmd == "collect":
        snap = collect.build()
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        print(
            json.dumps(
                {
                    "session": snap["session"],
                    "oas_date": snap["oas_date"],
                    "judgment": snap["judgment"],
                    "metrics": snap["metrics"],
                    "vol_stats": snap["vol_stats"],
                },
                ensure_ascii=False,
                indent=1,
            )
        )
    elif a.cmd == "render":
        snap, narr = _json(a.snapshot), _json(a.narrative)
        missing = [k for k in NARRATIVE_KEYS if k not in narr]
        if missing:
            print(f"narrative missing keys: {missing}", file=sys.stderr)
            return 2
        level = narr.get("level") or snap["judgment"]["level"]
        snap["judgment"]["level"] = level
        hist_path = Path(a.history)
        hist = hist_mod.load(hist_path)
        hist_mod.record(hist, dt.date.fromisoformat(snap["report_date"]), level, narr["day_note"])
        g = snap.get("gamma") or {}
        if g.get("flip"):
            hist.setdefault("gamma", {})[snap["session"]] = g["flip"]
        # S&P 500 closes of the panel's sessions with the flip recorded for each (None if none)
        snap["gamma_series"] = [(d, p, hist.get("gamma", {}).get(d)) for d, p, _ in snap["spx_ma"]]
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        render.daily(snap, narr, out / "daily.png")
        render.history(hist, snap["report_date"], out / "history.png", narr["history_note"])
        hist_mod.save(hist_path, hist)
        print(f"rendered {out / 'daily.png'} {out / 'history.png'}; level {level}")
    elif a.cmd == "send":
        out = Path(a.out)
        telegram.send_photo(out / "daily.png", a.caption)
        telegram.send_photo(out / "history.png")
        print("sent")
    elif a.cmd == "gamma":
        from market_risk import fetch, gamma

        chain = gamma.parse_chain(fetch.http_get(gamma.CHAIN, timeout=120))
        today = dt.datetime.now(collect.KST).date()
        f = gamma.flip(chain, today)
        print(
            json.dumps(
                {
                    "spot": chain["spot"],
                    "asof": chain["asof"],
                    "flip": f,
                    "contracts": len(chain["options"]),
                },
                ensure_ascii=False,
            )
        )
    elif a.cmd == "message":
        telegram.send_message(a.text)
        print("sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
