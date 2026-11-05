FROZEN CORE r2 — 1차 고정(plan_core_sha256 `0bfceafc18314f15bc5fdb0cb10ca380f6c3a198769b19363496d3d03b420205`). 2차 고정 아님. 실행·평가·운영 승인 아님.

# P8C-SIM-v2.4 계획 (r2) — 결정적 적분 참값

작성: 2026-11-05 (UTC). r1 기준 커밋 `589fdf2`, r2 기준 커밋 `a230a47`.

| 구분 | 내용 |
|---|---|
| 기계 판독 계획 | `experiments/phase8c/sim_plan_v2_4.json`. 다르면 JSON이 우선 |
| 근거 | 결정 기록 8~12절. 11·12절은 Claude(별도 세션)에 위임된 결정이다 |
| 방법 검증 | `experiments/phase8c/exact_truth/`: 1차 `1e49efe`, 12절 수정 뒤 재검증 `logs/verification_r2.json` |
| 1차 고정 기록 | `experiments/phase8c/v2_4_freeze1_record.json` (plan_core 해시, C1~C5·C8 정적 확인) |

- **이 계획은 독립 문서다.** 이전 판의 문장은 13절(v2.3 키 대조표)에 적힌 범위에서만 효력이 있다.
- 이 계획을 작성한 것은 아무것도 승인하지 않는다.
- SIM 본 실행에는 사용자의 명시적 승인(`SIM-v2.4-execution`)이 따로 필요하며, 이 승인은 위임 대상이 아니다(결정 기록 11·12절).
- **r1 → r2 변경:**
  - OI-1~OI-3을 결정에 반영했다(12절).
  - D2 참값 수식을 실제 반복 구조로 고쳤다.
  - 강도 맞춤 규칙과 core 강도 범위를 정했다.
  - r1이 줄였던 정의를 복원했다(반복 배치, 방법 정의, 선택 우선순위, 셀 목록 명세, 검증 시험, X 수치 정의, 판정 형식, 알려진 한계).

## 1. 이전 판과의 관계 (계승표, v2부터)

| 요소 | v2 | v2.1 | v2.3 | v2.4 | 상태 |
|---|---|---|---|---|---|
| 주 지표 ΔB, 방향 | 정의 | 같음 | 같음 | 같음 | RETAINED |
| 과정 P01~P10 | P01~P08, 국면 2개 | 국면 정확 관측, 전이 확률 정정 | 같음 + U14 보완 | 같음(U14 수용) + X 수치 정의 | RETAINED |
| 반복 배치 | — | burn-in 200, 개발 1500, 간격 5 | 같음 | 같음 + 평가 창 하나·시작점 정의 | RETAINED(명확화) |
| 모델 G(s), 정보 구조, F1~F4 | 정의 | 같음 | 같음 | 예측을 결정적 재귀·구적의 표로 계산, 강도 범위 core | MODIFIED |
| 참값 | 몬테카를로 셀 평균 | 200,000행 모집단 | 라오-블랙웰 모집단 평균 | **결정적 적분** | MODIFIED |
| 강도 맞춤 | — | 이분 탐색 | 공통 난수 이분 탐색 | 결정적 근, 최소점 이후 상승 구간 규칙 | MODIFIED |
| 불확실성 방법 | 후보 | 정의 | 정의 복원 | 같음(전체 정의) | RETAINED |
| 주 방법 선택 | 규칙 | 정의 | 복원 | 같음 | RETAINED |
| 크기 기준 | 최악값 | CP 하한 | 셀별 + 경계 통합 | R2, 셀별 여유는 몬테카를로만 | MODIFIED |
| 단계 | 하나 | S/C | setup/S/C/V | G/P/S/C/V, 3단계 고정 | MODIFIED |
| 판정 형식 | 격자 보고 | (a)/(b) | (a)/(b) + U4b | (a)로 판정, (b)는 보고 격자 | MODIFIED |
| 사건 관문 | 전체 모의 | 길이 × 관문 | 완결 설계 | 고정 길이로 제외 | DROPPED |
| D1·D2·D3 | 정의 | 창 평균 | U20 | 창 하나, 시작점 이후 왜곡(OI-1) | MODIFIED |
| 결정 기록 8절-2 ①~⑥ | 3절 표 | — | 끊김 | 14.2절에서 추적 | RETAINED(복원) |

## 2. 결정 상태

- U1~U20과 하위 필드는 결정 기록 11절, OI-1~OI-3은 12절의 값이다.
  - OI-1: D2 비교 모델의 추가 왜곡은 시작점 이후에만 둔다.
  - OI-2: H0_cross는 D0에만 둔다.
  - OI-3: 도달 불가 셀은 STRUCTURALLY_UNREACHABLE로 처리한다(5절).
- 적용 대상이 아닌 필드는 null이 아니라 `NOT_APPLICABLE`이다. null은 언제나 "미정"이다.
- **2차 고정에서 정하는 값:** K11(계산 상한), K12(셀 목록 해시), K20(비용 안전 계수)
- **확정된 K:** K5, K6, K8, K9, K10, K14, K16, K17, K21(= 0.001)
- `open_design_issues`는 비었다. 그 근거는 결정 기록 12절이고, 남는 한계는 `known_limitations`(16절)로 옮겼다.

