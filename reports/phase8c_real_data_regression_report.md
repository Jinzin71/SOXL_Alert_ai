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

(실행 뒤 기록)
