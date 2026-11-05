DRAFT — FOR INDEPENDENT RE-AUDIT. 실행 승인 아님.

# P8C-SIM 계승표 — v2.1 → v2.2 → v2.3

작성: 2026-11-05 (UTC).
- 출처:
  - `experiments/phase8c/sim_plan_v2_1.json` (키: `uncertainty_methods`, `primary_selection_rule`, `admissibility_rule`, `stages`, `seeds` 등을 직접 확인)
  - `experiments/phase8c/sim_plan_v2_2.json`
  - `experiments/phase8c/sim_plan_v2_3.json`

**규칙**
- 계승 상태는 RETAINED / MODIFIED / DROPPED / NEW로 적는다.
- 이 표에 없는 v2.1·v2.2 요소는 v2.3에서 효력이 없다.
- v2.2 열의 "누락"은 v2.2가 v2.1을 대체하면서 승계 조항 없이 빠뜨린 것이다(감사 V22-1). 의도된 폐기가 아니었다.

## 1. 주 지표와 생성 설계

| 요소 | v2.1 | v2.2 | v2.3 | v2.3 위치 |
|---|---|---|---|---|
| 주 지표 ΔB, 방향 | 정의 | RETAINED | **RETAINED** | `primary_metric` |
| 합성 데이터 전용 | 명시 | RETAINED | **RETAINED** + C16 격리 검사 | `data` |
| AR(1) P01~P08 | 정의 | RETAINED | **RETAINED** | `processes.ar1_family` |
| 국면 전환 P09·P10, 전이 규칙 | 정의(가정) | RETAINED + 보완 3가지 | **RETAINED** (U14) | `processes.regime_switching` |
| 모델의 국면 관측(격자 몬테카를로) | 정의 | 요약만 남음 | **RETAINED** (문구 복원) | `regime_switching.model_information` |
| 민감도 X01~X08 | 없음 | NEW (제안) | **MODIFIED**: X06 셀 정의, X06 귀무 없음 | `sensitivity_processes_report_only`, K10 |
| a 맞춤 | 200,000행, 0.0005 | 모집단 K3, K4 | **RETAINED** (+ 맞춤 대상 과정 16개 명시) | `processes.a_calibration` |
| 반복 배치 | 200/1500/5/2016/3 | RETAINED | **MODIFIED**: 개발 라벨 행 1..1497, 간격 라벨 미사용 명시 | `replicate_layout` |
| 모델 G(s), 정보 구조 | 정의 | RETAINED | **RETAINED** | `models` |
| 왜곡 형태 F1~F4 | 정의 | RETAINED | **RETAINED** | `models.distortion_families` |

## 2. 참값과 맞춤

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| 참 ΔB 정의 | 라벨 기반, 200,000행, 창 분할 | 라오-블랙웰. 창 분할 문구 누락 | **MODIFIED**: 라오-블랙웰 유지, 창 분할 복원, 오라클 σ-대수 표기 | `truth.definition` |
| π·g 입력 금지 | 없음 | 없음 | **NEW** | `truth.input_prohibition`, V7, C16 |
| 정밀도 K1, K3 | 없음 | NEW | **RETAINED** | K1, K3 |
| 맞춤 허용 오차 | 2e-5 | K2 (SE 연동) | **RETAINED** + K15 연결 | K2, K15 |
| 정밀도-크기 연결 | 없음 | 없음 | **NEW** | K15 |
| 검증 V1~V5 | 없음 | NEW | **RETAINED** + V6·V7 NEW | `truth.verification_tests_to_write_with_the_code` |
| 효과 격자 | {0.0004, 0.0005, 0.001, 0.002, 0.004} | H1 4개 + 경계 U3 | **MODIFIED**: 격자 4개, m ∉ 격자이면 경계 추가 맞춤 | `cells.effect_grid` |
| D0, D3 | 정의 | RETAINED | **RETAINED** (D3의 naive는 U12 정의) | `degradation_scenarios` |
| D1·D2 맞춤 | 창 평균 (길이별) | RETAINED, NEW-2로 문제 제기 | **MODIFIED**: U20 선택 (길이별 / 고정 시작점) | U20, K13 |