## 3. 반복 배치와 참값

### 3.1 반복 배치 (v2.3에서 유지)

- 한 반복은 다음 순서로 이어진다.
  - burn-in 200
  - 개발 1,500행(라벨 1~1,497행)
  - 간격 5세션(라벨을 계산하지 않음)
  - 평가 창 L행(L ∈ {504, 756, 1008, 1512, 2016})
  - 라벨 선행 3행
- 잠재 경로는 정상 상태에서 시작한다(U14). 따라서 평가 창도 정상 상태다.
- **평가 창은 반복마다 하나다.** D1·D2 시작점은 창 안의 ⌊L/2⌋행이다. 위험 이동은 시작점 이후 모든 행과 창 뒤 선행 3행까지 유지된다. 다음 창으로 넘어가며 초기화하는 일은 없다.

### 3.2 참값: 결정적 적분

- **정의:** 셀의 참 ΔB는 g_t = (p_T7 − π_t)² − (p_new − π_t)²의 기대값을 창 위치에 대해 평균한 것이다. 표본 추출 없이 적분으로 계산한다.
- **항등식:** 정보로 정해지는 예측 f와 m = E[π | 정보]에 대해 E[(f − π)²] = E[(f − m)²] + E[(m − π)²]다.
- **라벨 항등식(v2.3 유지):** E[(p − y)² | G] = (p − π)² + π(1 − π)다. 따라서 참값에는 y가 필요 없다.

| 셀 | 참값 |
|---|---|
| D0 (같은 정보·다른 정보 동일) | ℓ(F,k) = E[(F_k(p₀) − p₀)²] |
| 교차 귀무 | ℓ(F_비교, k_비교) − ℓ(F_새, k_새) |
| D1 | ((n − ⌊n/2⌋)/n) · ℓ(F,k) |
| D2 | (1/n) Σ_{t=0..n−1} {E[(p_T7,t − p₀^mask(t))²] − E[(p₀ − p₀^mask(t))²]} |
| D3 | ℓ(F1,2) − E[p₀,ₛ²] + E[p₀,ₛ₌₂²] |
| X05 | p₀ᵘ(x) = E[π \| x] 위의 ℓ |
| X06 | E[p₀(x,R)²] − E[p₀ᵘ(x)²] |

- **D2 상세**
  - p₀^mask(t)는 행 t+j(j = 1..3) 중 t + j ≥ ⌊n/2⌋인 행에 위험 ×1.5를 둔 조건부 기대값이다.
  - 부분 마스크는 시작점 전 3행에만 있고, 마지막 3행은 전체 마스크다.
  - p_T7,t는 t ≥ ⌊n/2⌋이면 F_k(p₀), 그 전이면 p₀다(OI-1).
  - 그래서 시작점 전 행의 기여는 정확히 0이다. D2 = ((n − ⌊n/2⌋)/n)·{E[(F_k(p₀) − p₀^full)²] − E[(p₀ − p₀^full)²]}가 된다.
- **수치(명시)**
  - 기본 격자: z 8,001점(±9), 가우스-에르미트 64노드, x 8,001점(±9√(1+s²)).
  - 수렴 검사용 두 배 격자: (16,001, 128, 16,001).
  - 보간: x 격자 위 선형 보간(국면별 표).
  - **반복 시뮬레이션의 p_new·p_T7은 참값을 정의한 것과 같은 기본 격자 p₀·p₀ᵘ 표를 같은 선형 보간으로 읽어 계산한다.** 다른 보정은 없다.
  - a는 E[π] = rate의 결정적 근이다(log a 이분, 구간이 더 줄지 않을 때까지).
  - 허용 오차는 1e-7이다. 기본 격자와 두 배 격자 사이 변화가 이를 넘으면 CONVERGENCE_FAIL이다.
- 참값, π, p₀는 방법·판정·선택·중지 규칙의 입력이 되지 않는다.

### 3.3 방법 재검증 (12절 수정 뒤)

- **외부 의견 (a) 판정: 사실이다.**
  - r1의 D2 수식(`d2_mask`)은 창 인덱스를 주기로 써서, 창 마지막 3행의 마스크를 다음 창 기준으로 초기화했다.
  - r1의 몬테카를로도 같은 주기 인덱스를 써서, 이 차이를 잡지 못했다.
  - 실제 반복은 창 하나이고 시작점 이후 위험이 유지된다.
- **수정**
  - 수식: 시작점 전 3행만 부분 마스크, 마지막 3행은 전체 마스크, 비교 모델 왜곡은 시작점 이후만.
  - 몬테카를로: 독립된 창마다 n + 3행의 정상 경로를 새로 만든다.
- **크기(계획 외 모수, n = 504)**
  - 주기 마스크만의 차이: 참값의 1~4%
  - 왜곡 시점(전 행 → 시작점 이후)의 차이: 참값의 0.3~6배
