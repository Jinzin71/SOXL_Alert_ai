# Phase 8 — 데이터 방화벽 계획 (제안, 미구현)

작성: 2026-11-06. **상태: 제안.**
- 이 문서는 구현이 아니다.
- 기존 보호장치(`research/periods.py`, `final/oos.py`, `data/store.py`)는 바꾸지 않았다.
- 구현 착수에는 사용자의 명시적 승인(결정 D11)이 필요하다.

관련 문서: `reports/phase8_research_proposal.md`, `reports/phase8_preregistration_draft.md`, `reports/phase7_final_audit.md` 3.2절·5.3절.

## 1. 현재 상태와 빈틈 (코드를 읽어 확인, 데이터는 읽지 않음)

| 현재 장치 | 동작 | 새 연구에서의 빈틈 |
|---|---|---|
| `seal_cutoff` | `research.oos_evaluated: true`면 `None`을 돌려준다. **모든 로더가 모든 행을 돌려준다** | 기존 OOS 구간(2024-01-02~)이 새 학습에 그대로 섞일 수 있다 |
| `FINAL_EVALUATION_TOKEN` | `research/periods.py`의 소스 상수 | 비밀이 아니라 약속이다. 누구나 import할 수 있다 |
| `sync-store` (기본 `--role oos`) | OOS 저장소에 최신 완전 막대를 덧붙인다 | 지금 실행하면 **2026-11-04 이후 막대가 OOS 저장소에 들어가고**, 봉인이 풀린 로더가 그대로 돌려준다. 신규 독립 평가 데이터가 개발 환경에 노출된다 |
| `final/oos.py` 이력 검사 | T7 등록 ID에 대해서만 lock·결과 이력을 본다 | 새 연구 ID에는 적용되지 않는다 |
| 등록 해시 | T7 등록 범위 | 새 연구의 계획서·기준은 대상이 아니다 |

### 1.1 즉시 적용할 절차 규칙 (구현 전까지)

1. **`sync-store`를 실행하지 않는다.** 실행이 필요하면 먼저 보고하고 승인을 받는다. 이유: 1절 셋째 줄.
2. 새 연구 코드를 쓰지 않는다. 학습·탐색도 하지 않는다(D12 승인 전).
3. `data/raw/` 아래 저장소에서 2026-11-04 이후 날짜의 행을 조회하지 않는다.
4. 이번 Phase 8 작업에서는 위 세 가지를 모두 지켰다. `sync-store`를 실행하지 않았고, 데이터 로더를 호출하지 않았다.

## 2. 보호장치 제안

각 항목에 목적, 설계, 구현 위치(제안), 검증 테스트를 적는다. 테스트 이름은 제안이다.

### G1. 기존 OOS 데이터 경로 기본 차단

- **목적:** 새 연구 코드가 2024-01-02 ~ 2026-11-03 구간의 **라벨·결과**를 기본으로 만들지 못하게 한다.
- **설계:**
  - 새 모듈 `research/study.py`의 `StudyContext(study_id)`가 모든 새 연구 로딩의 입구가 된다.
  - 연구 ID별 허용 구간 파일 `config/studies/<ID>.yaml`을 둔다.
    - 개발 행 범위
    - 입력 전용 범위(lookback용 가격 막대)
    - 평가 범위
  - 기본값은 옵션 A다. 개발 행은 결과 막대 < 2024-01-02, 기존 OOS 구간은 입력 전용, 평가 범위는 평가기만 사용.
  - D1-B 승인 시에는 `approved_unblock: {decision: D1-B, approved_utc, approver_note}`를 커밋해야만 개발 범위가 2026-11-03까지 늘어난다. 그 기록은 append-only 로그(G5)에 남는다.
- **기존 장치와의 관계:** `seal_cutoff`와 T7 경로는 그대로 둔다. 새 연구는 기존 로더를 직접 부르지 않고 `StudyContext`를 거친다(G9가 정적 검사로 강제).
- **테스트:**
  - `test_study_refuses_old_oos_labels_by_default`
  - `test_study_input_only_rows_have_no_labels`
  - `test_unblock_requires_committed_approval_record`

### G2. 개발 데이터와 평가 데이터의 분리 (물리 + 권한)