## 3. 불확실성 방법 (v2.1 `uncertainty_methods`)

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| 후보 목록·고정 순서 | 10개 + DM_NW40 제안 | 이름만 K9에 있음, 정의 누락 | **MODIFIED**: 11개, 정의 포함해 K9 확인 | `uncertainty_methods.candidates_fixed_order` |
| 계열 구분(HAC / 부트스트랩) | 암묵 | 누락 | **RETAINED** (명시) | `families` |
| HAC: Newey–West Bartlett LRV | 정의 | 누락 | **RETAINED** | `definitions.HAC.long_run_variance` |
| HAC 자동 라그 ⌊4(n/100)^{2/9}⌋ | 정의 | 누락 | **RETAINED** | `definitions.HAC.lag` |
| HLN 보정 h = 3, t 분포 n − 1 자유도 | 정의 | 누락 | **RETAINED** (식 명시, 근사 한계 기록) | `definitions.HAC` |
| HAC 단측·양측 구간 | 정의 | 누락 | **RETAINED** | `definitions.HAC.bounds` |
| MBB: 고정 길이 이동 블록 | 정의 | 누락 | **MODIFIED** (명확화: 비순환, 시작점 범위, 절단) | `definitions.MBB` |
| SB: 기하 블록 평균 L | 정의 | 누락 | **MODIFIED** (명확화: 순환, 시작점 균등) | `definitions.SB` |
| 분위수 구간 (α, 1−α, α/2) | 정의 | 누락 | **MODIFIED** (type 7 명시) | `definitions.MBB.quantile` |
| 부트스트랩 반복 S 999 / C 2,000 | 정의 | K6 | **RETAINED** (V 2,000 추가는 v2.2) | K6 |
| 부트스트랩 난수 | 없음 | 없음 | **NEW** | `seeds.bootstrap` |
| 비교 가능성 규칙 | 정의 | 누락 | **RETAINED** | `uncertainty_methods.comparability` |
| 비유한·퇴화 입력 처리 | 일부(FAILED) | K8 | **MODIFIED** (생성 실패, 퇴화 입력 명시) | `nonfinite_d`, `degenerate_input` |

## 4. 선택 규칙 (v2.1 `primary_selection_rule`)

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| 주 방법 = 허용 방법 중 U9 집계 검정력 최대 | 정의 | 누락 | **RETAINED** | `primary_selection_rule.steps` 1~3 |
| 크기 보정 검정력 순위 | 없음 | U17 필드만(정의 없음) | **NEW** (정의: 경계 셀의 (1−α) 분위수 보정, 순위 전용) | `primary_selection_rule.size_adjusted_power` |
| 동률 처리 | "통합 몬테카를로 SE 미만이면 동률, 고정 순서" | 누락 | **MODIFIED** (식 명시) | `primary_selection_rule.tie` |
| 민감도 방법 | 다른 계열 최선 → 같은 계열 차선 → 없음 | 누락 | **RETAINED** | step 4 |
| 허용 방법 없음 → NO_METHOD, 완화 금지 | 정의 | RETAINED(문장) | **RETAINED** | step 5 |
| 실패 반복 FAILED, 재추출·제외 금지 | 정의 | K8 | **RETAINED** + INCONCLUSIVE_SAMPLE | K8 |
| 선택 기록 불변 | 정의 | RETAINED | **RETAINED** | `primary_selection_rule.immutability` |