- **재검증 결과** (`logs/verification_r2.json`, 계획 외 모수, 기준은 1차와 같음): **PASS**
  - 81셀: D0 16, 교차 16, D2 36(F1 1.3·3.0, F3 1.3·2.5, 귀무), D1 8, D3 2, X05형 2, X06형 1
  - χ² 98.15 ≤ 113.51 (수준 0.01)
  - 최대 \|z\| 2.778 ≤ 3.839 (Bonferroni 0.01)
  - 격자 두 배 변화 최대 8.97e-10, a는 8.07e-9
  - 도출 불가능한 셀 없음
- **외부 의견 (b) 판정: 사실이다** (`logs/shape_check.json`, 계획 외 과정 3개, 창 120).
  - D2의 F1·F3 곡선은 6/6 경우 음수로 내려갔다가 상승한다. 최소점은 격자 5~8번이고, 최소점 이후는 강하게 증가한다.
  - 원인: 비교 모델이 먼저 이동한 위험 쪽으로 다가가 손실이 줄고, 지나치면 다시 커진다.
  - D0·D1(교차 비교 모델 포함) 곡선은 모두 최소점이 중립점(0번)이고 단조 증가다.
- **외부 의견 (c) 확인:**
  - 모든 과정에서 ℓ(F4, 0) = Var(p₀)다(차이 ≤ 8e-15).
  - ℓ(F4, c)의 최대는 c = 0이다. 따라서 F4가 낼 수 있는 손실의 상한은 Var(p₀)다.

## 4. 강도 맞춤 (생성기 G)

| 형태 | core 범위 | 21점 격자(0번 = 중립) |
|---|---|---|
| F1 | k ∈ [1, 4] | exp(linspace(0, ln 4)) |
| F2 | k ∈ [1/4, 1] | exp(linspace(0, −ln 4)) |
| F3 | c ∈ [1, 3] | linspace(1, 3) |
| F4 | c ∈ [0, 1] | linspace(1, 0) |

- **규칙(모든 맞춤에 동일)**
  1. 21점 격자에서 참값 T를 계산하고 최소점 i_min을 찾는다.
  2. i_min부터 20번까지 T가 강하게 증가하지 않으면 NON_MONOTONE이다.
  3. 목표가 [T(i_min), T(20)] 밖이면 STRUCTURALLY_UNREACHABLE이다.
  4. 해를 둘러싼 격자 구간을 내부 9점으로 다시 확인한 뒤 이분법으로 근을 구한다.
- **D0·D1·교차 귀무에도 같은 규칙을 적용한다.** 최소점이 중립점이라 단조성 검사와 같아지고, 예외 분기가 없다.
- D0는 과정·형태·효과마다 한 번 맞춘다(같은 정보와 다른 정보의 참값이 같다). D1·D2는 길이마다 맞춘다.
- H0_cross: 새 모델은 손실 K21 = 0.001, 비교 모델도 손실 0.001(참값 0)로 맞춘다.
- 구현: `experiments/phase8c/exact_truth/targeting.py`

## 5. 셀, 역할, 도달 불가 규칙 (m = 0)

| 구분 | 길이당 셀 | 역할 |
|---|---|---|
| Z_L | H0_eq_D0 10 + H0_eq_D2 10(다른 정보) + H0_cross D0 80 = **100** | SIZE_BOUNDARY |
| PW | 과정 10 × 정보 2 × 형태 4 × 효과 4(0.0004, 0.001, 0.002, 0.004) × D 3 = 960 | POWER |
| 시나리오 집합 | PW 중 다른 정보, e\* = 0.001: 120 | SCENARIO |
| D3 | 과정 10 | REPORT_ONLY |
| SX | X01~X05, X07, X08 × 형태 4 × 효과 4 = 112, 과정별 귀무 7, X06 1 = 120 | REPORT_ONLY |

- **셀 ID:** `{block}|{process}|{information}|{family}|{target}|{D}|{length}`, block ∈ {Z, PW, D3, SX}
- **사전 제외**
  - 같은 정보 무왜곡 귀무
  - 관문 셀
  - 고정 시작점 셀
  - X06 귀무
  - D1·D2의 교차 귀무(OI-2)
- **STRUCTURALLY_UNREACHABLE (OI-3):** 목표가 형태의 도달 범위 밖인 셀이다.
  - 목록에 남긴다.
  - 집계(U9 중앙값, K14 그룹, 최악값)와 크기 판정에서 제외한다.
  - 사유와 개수(형태·효과·D·과정별)를 보고한다.
  - OCRC 전에 결정적으로 정해지고, 결과로 바뀌지 않는다.
- **생성기 정지 조건(GENERATOR_INCOMPLETE, 사용자에게 되돌림)**
  - Z_L 셀이 하나라도 도달 불가
  - 어느 길이든 시나리오 셀의 도달 불가 비율이 10% 초과
  - 어느 형태나 과정의 POWER 셀이 전부 도달 불가
  - NON_MONOTONE, CONVERGENCE_FAIL, 교차 확인 실패