- **목적:** 개발 환경에서 평가 데이터를 읽을 수 없게 한다.
- **설계:**
  - 평가 저장소를 별도 경로 `data/raw/soxl_alert_store_eval_<ID>`에 둔다.
    - 개발 저장소·기존 OOS 저장소와 manifest를 공유하지 않는다.
    - `sync-store --role eval --study <ID>`로만 만든다.
    - 이 명령은 등록이 있고 사용자 승인 기록이 있을 때만 동작한다.
  - 평가 저장소가 생기기 전에, 기존 OOS 저장소는 마지막 완전 막대 2026-11-03에서 **동결**한다.
    - `sync-store --role oos`는 2026-11-03 이후 막대를 거부하도록 바꾼다.
    - 이것은 기존 장치의 동작 변경이므로 승인 대상이다. 기존 테스트가 깨지지 않는지 확인한다.
  - 권한 분리: 이 클라우드 환경은 사용자 하나, 프로세스 하나라서 OS 권한으로 완전히 막을 수 없다. 다음을 조합한다.
    - (a) 평가 저장소를 평가 실행 직전까지 만들지 않는 것(존재하지 않는 데이터는 읽을 수 없다)
    - (b) 로더가 평가 경로를 평가기 컨텍스트 밖에서 열면 예외를 내는 것
    - (c) 평가 저장소 파일을 평가 뒤 읽기 전용(chmod 0444)으로 두는 것
  - 진짜 물리 분리(별도 머신·계정)는 이 환경에서 불가능하다. 한계로 기록한다.
- **테스트:**
  - `test_eval_store_not_creatable_without_registration`
  - `test_oos_store_refuses_bars_after_2026_11_03`
  - `test_loader_refuses_eval_path_outside_evaluator`

### G3. 평가기 전용 권한 (단방향 실행)

- **목적:** 평가 데이터를 여는 경로를 평가기 한 곳으로 줄인다.
- **설계:**
  - 소스 상수 토큰 대신, 등록 ID와 승인 문구에서 유도한 값을 쓴다. 예: HMAC(문구, 등록 ID). 문구는 발급 때 한 번만 화면에 나오고, 등록에는 SHA-256만 남는다(T7 방식).
  - 평가 저장소 로더는 그 값을 등록의 해시와 대조한 뒤에만 연다.
  - 평가기는 데이터를 연 뒤 결과 파일만 쓰고, 예측·점수 배열은 결과에 필요한 요약 외에 남기지 않는다.
- **한계:** 같은 프로세스에서 코드를 고치면 우회할 수 있다. G4의 코드 해시와 G5의 기록이 이를 드러낸다.
- **테스트:**
  - `test_eval_loader_rejects_source_constant_token`
  - `test_eval_loader_rejects_wrong_phrase`
  - `test_phrase_not_stored_in_plaintext`

### G4. 실험 ID와 데이터·계획 해시 검증

- **목적:** 평가 실행 시점의 계획, 기준, 코드, 데이터가 등록과 같음을 보장한다.
- **설계:** 등록이 다음을 해시한다.
  - 사전 등록 확정판
  - 성공 기준·표본 규칙 설정
  - 모델 카드와 예측 지문
  - 패키지 코드 전체, 설정, 의존성 잠금, 환경
  - 개발 저장소 manifest
  - 평가 저장소 봉인 manifest
  - 중복 점검 결과(제안서 4.5절)
  
  평가기는 하나라도 다르면 데이터를 열기 전에 거부한다.
- **추가 확인:** 기존 T7 파일들(`experiments/oos/*`, T7 카드, `docs/oos_protocol.md` 1~9절의 등록 해시 `8996860f…`판)이 바뀌지 않았는지도 평가 전 점검에 넣는다.
- **테스트:**
  - `test_eval_refused_when_plan_hash_differs`
  - `test_eval_refused_when_criteria_changed_after_registration`
  - `test_eval_refused_when_t7_records_modified`
  - `test_overlap_check_runs_before_any_data_load`

### G5. 평가 실행 이력의 append-only 기록

- **목적:** 접근·실행·승인을 지울 수 없게 남긴다.
- **설계:**
  - `experiments/<ID>/access_log.jsonl`에 한 줄씩 덧붙인다. 담는 내용:
    - 시각, 행위
    - 연구 ID, 등록 해시
    - 직전 줄의 SHA-256(해시 사슬)
  - 대상 행위: 저장소 봉인, 계수기 호출, 승인 발급, lock, 평가 시작·종료, 방화벽 해제
  - 각 줄은 바로 커밋한다.
  - 평가기는 사슬이 끊겼거나 줄이 지워졌으면(git 이력과 대조) 거부한다.
- **테스트:**
  - `test_access_log_chain_detects_edit`
  - `test_access_log_detects_deleted_line_via_git_history`
  - `test_every_counter_call_is_logged`

### G6. 봉인된 표본 계수기

- **목적:** 평가 데이터를 열람하지 않고 "충분한 표본인가"만 확인한다.
- **설계:**
  - `soxl-alert study-sample-gate --study <ID>`가 하는 일:
    - 평가 저장소에서 라벨만 계산한다.
    - 등록된 확인 시점(504행, 이후 63행마다)인지 달력으로 검사한다.
    - **충족 / 미충족 한 비트**만 출력하고 G5에 기록한다.
  - 다음은 출력하지 않는다: 사건 수, 날짜, 가격, 점수. 모델을 불러오지도 않는다.
  - 확인 시점이 아니면 거부한다.
- **테스트:**
  - `test_sample_gate_outputs_only_boolean`
  - `test_sample_gate_refuses_off_schedule`
  - `test_sample_gate_does_not_load_model`

