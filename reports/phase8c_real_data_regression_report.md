# Phase 8C — 실데이터 회귀 시험 12개 확인 (F 선행 조건 1)

- **승인:** 사용자 결정 2026-11-09(결정 기록 21절), D12 조건부 승인의 선행 조건 (1)
- **범위:** 개발 저장소(`data/raw/soxl_alert_store`, 원천 `eb9fce2`, 고정)와 봉인 경계(2024-01-02 이전 행) 안에서만 실행한다.
- **하지 않는 것:**
  - OOS 행이 필요한 시험의 실행
  - 실패한 시험이나 기대값의 수정
  - 데이터 생성, 네트워크 접근

## 1. 실행 전 정리: 12개 시험, 읽는 데이터, 기대값의 출처

이 표는 시험을 돌리기 전에 작성해 커밋했다.

**현재 설정의 문제:** 저장소 설정은 `research.oos_evaluated: true`다. T7 평가 뒤라 로더 봉인이 풀려 있다는 뜻이다. 이 상태로 돌리면 대부분의 시험이 OOS 저장소의 2024-01-02 이후 행까지 메모리로 읽는다(결정 기록 4절의 정정과 같은 일).

**그래서 아래 "봉인 실행" 환경에서만 돌린다.**
- 격리 사본을 만든다.
  - 개발 저장소, 그 manifest, 사용자 원본 파일 2개만 복사한다.
  - OOS 저장소와 그 manifest는 복사하지 않는다.
- 사본의 설정만 `research.oos_evaluated: false`로 둔다. 로더가 2024-01-02 이후 행을 돌려주지 않는 T7 평가 전 상태다.
  - 저장소의 설정 파일은 바꾸지 않는다.
  - 이 값을 거꾸로 바꾸는 것은 봉인을 다시 거는 일이다. 봉인 해제가 아니다.
- 시험 코드와 기대값은 그대로 둔다. 4개 시험은 이 설정값을 스스로 읽어 기대값을 고른다.

| # | 시험 | 읽는 데이터 | 봉인 실행에서 읽는 행 | 기대값의 출처 | 실행 여부 |
|---|---|---|---|---|---|
| 1 | `test_dataset::test_deterministic` | 개발 저장소 SOXL·VIX 등(`build_dataset`) | 2023-12-29까지 | 자기 일관성(두 번 만든 결과의 해시가 같음) | 실행 |
| 2 | `test_dataset::test_no_availability_violations` | 같음 | 같음 | 불변 조건(결정 시각 뒤에 들어온 입력 없음) | 실행 |
| 3 | `test_dataset::test_development_rows_never_touch_oos` | 같음 | 같음 | 불변 조건(개발 행과 라벨 끝 날짜 < `final_oos_start`) | 실행 |
| 4 | `test_dataset::test_market_features_complete_in_development` | 같음 | 같음 | 불변 조건(개발 행의 시장 Feature에 결측 없음) | 실행 |
| 5 | `test_alert_engine::test_development_date_end_to_end_and_csv_input_agree` | 같음 + T7 카드(`models/registry/T7-F6-…`) | 2023-12-14까지 | 상태 값의 허용 집합, CSV 입력과 저장소 입력의 결과 일치 | 실행 |
| 6 | `test_alert_engine::test_sealed_and_missing_inputs` | 같음 | 2023-12-12까지 | 봉인 날짜 거부(OOSSealed), 토요일 거부, 오래된 입력 ABSTAIN | 실행 |
| 7 | `test_oos_guards::test_default_loading_is_sealed_on_the_real_store` | 개발 저장소 | 2023-12-29까지(시험이 스스로 봉인) | 설정값 `final_oos_start` = 2024-01-02, 로더 봉인 | 실행 |
| 8 | `test_phase5::test_nested_outer_step_reproduces_phase3_on_real_data` | `build_dataset`, `reports/phase3_baselines.json` | 2023-12-29까지 | 커밋된 Phase 3 결과의 연도별 PR-AUC(오차 1e-9) | 실행 |
| 9 | `test_phase6::test_reference_distribution_precedes_outer_year_and_ignores_outer_data` | `build_dataset`, `experiments/phase5/P5-20261104T124536Z-*/search/T7.json` | 2023-12-29까지 | 커밋된 Phase 5 실행의 재현 차이 ≤ 1e-9, 기준 분포의 날짜 순서 | 실행 |
| 10 | `test_store::test_synced_soxl_store_is_clean` | 개발 저장소 SOXL 전체 | **2010-03-11~2026-11-03 전체** | 시험에 적힌 첫 날짜 2010-03-11, 검증 오류 없음 | **실행하지 않음** |
| 11 | `test_validation::test_user_soxl_file_is_clean` | `data/raw/soxl_daily_user_2026-09-18.csv` | 2023-12-29까지 | 시험에 적힌 행 수(봉인 시 3,476행, 마지막 2023-12-29), 첫 날짜, 수정주가 비율 | 실행 |
| 12 | `test_validation::test_user_file_agrees_with_alpha_vantage_on_recent_sessions` | 사용자 파일 + `data/raw/alphavantage_soxl_daily_2026-09-20.csv` | **2026년 행** | 겹치는 100세션 종가 차이 < 1e-6 | **실행하지 않음** |