- **셀 목록 명세 (복원)**
  - 파일: `experiments/phase8c/v2_4_cell_list.json`
  - 필드: cell_id, block, process, information, family, degradation, length, target, role, in_scenario_set, groups(K14), stages, reps_per_stage(K5), generator_status, status_reason
  - 순서: cell_id 사전순
  - 직렬화: `json.dumps(sort_keys=True, ensure_ascii=True, separators=(',', ':'))` + 개행, UTF-8
  - K12 = 파일 바이트의 SHA-256. 생성기를 두 번 돌려 바이트가 같은지 확인한다.
- **참값 표:** `experiments/phase8c/v2_4_truth_table.json`. 같은 직렬화를 쓰고, 해시는 2차 고정에 들어간다.

## 6. 방법, 선택, 크기 기준, 판정, 길이 선택

- **방법:** K9의 11개. HAC(Bartlett, HLN h = 3, t_{n−1}), 비순환 MBB, 순환 SB의 전체 정의를 v2.3에서 그대로 복원했다(JSON `uncertainty_methods`).
- **주 방법 선택 (v2.3 유지)**
  1. admissible = 단계 S의 Z_L에서 크기 기준을 통과한 후보
  2. 순위 = 시나리오 셀(도달 불가 제외)의 e\* PASS율을 중앙값으로 모은 값. U17에 따라 크기 보정 PASS율을 순위에만 쓴다.
  3. 1위가 주 방법이다. 동률이면 K9 순서로 깬다.
  4. 민감도 방법은 다른 계열의 최상위, 없으면 같은 계열의 다음, 그것도 없으면 NO_SENSITIVITY_METHOD다.
  5. admissible이 없으면 NO_METHOD다. α, τ, m은 완화하지 않는다.
  - **크기 보정 임계(복원):** c_{M,L} = 길이 L의 SIZE_BOUNDARY 셀의 단계 S 반복 전체에서 (L_α − m)의 (1−α) type-7 분위수다. 크기 보정 PASS는 L_α − m > c_{M,L}이다. 순위에만 쓰고, 판정은 언제나 원 규칙이다.
  - **동률(복원):** |P_a − P_b| < √(2 P_lead (1 − P_lead) / K5.S_scenario)
- **크기 기준 (R2)**
  - 셀별: ŝ_c ≤ α + τ + z_{1−γ/K_L}·√((α+τ)(1−α−τ)/n_c). 참값이 정확하므로 몬테카를로 여유만 둔다.
  - 경계 셀 평균 ≤ α + τ (통합 여유 없음)
  - FAILED는 PASS로 센다(K8). 사후 제외는 없다.
- **판정 형식 (복원):** (a)로 판정한다. L_α > m이면 PASS, 그 밖은 FAIL, 계산 실패는 FAILED다. (b) 삼분형은 α × m × 형식의 보고 전용 격자에만 쓴다.
- **길이 선택 (A + B)**
  - C: 주 방법이 크기 기준을 통과하고, 시나리오 셀별 Wilson 하한(0.95)의 중앙값이 U6 이상인 가장 짧은 길이를 고른다.
  - V: 의무이며 자동 시작한다. 크기 기준을 통과하고 V 검정력 중앙값 ≥ U6 − 1.645·√(U6(1−U6)/1000)이면 CONFIRMED다.
  - 실패는 최종이다. V를 실행하지 않았거나 중단하면 INCOMPLETE_V다.
- **최종 선택 우선순위 (복원, U7 확인)**
  1. α, m, 형식은 U1, U3, U4다(결과로 고르지 않음).
  2. 길이별 방법은 커밋된 선택 기록에서 읽는다.
  3. 길이는 U16(A + B)로 고른다.
  4. 중지는 U10 고정 길이다.
  5. 해당 길이가 없으면 NOT_DECIDABLE_AT_THIS_SCALE이고, 다른 시도 없이 사용자에게 되돌린다.
  6. V의 TARGET_NOT_CONFIRMED와 SIZE_NOT_CONFIRMED는 이 판에서 최종이다.
  7. B 단독은 해당 없음이다.
- `max_adjustment_rounds` = 0 (복원)

## 7. 단계와 고정

1. **1차 고정 (plan_core):**
   - 대상: K11·K12·K20을 뺀 모든 값.
   - 해시 규칙: `core_hash_rule`. `status`·`freeze_record` 키와 K11·K12·K20을 빼고, 키를 정렬한 정규 JSON으로 SHA-256을 계산한다.
   - 고정 전에 C1~C5·C8을 정적으로 확인한다.
2. **생성기 G (승인 SIM-v2.4-G, plan_core 해시에 묶음):** 셀 목록, 참값·강도 표, 수렴·단조·도달 기록, 교차 확인. OCRC가 아니다.
3. **파일럿 P (승인 SIM-v2.4-P):** 합성 입력으로 커널 시간만 잰다(K17).
4. **2차 고정 (plan_final, 미승인):** K11, K12, K20, 생성기·파일럿·참값 표 해시만 추가한다(C17).
5. **본 코드:** 2차 고정 뒤에 커밋한다(미승인).
6. **실행:** S → C → V. 사용자의 명시적 승인이 필요하며 위임할 수 없다.
7. **재현 (Q17):** 무작위 셀 10%와 선택 길이의 V 전체.