## 5. 크기 기준

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| 셀별 기준 | 단계 S: Bonferroni CP 하한 > α + τ면 탈락 | 공통 식: 점 추정 ≤ α + τ + 셀별 여유 | **RETAINED** (v2.2 셀별 식) | `size_criterion.per_cell` |
| 통합 기준 | 단계 S: 통합 크기 ≤ α + τ | 모든 귀무 + NULL_REGION 통합 | **MODIFIED**: R1/R2/R3 중 선택, 통합은 경계 셀만. 전체 통합(R4)은 **DROPPED** | `size_criterion.rules` |
| 통합 여유 | 없음 | 없음 | **NEW** (선택) | `size_criterion.pooled_margin` |
| 셀 역할 | 없음 | NULL_REGION | **MODIFIED** → SIZE_BOUNDARY / SIZE_INTERIOR / POWER / SCENARIO / REPORT_ONLY / EXCLUDED_A_PRIORI | `cell_roles` |
| H0_boundary | D0, 형태 × 정보 | D0 (NULL_REGION과 중복) | **MODIFIED** (D0~D2 경계 집합 하나로, 중복 제거) | `cell_roles.boundary_cells_m_positive` |
| 단계별 대상 셀 | S와 C 다름 | S(H0만)와 C·V 다름 | **MODIFIED**: Z_L을 S·C·V 동일하게 | `cells.null_set_Z_L` |
| γ의 의미 | "0.05 가족 수준" | "오탈락 가족 확률" | **MODIFIED** (셀별 조건에 한정, 통합 부분 명시) | `size_criterion.meaning_of_gamma` |
| 단계 C 실패 → NO_METHOD | 미정 | 정의 | **RETAINED** | `size_criterion.confirmation_failure` |
| 같은 정보 무왜곡 귀무 제외 | 정의 | 정의 | **RETAINED** (EXCLUDED_A_PRIORI) | `cell_roles.excluded_a_priori` |

## 6. 단계와 기록

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| S(선택)·C(확인) 분리 | 정의 | RETAINED | **RETAINED** | `stages` |
| 단계 C 거부 조건 | 정의 (`refuses_to_run_if`) | 누락 | **RETAINED** (복원·확장) | `stages.C_confirmation.refuses_to_run_if` |
| V 단계 | 없음 | NEW | **RETAINED** + 거부 조건 NEW | `stages.V_verification` |
| setup 기록 단계 | 없음 | 없음 | **NEW** | `stages.setup` |
| 시드 파생(반복) | 정의 | RETAINED | **RETAINED** | `seeds.replicate` |
| setup 문제 ID, 부트스트랩 시드, 해시 대상 바이트, 파일럿 공간 | 없음 | 없음 | **NEW** | `seeds` |
| 길이 선택 | 점 추정, 같은 반복 보고 | U16 (A/B/A+B) | **MODIFIED**: B 수준·방법, V 여유, V 실패 상태 | `length_selection`, U16 |
| 최종 선택 우선순위 | 5단계 | 6단계 | **MODIFIED** (7단계) | `final_selection_priority` |

## 7. 판정·종료·보고

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| 형식 (a)/(b) 정의 | v2·초안에 의존 | NEW (문서 안) | **RETAINED** + U4b 하위 상태 NEW | `decision_formats` |
| 상태값 | 일부 | 10개 | **MODIFIED** (19개) | `simulation_statuses` |
| 사건 관문 | 길이 × 관문 | D0 한정, 길이 없음, 귀무 없음 | **MODIFIED**: 완결 설계(귀무 셀, 방법 단위, V, 편향 두 경로), U10 = 관문일 때만 생성 | `event_gate`, U19 |
| D3 | 보고 전용 | RETAINED | **RETAINED** | `degradation_scenarios` |
| 보고: 모든 셀, 같은·다른 정보 병기, 해석 문장 | 정의 | RETAINED | **RETAINED** | `reporting` |
| 민감도 격자 α × m × 형식 (보고 전용) | 정의 | 본문 누락(R7에만) | **RETAINED** (복원) | `reporting.sensitivity_grid` |
| 그룹별 보고 | 없음 | "per-group" (미정의) | **MODIFIED** (K14) | K14 |
| 거짓 FAIL률 | 없음 | 없음 | **NEW** | `reporting.format_b_extra` |
| 관문 편향 보고 | 없음 | "편향 보고" | **MODIFIED** (두 경로 분리) | `event_gate.bias_reporting` |

