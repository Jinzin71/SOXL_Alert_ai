# Phase 8C — 데이터 방화벽 구현 감사 (승인 D)

작성: 2026-11-05 (UTC).
- 구현 커밋: `07bc2a8`
- 근거:
  - 사용자 결정 D: `reports/phase8c_decision_record.md`, 커밋 `358c805`
  - 설계: `reports/phase8_data_firewall_plan.md`

**이 감사 보고서는 무엇을 승인하지 않는다.**
- 이 작업으로 데이터 수집, 평가 저장소 생성, 개발 착수, 평가, 계수기 호출, 승인 문구 발급 가운데 일어난 것은 없다.
- E(기존 OOS 저장소 동결)는 보류 상태이며 구현하지 않았다.

## 1. 구현 요약

| 계획 | 구현 위치 | 동작 | 시험 (`tests/test_study_firewall.py`) |
|---|---|---|---|
| G1 기존 OOS 라벨 기본 차단 | `study/context.py` `StudyContext` | ① 개발 행은 라벨 결과 막대가 허용 상한 이하인 것만 둔다. 상한은 옵션 A면 2023-12-29, D1-B 해제면 2026-11-03<br>② 해제에는 세 조건이 모두 필요하다: 커밋된 승인 B, 연구 설정의 `approved_unblock`, 접근 기록의 해제 항목<br>③ 2026-11-04 이후 행이 들어오면 무조건 거부<br>④ 개발 데이터 로딩은 승인 F가 있어야만 가능 | `test_development_rows_block_old_oos_labels_by_default`, `test_unblock_needs_committed_approval_b_and_a_log_entry`, `test_unblock_cannot_reach_new_data`, `test_development_loading_needs_approval_f_before_any_data_is_read` |
| G2 개발·평가 데이터 분리 | `data/store.py` `role_paths`, `sync_eval_store` | ① 평가 저장소 경로는 `data/raw/soxl_alert_store_eval_<ID>`, manifest는 `data/store_manifest_eval_<ID>.json`<br>② 만들 수 있는 조건: 승인 H와 커밋된 등록이 모두 있을 때만<br>③ 파일은 복사하고 해시만 기록하며, 행을 해석하지 않는다<br>④ `sync_store`는 평가 역할을 거부한다 | `test_eval_store_collection_needs_approval_h_and_committed_registration`, `test_dev_and_oos_roles_are_unchanged_and_sync_store_refuses_eval_roles` |
| G3 평가기 전용 접근 | `study/access.py`, `data/store.py` `_guard` | ① 저장소의 manifest와 모든 파일은 열기 전에 접근 검사를 거친다<br>② 평가 저장소는 그 연구의 평가기나 표본 계수기 안에서만 열린다<br>③ T7 토큰(소스 상수)은 쓰지 않는다. 승인 문구는 SHA-256만 저장한다 | `test_eval_store_is_sealed_outside_the_evaluator` |
| G4 계획·코드·데이터 해시 | `study/evaluator.py` `material`, `preflight` | ① 등록 시 해시하는 것: 패키지 코드 전체, 등록 파일, 연구 설정, 환경<br>② 평가 직전에 하나라도 다르면 거부<br>③ T7 기록의 해시와 판정 필드도 함께 확인 | `test_evaluation_refused_when_material_or_t7_changes` |
| G5 추가 전용 접근 기록 | `study/access_log.py` | ① 각 줄이 이전 줄의 SHA-256을 가진다(해시 사슬)<br>② 커밋된 판이 모두 현재 파일의 앞부분인지 확인해, 줄 수정과 삭제를 탐지한다 | `test_access_log_detects_edits_and_removed_committed_lines` |
| G6 봉인 표본 계수기 | `study/gate.py` | ① 등록된 확인 시점에서만, 그 시점의 승인 I가 있을 때만, 시점당 1회<br>② 결과는 "충족 여부" 한 비트만 돌려주고 기록한다. 사건 수는 남기지 않는다 | `test_sample_gate_answers_one_bit_once_per_approved_checkpoint` |
| G7 결과 변경 방지 | `study/integrity.py` `single_commit_unchanged`, `t7_problems` | ① 결과 파일의 커밋이 1개이고 내용이 같은지 검사<br>② T7 기록 4개 파일의 해시와 판정 필드를 검사 | 평가기 시험, `test_s2_configuration_approvals_and_t7_records` |
| G8 재평가 차단 | `study/evaluator.py` `ended` | ① lock이나 결과가 파일 또는 git 이력에 있으면 그 연구 ID는 끝난다<br>② 등록이 이미 있으면 재등록을 거부한다. 변경하려면 새 연구 ID가 필요하다 | 평가기 시험(lock·결과를 지운 뒤에도 거부) |
| G9 정적 검사·결함 주입 | 시험 | ① 연구 패키지에서 다음 사용을 금지한다:<br>&nbsp;&nbsp;· T7 토큰, `final_oos_rows`, `read_csv`<br>&nbsp;&nbsp;· `context.py` 밖의 로더 호출<br>&nbsp;&nbsp;· 허용된 파일 밖의 `granted` 호출, 평가 저장소 경로 문자열<br>② 검사를 끄면 금지된 호출이 통과하는지 확인(결함 주입) | `test_study_package_has_no_direct_data_paths`, `test_guards_are_load_bearing` |
| G10 기존 보호장치 보존 | — | ① T7 경로(`research/periods.py`, `final/oos.py`)는 수정하지 않았다<br>② 기존 시험은 한 줄도 바꾸지 않았다<br>③ `store.py`의 dev/oos 역할 동작은 같다 | 2절 |
| 승인 C (날짜 규칙) | `study/dates.py` `evaluation_window` | 등록 커밋 시각의 미국 동부 날짜 다음 5거래일이 embargo이고, 그다음 거래일이 첫 평가 행이다 | `test_evaluation_window_follows_the_registration_commit_date_in_new_york` (밤 시간대 날짜 전환, 추수감사절 포함) |
| 승인 B (해제 기록) | `config/studies/S2.yaml`, `experiments/S2/access_log.jsonl` | D1-B, 라벨 결과 막대 ≤ 2026-11-03, 개발 전용, T7 불변 | `test_s2_configuration_approvals_and_t7_records` |