**OCRC (실행 승인 뒤에만 허용):** 계획 셀에 대한 방법 출력, PASS율, 크기, 검정력, 포함률, d, 창 평균 d, SE_win·Var(d̄), y 기반의 모든 양. 참값·강도 표, π, p₀, 셀 목록, 생성기의 g 교차 확인은 OCRC가 아니다.

## 8. 몬테카를로 교차 확인 (코드 검증 전용, 12셀)

- 셀(길이 504)
  - P01·P09 각각: Z 교차 귀무(F1-F2, 같은 정보), PW D0 F3 0.001, PW D1 F2 0.002, PW D2 F1 0.001, D3
  - SX X05 F1 0.001, SX X06
- 정상 셀은 긴 경로와 배치 평균(배치 ≥ 50 × IACT, 60배치 이상)을 쓴다. D1·D2는 독립 반복 창을 쓴다. 셀당 평가 행은 2^23이다.
- 기준: 전체 χ²(0.01)와 Bonferroni |z|(0.01). 실패하면 GENERATOR_INCOMPLETE다.

## 9. 검증 시험 V1~V7 (대체 포함)

| 시험 | 상태 | v2.4 |
|---|---|---|
| V1 항등식 | 유지 | 이산 배열 항등식 시험. 라벨 항등식은 대수적이라 y가 필요 없음 |
| V2 닫힌 형태 | 대체 | 중립 왜곡 손실 0, F4(c = 0) = Var(p₀), H0_eq_D2 = 0 |
| V3 라벨 기반 대 RB 일치 | 대체 | 정확 참값 대 경로 몬테카를로 g(방법 검증, G 교차 확인) |
| V4 단조성 | 수정 | 4절 규칙(격자 + 내부 점) |
| V5 H0_eq 참값 0 | 수정 | 구성상 정확히 0, 시험으로 확인 |
| V6 K15 부등식 | 폐기 | K15 폐기 |
| V7 입력 금지 | 유지 | 생성기·파일럿 패키지 정적 검사, 본 코드 실행 시 검사 |
| D2 구조 | 신규 | 창 하나, 시작점 전 3행 부분 마스크, 시작점 이후 왜곡 |

## 10. 실행 전 검증

- 검사 C1~C18, 제약 L1~L12는 JSON에 있다.
- **C6 (재작성):** 커밋된 생성기의 참값·강도 표에서 다음을 모두 확인한다.
  - 기본·두 배 격자 변화가 모두 1e-7 이하
  - NON_MONOTONE·CONVERGENCE_FAIL 없음
  - 도달 불가 셀마다 상태·사유가 있음
  - 정지 조건 미해당
- **R8 (재작성):**
  - 값 때문에 반복이나 셀을 버리지 않는다.
  - 생성기가 STRUCTURALLY_UNREACHABLE로 정한 셀은 목록에 남고, 집계·크기 판정에서만 빠지며, 보고에 개수가 남는다.
  - 다른 생성기 결과로 셀이 빠지는 일은 없다(NON_MONOTONE 등은 정지).
- **1차 고정 시 정적 확인:** C1~C5, C8 (결과는 1차 고정 기록)
- **예상 상태: NOT_READY.** K11·K12·K20이 2차 고정 전이고, 실행 승인이 없다.

## 11. 계산량 (방법 평가 수, 상한)

| 단계 | 내용 | 평가 수 |
|---|---|---:|
| S | 크기 셀 5 × 100 × 1,000 × 11 | 550만 |
| S | 시나리오 5 × 120 × 300 × 11 | 198만 |
| C | 크기 / 검정력 / D3 / 민감도 | 200만 / 960만 / 10만 / 127만 |
| V | 크기 / 검정력 / D3 | 40만 / 192만 / 2만 |
| 합계 | | **2,279만** |

- 도달 불가 셀은 실행하지 않으므로 위 수는 상한이다. 생성기 기록에 줄어든 수를 적는다.
- 생성기의 맞춤 문제 수는 D0 160 + D1·D2 1,600 + SX 112 = 1,872건이다. r1의 "약 3,700"은 정보 구조를 따로 센 값이라 고쳤다.
- 시간 추정은 파일럿 P의 비용 모형에서 나온다.

## 12. v2.3 대비 크기 비교 (r2에서 다시 계산)