### G7. 평가 후 결과 변경 방지

- **목적:** 결과 파일과 lock을 고치거나 지우지 못하게 한다(되돌림을 탐지한다).
- **설계:**
  - 결과·lock은 커밋 1회만 허용한다.
  - 테스트와 사전 커밋 훅이 다음을 확인한다.
    - `experiments/<ID>/result.json`과 `LOCK`의 git 이력이 커밋 1개인지
    - 현재 blob이 그 커밋과 같은지
  - 결과 생성 직후 결과 SHA-256을 G5 로그에도 남긴다.
  - T7 결과에도 같은 검사를 테스트로 추가한다. 읽기만 하고 변경은 없다.
- **테스트:**
  - `test_result_file_has_single_commit_and_unchanged_blob`
  - `test_t7_records_unchanged` (T7 결과 `92f3a176…`, LOCK, 카드, 등록)

### G8. 승인 없는 재평가 차단 잠금

- **목적:** 같은 연구 ID의 두 번째 평가, 재등록, 승인 재발급을 막는다.
- **설계:**
  - T7의 이력 검사를 연구 ID별로 일반화한다.
    - lock이나 결과가 이력에 있으면 그 ID는 영구 종료다.
    - 다시 하려면 새 ID와 새 독립 데이터(이 평가 창 이후)가 필요하다.
  - 설정 플래그를 되돌려도 이력 검사가 거부한다.
- **테스트:**
  - `test_second_evaluation_refused_by_history`
  - `test_reregistration_refused_after_lock`
  - `test_flag_reset_does_not_reopen`

### G9. 우회 시도 검증 테스트와 정적 검사

- **목적:** 위 장치들을 우회하는 경로가 생기면 테스트가 깨지게 한다.
- **설계:**
  - 새 연구 패키지(`soxl_alert/study*`)에서 다음을 하면 실패하는 정적 검사(AST 또는 import 검사)를 둔다.
    - `load_source`, `build_dataset`, `FINAL_EVALUATION_TOKEN`, 평가 저장소 경로를 `StudyContext` 밖에서 직접 쓰는 것
  - 결함 주입 테스트: 장치를 하나씩 끄는 패치를 적용했을 때 해당 테스트가 실패하는지 확인한다(Phase 2의 결함 주입 방식).
  - 합성 데이터와 임시 git 저장소에서만 평가기를 시험한다. 실제 평가 데이터는 쓰지 않는다(T7 `test_oos_guards.py` 방식).
- **테스트:**
  - `test_study_package_has_no_direct_loader_calls`
  - `test_fault_injection_each_guard_is_load_bearing`

### G10. 기존 보호장치 보존 확인

- **목적:** 방화벽 구현이 T7 보호장치를 약하게 만들지 않게 한다.
- **설계:**
  - 기존 테스트(`test_oos_guards.py`, `test_oos_pinned.py`, `test_two_stores.py`, `test_periods_splits.py`)를 수정하지 않는다. 모두 그대로 통과해야 한다.
  - G2의 OOS 저장소 동결처럼 기존 동작을 바꾸는 항목은 따로 승인받는다. 변경 전후의 테스트 결과를 함께 보고한다.

## 3. 구현 순서 (제안, 각 단계 승인 필요)

| 단계 | 내용 | 선행 조건 |
|---|---|---|
| 0 | 1.1절 절차 규칙 유지 | 지금부터 |
| 1 | G10 기준 테스트 고정, G7의 `test_t7_records_unchanged` 추가 | D11 승인 |
| 2 | G2 OOS 저장소 동결(2026-11-03), G1 `StudyContext`와 연구 ID 설정 | 1 완료. 동결은 기존 동작 변경이므로 별도 확인 |
| 3 | G5 접근 기록, G9 정적 검사 | 2 |
| 4 | G3·G4·G8 평가기 일반화(합성 데이터로만 시험) | 3 |
| 5 | G6 표본 계수기 | 4 |
| 6 | 방화벽 감사 보고서(결함 주입 결과 포함) | 5 |
| — | 개발(학습·탐색) 착수 | 6 완료 뒤 D12 승인 |

## 4. 한계 (구현하더라도 남는 것)

- 같은 사용자가 같은 환경에서 코드와 기록을 모두 고칠 수 있다. 의도적 관리자 우회(원격 이력 강제 덮어쓰기, 평가기 직접 수정)는 코드로 막을 수 없다. 해시, 추가 전용 기록, 원격 이력이 **탐지** 수단이다.
- 계수기의 한 비트, 평가 시점 선택 자체도 작은 정보 노출이다. 시점을 미리 정하고 기록하는 방식으로 줄인다.
- 상류(`SOXL_Alert`)가 과거 막대를 다시 받아 바꾸는 일은 이 저장소가 통제할 수 없다. 봉인 manifest로 탐지만 한다.