`experiments/S2/approvals.json`의 상태는 다음과 같다.
- 승인: A, B, C, D
- 보류: E
- 기록 없음: F~L

따라서 방화벽 코드는 지금 다음을 **모두 거부한다**: 개발 로딩(F), 등록(G), 평가 저장소 생성(H), 계수기(I), 문구 발급·평가(J). 시험이 이를 확인한다.

## 2. 시험 결과

| 시험 | 환경 | 결과 |
|---|---|---|
| 새 방화벽 시험 16개 | 격리 사본(원본 데이터·저장소 manifest 없음) | **16 passed** |
| 전체 시험 | 같은 격리 사본 | **210 passed, 19 skipped** |
| 린트 | `ruff check src tests`, `ruff format --check src tests` | 통과 |

**격리 사본 만드는 법**
- 대상: 커밋된 저장소를 복제하고, 작업 트리의 변경 파일을 덧붙인다.
- 그 사본에서 두 저장소 manifest를 지운다. `data/raw`에는 `.gitkeep` 말고 파일이 없음을 확인한다.
- 패키지 루트가 사본을 가리키는지 확인한다.
- 스크립트: scratchpad의 `iso_test.sh`

**건너뛴 19개**
- 이전부터 건너뛰던 MTS 진단 7개
- 실데이터 시험 12개. 데이터가 없어서 건너뛰었다:
  - `test_alert_engine` 2
  - `test_dataset` 4
  - `test_oos_guards` 1
  - `test_phase5` 1
  - `test_phase6` 1
  - `test_store` 1
  - `test_validation` 2

**결론**
- 그 외 기존 시험 194개는 수정 없이 모두 통과했다.
- 실데이터 시험 12개를 실제 저장소에서 다시 돌릴지는 **사용자 결정 사항**이다. 결정 기록 4절 참조.
- 그래서 D(e)의 "기존 시험 모두 통과" 가운데 **실데이터 부분은 미확인**으로 남긴다.

## 3. 계획과 다르게 하거나 하지 않은 것

| 계획 항목 | 처리 | 이유 |
|---|---|---|
| G2 기존 OOS 저장소 동결 | **안 함** | E 보류. "`sync-store` 실행 금지" 절차 규칙 유지 |
| G2 평가 후 저장소 읽기 전용(chmod 0444) | 안 함 | 평가 저장소가 아직 없다. J 단계에서 평가기에 넣을지 결정 필요 |
| G3 HMAC 유도 키 | SHA-256 일치 확인 + 접근 컨텍스트로 대체 | 같은 프로세스 안에서는 HMAC도 같은 수준의 보호다. 소스 상수 토큰을 쓰지 않는 것이 목적이었다 |
| G7 사전 커밋 훅 | 안 함 (시험·평가 전 검사만) | 훅은 사용자 환경 설정을 바꾼다. 필요하면 별도 승인 |
| 연구 ID | `S2`로 정함 | 방화벽 설정에 ID가 필요하다. 등록 ID(`S2-REG-…`)는 G 때 생긴다 |

## 4. 남는 위험 (구현해도 막을 수 없는 것)

1. **같은 프로세스 우회.**
   - Python에서 `soxl_alert.study.access.granted`를 직접 부르면 평가 저장소를 열 수 있다.
   - 정적 검사는 연구 패키지 안만 본다. 노트북이나 임시 스크립트는 보지 않는다.
   - 접근 기록과 등록 해시가 **탐지** 수단이다.
2. **파일 직접 읽기.** `pandas.read_csv`로 평가 저장소 파일을 직접 열면 막지 못한다. 대응은 평가 저장소를 평가 직전까지 만들지 않는 것이다(H 승인 시점).
3. **사람이 보는 시장.** 방화벽과 무관하다. 승인 C의 등록 기준 시작으로 줄였다.
4. **기존 OOS 저장소 갱신.** E가 보류라서 `sync-store --role oos`는 아직 2026-11-04 이후 막대를 받을 수 있다.
   - 그렇게 들어온 막대는 `StudyContext`가 거부한다.
   - 하지만 기존 로더(T7 경로)에서는 보인다.
   - 그래서 `sync-store` 실행 금지 규칙을 유지한다.
5. **상류 과거 수정.** 탐지만 가능하다.

## 5. 기존 연구 무결성

- T7 기록 4개 파일(결과, LOCK, 등록, 카드)의 SHA-256과 결과 판정 필드가 연구 설정의 참조값과 같다. 시험이 확인한다.
- 판정 FAIL / HOLD / NOT_GRANTED, 등록 ID `REG-4bb43ef43d6d4636`이 그대로다.
- `research/periods.py`, `final/oos.py`, `config/default.yaml`, 두 프로토콜은 변경하지 않았다.