| 항목 | v2.3 | v2.4 r1 | v2.4 r2 | 사유 |
|---|---|---|---|---|
| U 키 | 21 최상위 + 하위 | 28 | 28 + OI 결정 3 | OI-1~3 결정 기록 |
| K | 17 | 12 | 12 | K1~K4·K7·K13·K15 폐기, K20·K21 추가 |
| 실행 전 검사 | 18 | 18 | 18 | 같음 |
| 논리 제약 | 12 | 12 | 12 | 같음 |
| 상태값 | 19 | 14 | 16 | STRUCTURALLY_UNREACHABLE, INCOMPLETE(r1 누락), INCONCLUSIVE(보고 격자) |
| 선행 규칙 R | 14 | 11 | 14 | R12~R14 복원 |
| 최상위 키 | 38 | 31 | 43 | 복원 항목과 신규(core_hash_rule, structurally_unreachable, verification_tests) |
| JSON 크기 | 55,423 B | 19,406 B | 46,744 B | 복원으로 늘었으나 v2.3보다 작음 |
| 방법 평가 수 상한 | 1,845만(두 정보) | 2,279만 | 2,279만 | F-07 해결분, 도달 불가 셀만큼 줄어듦 |

- **r1의 "65% 감소"는 정직하지 않았다.** 방법 정의, 선택 우선순위, 셀 목록 명세 등을 줄인 결과였기 때문이다. r2는 이를 복원했고, 감소는 16%(55,423 → 46,744 B)다.
- 실제로 줄어든 것은 몬테카를로 참값 장치뿐이다: K1~K4, K15 계열, setup 단계, 정밀도 상태 3개, 관문.

## 13. v2.3 키 대조표

상태: 유지 = 같은 의미로 재진술, 수정 = 바뀐 점을 명시, 폐기 = 사유와 함께 제거. 같은 상태·사유를 가진 하위 키는 한 행에 묶었다.