**실행하지 않는 2개의 사유**
- **#10:** `load_store_market`은 봉인을 적용하지 않는 저수준 로더다. 개발 저장소 파일에 들어 있는 2024-01-02~2026-11-03 행까지 모두 읽는다. 이 기간은 OOS 기간이다.
- **#12:** 비교 구간(2026년)이 OOS 기간 안에 있다. 시험의 `skipif`도 봉인 상태에서는 이 시험을 건너뛴다.

## 2. 결과

**실행 환경 (2026-11-09)**
- 격리 사본: 커밋 `40a81af`를 복제했다.
- 복사한 데이터:
  - 개발 저장소: manifest SHA-256 `07aaa2bc…`, 커밋된 값과 같음
  - `soxl_daily_user_2026-09-18.csv`
  - `alphavantage_soxl_daily_2026-09-20.csv`
- OOS 저장소와 그 manifest는 사본에 없다.
- 사본 설정의 `oos_evaluated`는 false다. 실행 전에 `seal_cutoff` = 2024-01-02를 확인했다.
- 패키지 루트가 사본을 가리키는지 확인했다.
- Python 3.13.18, pytest 9.2.0
- 네트워크 접근 없음, 데이터 생성 없음, 실제 저장소 파일은 읽기 복사만 했다.

| # | 시험 | 결과 |
|---|---|---|
| 1 | `test_dataset::test_deterministic` | **통과** |
| 2 | `test_dataset::test_no_availability_violations` | **통과** |
| 3 | `test_dataset::test_development_rows_never_touch_oos` | **통과** |
| 4 | `test_dataset::test_market_features_complete_in_development` | **통과** |
| 5 | `test_alert_engine::test_development_date_end_to_end_and_csv_input_agree` | **통과** |
| 6 | `test_alert_engine::test_sealed_and_missing_inputs` | **통과** |
| 7 | `test_oos_guards::test_default_loading_is_sealed_on_the_real_store` | **통과** |
| 8 | `test_phase5::test_nested_outer_step_reproduces_phase3_on_real_data` | **통과** |
| 9 | `test_phase6::test_reference_distribution_precedes_outer_year_and_ignores_outer_data` | **통과** |
| 10 | `test_store::test_synced_soxl_store_is_clean` | **실행하지 않음**: OOS 기간 행을 읽는 시험(1절) |
| 11 | `test_validation::test_user_soxl_file_is_clean` | **통과** (봉인 분기: 3,476행, 마지막 2023-12-29) |
| 12 | `test_validation::test_user_file_agrees_with_alpha_vantage_on_recent_sessions` | **실행하지 않음**: 비교 구간이 OOS 기간(1절) |

**요약: 실행 10개 모두 통과, 실패 0, 실행하지 않음 2.** 전체 10개 실행에 9.7초가 걸렸다.

## 3. 해석과 한계

- **확인된 것:**
  - 개발 구간(2023-12-29까지)에서 다음이 지금 코드로 다시 성립한다.
    - 데이터셋의 결정성, 정보 시점, 개발·OOS 분리, 결측 없음
    - 경보 엔진의 개발 날짜 동작과 봉인 거부
    - 로더의 기본 봉인
    - Phase 3·Phase 5 결과의 재현(오차 1e-9 이내)
    - 사용자 원본 파일의 무결성
  - Phase 8C의 방화벽(`07bc2a8`)과 E 동결(`5410baf`) 뒤에도 기존 실데이터 동작이 그대로라는 뜻이다.
- **확인되지 않은 것 (2개):**
  - **#10:** 개발 저장소 전체(2024~2026 행 포함)의 검증 오류 없음.
  - **#12:** 사용자 파일과 Alpha Vantage 사이의 2026년 종가 일치.
  - 둘 다 OOS 기간 행을 읽어야 해서 이번 범위 밖이다. 확인하려면 OOS 기간 행을 읽는 것에 대한 사용자 결정이 필요하다.
- **봉인 해제 상태와의 차이:** 이번 실행은 봉인 상태다. 저장소 설정(`oos_evaluated: true`) 그대로 돌리면 #1~#6, #8, #9, #11이 OOS 저장소의 행까지 읽고, #11의 기대값도 달라진다(4,157행, 2026-09-18). 그 상태는 확인하지 않았다.
- 실패가 없었으므로 원인 진단은 필요 없었다.
