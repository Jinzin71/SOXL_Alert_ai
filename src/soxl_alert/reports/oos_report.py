"""Final-OOS report, generated ONLY from committed records (no evaluation is re-run):
experiments/oos/result.json, registration.json, LOCK and the git history of those files."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path


def _commits(root: Path, rel: str) -> list[str]:
    r = subprocess.run(
        ["git", "log", "--format=%H %cI %s", "--", rel], cwd=root, capture_output=True, text=True
    )
    return [line for line in r.stdout.splitlines() if line]


def _f(x, nd=4):
    if x is None:
        return "n/a"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


def _ci(d, nd=4):
    return f"{_f(d['lo'], nd)} ~ {_f(d['hi'], nd)}"


def to_markdown(root: Path) -> str:
    d = root / "experiments" / "oos"
    r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    reg = json.loads((d / "registration.json").read_text(encoding="utf-8"))
    lock = json.loads((d / "LOCK").read_text(encoding="utf-8"))
    per = reg["oos_period"]
    m, n, rv = r["probability"]["model"], r["probability"]["naive"], r["probability"]["rule_vol"]
    b = r["bootstrap"]
    a, ah, al = r["alerts"]["model"], r["alerts"]["volrank_high"], r["alerts"]["volrank_low"]
    vs = r["versus_baselines"]
    base = r["rows"]["base_rate"]
    rec = {"withhold adoption": "HOLD (등록 규칙: FAIL → 채택 보류)"}.get(
        r["operational_recommendation"], r["operational_recommendation"]
    )
    o = [
        "# 최종 OOS 평가 결과 (사전 등록 1회 실행)",
        "",
        "이 보고서는 커밋된 기록(`experiments/oos/result.json`, `registration.json`, `LOCK`, 그 git 이력)에서만 "
        "만든다. 평가를 다시 실행하지 않는다(`soxl-alert oos-report`).",
        "",
        "## A. 실행 정보",
        "",
        "| 항목 | 값 |",
        "|---|---|",
        f"| 등록 ID | `{r['registration_id']}` |",
        f"| 승인 문구 발급 | 성공 ({reg['approval']['issued_utc']}, SHA-256 `{reg['approval']['phrase_sha256'][:16]}…`) |",
        f"| 평가 실행 | 1회 (lock 시작 {lock['started_utc']}, 종료 {r['finished_utc']}) |",
        f"| OOS 기간 | {r['oos_start']} ~ {r['oos_end']} (평가 종료일 {per['last_label_row']}, 마지막 완전 막대 {per['last_complete_bar']}) |",
        f"| 관측일 / 이벤트 / 기저율 | {r['rows']['days']} / {r['rows']['events']} / {_f(base)} (ABSTAIN {r['rows']['abstain_days']}) |",
        f"| 개발 저장소 | `{per['development_store']['source_commit'][:12]}`, manifest `{per['development_store']['manifest_sha256'][:16]}…` |",
        f"| OOS 저장소 | `{per['oos_store']['source_commit'][:12]}`, manifest `{per['oos_store']['manifest_sha256'][:16]}…` |",
        f"| 모델 | `{r['model_id']}` |",
        "",
        "커밋 연결(시간순):",
        "",
    ]
    for label, rel in (
        ("registration.json 이력", "experiments/oos/registration.json"),
        ("lock", "experiments/oos/LOCK"),
        ("결과", "experiments/oos/result.json"),
    ):
        for c in reversed(_commits(root, rel)):
            o.append(f"- {label}: `{c[:12]}` {c[41:]}")
    flag = subprocess.run(
        ["git", "log", "--format=%H %cI %s", "--grep", "oos_evaluated = true"],
        cwd=root,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    o += [f"- 평가 완료 표시: `{c[:12]}` {c[41:]}" for c in flag]
    crit = r["criteria"]
    o += [
        "",
        "## B. 전체 판정",
        "",
        f"**{r['final_verdict']}**",
        "",
        "| 등록 기준 | 결과 |",
        "|---|---|",
    ]
    names = {
        "1_pr_auc_vs_naive": "1. PR-AUC > naive (90% 구간 하한 > 0, Holm p < 0.05)",
        "2_brier_skill_and_ece": "2. Brier skill > 0 그리고 ECE ≤ 0.05",
        "3_precision_ge_1_5_base": "3. 15% 경보율에서 precision ≥ 1.5 × 기저율",
        "4_lift_gt_1_2024": "4. 2024 PR-AUC lift > 1",
        "4_lift_gt_1_2025": "4. 2025 PR-AUC lift > 1",
    }
    o += [f"| {names.get(k, k)} | {v} |" for k, v in crit.items()]
    y = r["by_year"]
    o += [
        "",
        "## C. 통계 결과",
        "",
        "| 지표 | T7 | naive | rule_vol |",
        "|---|---:|---:|---:|",
        f"| PR-AUC | {_f(m['pr_auc'])} | {_f(n['pr_auc'])} | {_f(rv['pr_auc'])} |",
        f"| ROC-AUC | {_f(m['roc_auc'])} | {_f(n['roc_auc'])} | {_f(rv['roc_auc'])} |",
        f"| Brier | {_f(m['brier'])} | {_f(n['brier'])} | {_f(rv['brier'])} |",
        f"| Brier skill (naive 대비) | {_f(m['brier_skill_vs_naive'])} | 0 | {_f(rv['brier_skill_vs_naive'])} |",
        f"| ECE | {_f(m['ece'])} | {_f(n['ece'])} | {_f(rv['ece'])} |",
        f"| 보정 기울기 / 절편 | {_f(m['slope'], 2)} / {_f(m['intercept'], 2)} | | |",
        "",
        f"- PR-AUC 기저율 대비 배수: {_f(r['pr_auc_lift'], 2)}",
        f"- PR-AUC 차이(T7 − naive) 90% 블록 부트스트랩 구간: {_ci(b['diff']['model-naive'])}, "
        f"P(차이 ≤ 0) = {_f(b['diff']['model-naive']['p_le_0'])}, Holm 보정 p = {_f(r['holm_p_vs_naive'])} "
        "(재표본 2,000회라 0은 1/2,000 미만을 뜻함)",
        f"- Brier skill 90% 구간: {_ci(b['brier_skill']['model'])}",
        f"- PR-AUC 차이(T7 − rule_vol, 사전 등록): {_ci(vs['rule_vol_pr_auc_diff'])}",
        "",
        "15% 목표 경보율(기준 분포에서 고정한 임계값, OOS에서 재조정 없음):",
        "",
        "| 점수 | 지위 | 실현 경보율 | 경보일 | precision (90% 구간) | 기저율 대비 | recall |",
        "|---|---|---:|---:|---|---:|---:|",
    ]
    for name, x, st in (
        ("T7", a, "후보"),
        ("고변동 순위", ah, "사전 등록 기준선"),
        ("저변동 순위", al, "**사후 민감도**"),
    ):
        o.append(
            f"| {name} | {st} | {_f(x['realized_rate'], 3)} | {x['alert_days']} | "
            f"{_f(x['precision'], 3)} ({_ci(x['precision_ci90'], 3)}) | "
            f"{_f(x['precision'] / base, 2)} | {_f(x['recall'], 3)} |"
        )
    o += [
        "",
        f"- T7 − 고변동 순위(사전 등록) precision 차이 90% 구간: {_ci(vs['volrank_high_precision_diff'], 3)}",
        f"- T7 − 저변동 순위(**사후 민감도**, 판정에 쓰지 않음) precision 차이 90% 구간: "
        f"{_ci(vs['volrank_low_precision_diff_posthoc'], 3)}",
        f"- T7 단계별 precision: HIGH ALERT {_f(a['tier_precision']['HIGH ALERT'], 3)} "
        f"({a['tier_days']['HIGH ALERT']}일), WARNING {_f(a['tier_precision']['WARNING'], 3)} "
        f"({a['tier_days']['WARNING']}일), WATCH {_f(a['tier_precision']['WATCH'], 3)} ({a['tier_days']['WATCH']}일)",
        f"- 경보 묶음(서술용): {a['episodes']['episodes']}개, 묶음 precision {_f(a['episodes']['episode_precision'], 3)}, "
        f"사건 묶음 {a['episodes']['clusters']}개 중 {_f(a['episodes']['cluster_recall'], 3)} 포착",
        "",
        "| 연도 | 관측일 | 이벤트 | 기저율 | PR-AUC | lift | 경보일 | precision | 표본 판정 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    samp = r["sample"]
    for yr, v in y.items():
        st = samp["full_years"].get(yr) or (
            samp["partial_year"].get(yr, "") + " (부분 연도, 서술만)"
        )
        o.append(
            f"| {yr} | {v['days']} | {v['events']} | {_f(v['base_rate'], 3)} | {_f(v['pr_auc'], 3)} | "
            f"{_f(v['lift'], 2)} | {v['alert_days']} | {_f(v['precision'], 3)} | {st} |"
        )
    o += [
        "",
        f"- 전체 이벤트 {r['rows']['events']}건: 표본 판정 {samp['overall']} (기준 50건). "
        f"표본 부족 여부: {samp['insufficient']}.",
        "",
        "| 국면 | 관측일 | 이벤트 | 기저율 | PR-AUC | lift | 경보일 | precision |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for grp in ("by_vol", "by_trend"):
        for g, v in r[grp].items():
            o.append(
                f"| {g} | {v['days']} | {v['events']} | {_f(v['base_rate'], 3)} | {_f(v['pr_auc'], 3)} | "
                f"{_f(v['lift'], 2)} | {v['alert_days']} | {_f(v['precision'], 3)} |"
            )
    o += [
        "",
        "## D. 운영 추천 (통계 판정과 별개)",
        "",
        f"**{rec}**",
        "",
        f"- operational_approval: `{r['operational_approval']}`",
        f"- 전향적 검증: {r['prospective_validation']}",
        "",
        "## E. 한계",
        "",
        "- OOS는 2024-01-02~2026-10-29 **단일 과거 시장 경로**에 대한 평가다.",
        "- 모델은 방향 예측 모델이 아니라 **방향 없는 대형 변동 경보** 모델이다.",
        "- OOS 결과(통과 여부와 관계없이)는 실시간 운영 승인이 아니다.",
        "- 전향적 검증(`docs/prospective_protocol.md`)이 별도로 필요하며, 시작도 별도 승인 대상이다.",
        f"- 결과 파일 고지: {r['disclaimer']}",
        "",
    ]
    return "\n".join(o)


def write(root: Path, reports_dir: Path) -> Path:
    p = reports_dir / "oos_final_report.md"
    p.write_text(to_markdown(root), encoding="utf-8")
    return p