| v2.3 키 | 하위 키 | 상태 | v2.4 위치·사유 |
|---|---|---|---|
| plan_id, status | — | 수정 | v2.4 r2 |
| relation_to_previous_versions | rule, previous_files_kept_unchanged | 수정 | 같은 키. 키 대조표 방식, v2.3 파일 추가 |
| relation_to_previous_versions | status_values | 폐기 | 이 표의 상태로 대체 |
| basis | — | 수정 | 결정 기록 12절, 재검증 추가 |
| data | — | 유지 | 같은 키 |
| primary_metric | inheritance, definition, direction | 유지 | 같은 키 |
| user_decisions_required_before_execution | U1~U20, U9_reference_cell_ids | 수정 | `decisions`. 값 확정(11절). U18은 생성기 실패 정책으로 |
| confirmation_items… | K1, K2, K3, K4, K15 | 폐기 | 몬테카를로 참값 전제(11절) |
| confirmation_items… | K7, K13 | 폐기 | NOT_APPLICABLE(U10 고정 길이, U20) |
| confirmation_items… | K5, K6, K8, K9, K10, K14, K16, K17 | 수정 | 값 확정 |
| confirmation_items… | K11 | 유지 | 2차 고정 |
| confirmation_items… | K12 | 수정 | `K12_cell_list_sha256`, 생성기가 만듦 |
| processes | inheritance, ar1_family | 유지 | `ar1_conditions` |
| processes | regime_switching | 수정 | U14 수용 |
| processes | sensitivity_processes_report_only | 수정 | `sensitivity_X` 수치 정의 |
| processes | a_calibration | 수정 | `a` 결정적 근 |
| replicate_layout | burn_in, development, development_label_rows, gap_sessions, evaluation_max, label_lookahead, note | 유지 | 같은 키 + 평가 창·시작점 명시 |
| models | t7_mimic_variant | 유지 | 같은 키 |
| models | new, information_structures, distortion_families | 수정 | 표 계산, 강도 범위 |
| truth | oracle_sigma_algebra, event_probability, input_prohibition | 유지 | 같은 키 |
| truth | identity | 유지 | `label_identity` |
| truth | definition, conditions_for_identity | 수정 | 적분 정의, 관문 조건 → 고정 길이 |
| truth | precision | 폐기 | K1·K15 폐기 |
| truth | targeting | 수정 | `strength_targeting` |
| truth | verification_tests_to_write_with_the_code | 수정 | `verification_tests`(9절) |
| degradation_scenarios | D0_stationary, D3_… | 유지 | D0, D3 |
| degradation_scenarios | D1_…, D2_… | 수정 | 시작점 표기, OI-1 |
| uncertainty_methods | 전체(input 제외) | 유지 | 전체 정의 복원 |
| uncertainty_methods | input | 수정 | 관문 표현 제거 |
| cell_roles | roles, excluded_a_priori, assignment | 수정 | `cells.roles`, `cells.excluded_a_priori`, `cells.assignment` |
| cell_roles | boundary_cells_m_positive, under_U20_fixed_onset | 폐기 | m = 0, U20 |
| cells | effect_grid, D3 | 유지 | 같은 키 |
| cells | null_set_Z_L, per_length_counts, sensitivity, cell_id_format | 수정 | m = 0, H0_cross |
| cells | extra_target_if_m_not_in_grid | 폐기 | m = 0 |
| cell_list_spec | immutability | 유지 | 같은 키 |
| cell_list_spec | generator, file, fields_per_cell | 수정 | 생성기 G, v2_4 파일, 필드 추가 + 순서·직렬화·해시 |
| scenario_set | rule, fixing | 수정 | `cells.scenario_set_per_length`, `roles.SCENARIO`, `in_scenario_set` |
| size_criterion | per_cell, size_definition, meaning_of_gamma, no_post_hoc_exclusion, failure_handling, confirmation_failure | 유지 | 같은 키 |
| size_criterion | applies_to, rules, pooled_margin | 수정 | 관문 제거, `rule_used`(R2), `rules_not_used` |
| stages | no_reuse, immutability | 유지 | 같은 키 |
| stages | S_selection, C_confirmation, V_verification, order | 수정 | 생성기 기록, v2_4 기록 |
| stages | setup | 폐기 | 생성기 G로 대체 |
| primary_selection_rule | tie, size_adjusted_power, failed_in_ranking, immutability | 유지 | 같은 키 |
| primary_selection_rule | unit, steps | 수정 | 고정 길이, 도달 불가 제외 |
| length_selection | selection_wide_note | 유지 | 같은 키 |
| length_selection | fixed_length, V_criteria | 수정 | A + B, 여유 수식 명시 |
| length_selection | event_gate | 폐기 | U10 |
| final_selection_priority | status, steps | 수정 | U7 확인, 적용 여부 표시 |
| decision_formats | bounds, b_three_way, exclusivity, interpretation | 유지 | (b)는 보고 격자 |
| decision_formats | a_binary | 수정 | 관문 상태 제거 |
| simulation_statuses | PASS, FAIL, INCONCLUSIVE, FAILED, NO_METHOD, NO_SENSITIVITY_METHOD, NOT_DECIDABLE_AT_THIS_SCALE, CONFIRMED, TARGET_NOT_CONFIRMED, SIZE_NOT_CONFIRMED | 유지 | `statuses` |
| simulation_statuses | UNREACHABLE | 수정 | STRUCTURALLY_UNREACHABLE |
| simulation_statuses | SETUP_INCOMPLETE | 수정 | GENERATOR_INCOMPLETE |
| simulation_statuses | INCONCLUSIVE_BELOW_M, INCONCLUSIVE_UNCERTAIN | 폐기 | U4b NOT_APPLICABLE |
| simulation_statuses | INCONCLUSIVE_SAMPLE | 폐기 | 관문 없음 |
| simulation_statuses | UNREACHABLE_PRECISION, PRECISION_INSUFFICIENT, FAILED_SETUP | 폐기 | 몬테카를로 참값·setup 없음 |
| simulation_statuses | SELECTED_NOT_INDEPENDENTLY_VERIFIED | 폐기 | U16 A + B |
| stopping_variants | fixed_length | 유지 | `stopping.fixed_length` |
| stopping_variants | event_gate | 폐기 | U10 |
| event_gate | 전체 12개 하위 키 | 폐기 | U10 고정 길이, U19 not_applicable |
| joint_decision_cells | 전체 | 폐기 | U15 ii (NOT_APPLICABLE로 표시) |
| reporting | stage_C_all_lengths, stage_V, aggregations, sensitivity_grid, D3_and_naive, shared_vs_different, interpretation_rule | 유지 | 같은 키 |
| reporting | format_b_extra, all_cells | 수정 | 보고 격자, 도달 불가 포함 |
| reporting | setup_diagnostics | 수정 | `generator_diagnostics` |
| reporting | gate | 폐기 | NOT_APPLICABLE |
| compute_plan | per_method_eval_cost | 유지 | 같은 키 |
| compute_plan | note, formulas, rows_method_evaluations, setup_targeting_problems, budget_check | 수정 | S/C/V 수, 생성기, 비용 모형 |
| compute_plan | event_gate_extra_if_selected | 폐기 | U10 |
| seeds | replicate, bootstrap, plan_sha256, collision_check | 유지 | 같은 키 |
| seeds | pilot | 수정 | plan_core 해시 기반 |
| seeds | setup | 폐기 | `mc_cross_check` 공간으로 대체 |
| logical_constraints | list | 유지 | 번호 재배치. v2.3 L1+L2 → v2.4 L1, L11은 H0_cross 신규 |
| pre_execution_validation | on_failure, status_values | 유지 | 같은 키 |
| pre_execution_validation | checks, expected_status_now, implementation_status | 수정 | C5(=v2.3 C5+C6), C6 참값 표, C7(+v2.3 C8), C8(=v2.3 C9), C18 교차 확인 |
| open_design_issues, open_design_issues_note | — | 수정 | 빈 목록, 12절 근거 |
| known_limitations_not_blocking | — | 수정 | `known_limitations`. 관문·K1 항목 폐기, 6개 추가 |
| prefixing_rules | list | 수정 | R1·R4·R8 수정, v2.3 R11은 R8로 흡수, R11 재고정 신규, R12~R14 복원 |
| max_adjustment_rounds | — | 유지 | 0 |

## 14. 유지 항목

### 14.1 결함 해결 계승