## 8. 사용자 결정·확인·검증

| 요소 | v2.1 | v2.2 | v2.3 | 위치 |
|---|---|---|---|---|
| U1~U11, U14 | 정의 | RETAINED | **RETAINED** (U4, U9, U10, U16, U17 MODIFIED) | `user_decisions_required_before_execution` |
| U12 naive | 3개 선택지 | 2개 (평가 창 실현율 DROPPED) | **MODIFIED**: 직전 252일도 **DROPPED**, 허용 선택지 1개 | U12 |
| U13 T7 흉내 OFF + 승인 항목 | 항목명·파일 명시 | "커밋된 승인 기록"으로 약화 | **RETAINED** (항목명·파일 복원, K16) | U13, K16, C2 |
| U15 낮은 기준 | 없음 | NEW | **MODIFIED** (U15b, 두 번째 검정 정의) | U15, `joint_decision_cells` |
| U16, U17 | 없음 | NEW | **MODIFIED** (하위 필드) | U16, U17 |
| U18 setup 실패, U19 관문 수용, U20 D1·D2 규칙 | 없음 | 없음 | **NEW** | U18~U20 |
| K1~K12 | 없음 | NEW | **RETAINED / MODIFIED** (K5, K8~K12) | `confirmation_items_required_before_execution` |
| K13~K17 | 없음 | 없음 | **NEW** | 같음 |
| 논리 제약 | 3개 | 6개 | **MODIFIED** (12개) | `logical_constraints` |
| 실행 전 검증 | 6개 | 9개 | **MODIFIED** (18개) | `pre_execution_validation` |
| 미결 설계 항목 | 2개 | NEW-1~4 | **MODIFIED** → U19, U20, U4b, K10으로 옮겨 빈 목록 | `open_design_issues` |
| 알려진 한계(비차단) | 없음 | 없음 | **NEW** | `known_limitations_not_blocking` |
| 사전 고정 규칙 R1~R10 | 정의 | MODIFIED | **MODIFIED** + R11~R14 NEW | `prefixing_rules` |
| 조정 횟수 0 | 정의 | RETAINED | **RETAINED** | `max_adjustment_rounds` |
| 계산 시간 추정 2.5~3.5시간 | 있음 | DROPPED | **DROPPED** (유지) | — |
| 계산량 표 | 없음 | NEW | **MODIFIED** (크기 셀 통일 반영, 관문 조건부) | `compute_plan` |
| 타이밍 파일럿 정책 | 없음 | 언급만 | **NEW** (K17, C12) | K17 |

## 9. 폐기 목록 (DROPPED)

| 요소 | 폐기한 판 | 이유 |
|---|---|---|
| U12 "평가 창 실현율" | v2.2 | 평가 라벨 사용 |
| U12 "직전 252일 사건률" | v2.3 | 평가·간격 라벨 사용, 논리 제약 L3과 결정 기록 8절-3 ③ 위반 |
| 크기 전체 통합(R4) | v2.3 | 내부 귀무 셀에 의한 희석(감사 V22-2) |
| H0_boundary와 NULL_REGION D0 경계의 중복 집합 | v2.3 | 같은 셀을 두 번 셈 |
| 고정 길이 선택 시의 관문 셀 | v2.3 | 판정에 쓰이지 않는 보고(계산 절약) |
| 계산 시간 추정 | v2.2 | 근거 없음 |
| v2.1 단계 S의 Clopper–Pearson 하한 허용 규칙 | v2.2 | 관대함(감사 B2) |