| 항목 | v2.4에서 |
|---|---|
| F-03 검증 명세 모순 | NOT_APPLICABLE 표지, C1, L4~L8 |
| F-04 미커밋 코드 | C10 |
| F-05 fixed_onset | U20 길이별, 고정 시작점 셀 없음 |
| F-06 검정력 쪽 정밀도 | 참값이 정확하므로 해소 |
| F-07 m = 0 귀무 구조 | H0_cross D0 80셀. D1·D2는 한계로 명시(OI-2) |
| F-08 U15 iii + 삼분형 | U15 ii, U4 a라 해당 없음 |
| F-09 V 미실행 | V 의무, INCOMPLETE_V(C14) |
| F-10 ⑥ 추적 | 14.2절 |

- MINOR 처리는 r1과 같다(F-13·F-15·F-18·F-19·F-20·F-22·F-23 해결, F-14·F-16·F-17·F-25 해당 없음, F-21 알려진 근사).
- Q1~Q7, Q9, Q17은 결정 기록 9절 그대로다. Q6은 4절의 규칙으로 축소했다.

### 14.2 결정 기록 8절-2 ①~⑥ 추적

| 요구 | v2.4 |
|---|---|
| ① ΔB 0.0004~0.004 | 효과 격자 4개 + 귀무(5절). 도달 불가 셀은 개수를 보고 |
| ② T7 저하 | D1·D2, D3 |
| ③ 군집·시간 의존 | P01~P10, X01~X08 |
| ④ m·형식 민감도 | α × m × 형식 격자(보고 전용) |
| ⑤ 주·민감도 방법 사전 고정 | 6절, 단계 S 기록 |
| ⑥ SIM-1~8 실패 원인 10개 | r1 11.2절과 같음(관문 → 주 검정 하나, 효과 격자, 국면 전환, D1~D3, 반복 수 K5·K6 등) |

## 15. 폐기 대응표

| 항목 | 폐기 사유 | 대체물 |
|---|---|---|
| K1~K3 | 참값이 기대값 | 허용 오차 1e-7과 격자 2배 수렴 검사 |
| K4 | 몬테카를로 맞춤 불필요 | E[π] = rate의 결정적 근 |
| K7, K13 | U10 고정 길이, U20 | 없음 |
| K15 계열, K23 | 참값 정밀도 검사 불필요 | 수렴 검사(C6) |
| K19 | 검증 모집단·재시도 없음 | 재고정(R11) |
| Q10~Q14, 규칙 H의 N 증액, η 예산 | 같은 전제 | 생성기 실패 → 사용자에게 되돌림 |
| setup 단계 | 결정적 계산 | 생성기 G |
| 사건 관문 | U10 | 없음 |
| 다음 창 초기화 마스크(r1) | 실제 반복과 다름 | 창 하나 마스크(3.3절) |

## 16. 알려진 한계 (known_limitations)

1. HLN 계수와 Bartlett 지연의 결합은 유지된 근사다.
2. 셀별 Wilson 하한의 중앙값은 단조 근사이고, 정확한 하한이 아니다.
3. 통합 여유가 없어서, 크기가 정확히 α + τ인 방법은 셀마다 약 0.5의 확률로 탈락한다.
4. D3와 U15에는 naive_0의 추정 잡음이 들어간다.
5. D1·D2에는 참값 0인 교차 귀무가 없다(OI-2). 두 모델이 함께 늦게 저하될 때의 크기는 확인하지 않는다.
6. 도달 불가 셀은 집계에서 빠진다. 집계는 도달 가능한 조합만 기술하며, 개수를 보고한다.
7. D2 F1·F3의 강도는 하강 뒤 상승 구간에 있다(비교 모델이 이동을 지나침). 같은 참값을 주는 하강 구간의 약한 왜곡은 다루지 않는다.
8. OI-1 때문에 D2 시작점 전 행의 기여는 0이다. D2 참값은 시작점 이후 비율 × 전체 이동 차이다.
9. 참값은 수치 허용 오차 1e-7 안에서 정확하다. 이는 가장 작은 효과 0.0004의 0.025%다.
10. 예측은 기본 격자 p₀ 표를 통해, 같은 격자 오차 안에서 모집단 보정된다.
11. 11·12절의 결정은 설계를 제안한 세션과 같은 계열의 위임 세션이 내렸다. 독립 재감사가 아직 필요하다.
12. T7 모사는 꺼져 있다(U13 false).

## 17. 남은 결정과 승인

1. 생성기 G와 파일럿 P(위임 승인, 정지 조건에 걸리면 사용자에게 되돌림)
2. K11·K20 결정, K12 확정 → 2차 고정(미승인)
3. 본 코드(미승인) → **SIM 본 실행: 사용자의 명시적 승인(위임 불가)**
4. R2·R2.1·R2.2와 v2.4의 독립 재감사(새 세션)

## 18. 하지 않은 것

- 2차 고정, SIM 본 코드(판정·집계·S·C·V)
- OCRC 전부: 계획 셀의 방법 출력, PASS율, 크기, 검정력, d, SE_win, y
- 데이터·네트워크 접근, counter·S2·평가 저장소·`sync-store`, 전체 pytest
- 기존 보고서와 v2.3 이하 계획 수정. 결정 기록은 12절 추가만 했다.
