DRAFT — USER DECISION REQUIRED. 권장안은 승인이 아니다.

# P8C-SIM-v2.3 — 사용자 결정 상태표 (U1~U20, K1~K17)

작성: 2026-11-05 (UTC).
- 대상: `experiments/phase8c/sim_plan_v2_3.json`, `reports/phase8c_sim_v2_3_plan.md`
- 이전 판: `reports/phase8c_sim_v2_2_decision_status.md` (보존)
- **이 문서는 값을 정하지 않는다.** JSON의 값은 U13(false)을 빼고 모두 null이다.

**상태 정의**

| 상태 | 뜻 |
|---|---|
| FIXED | 사용자 결정·지시로 확정 |
| PROPOSED | 작성자 제안, 미승인 |
| UNRESOLVED | 값 없음 |

## 1. U 항목

| U | 상태 | 선택지 | 통계적 영향 | 권장(승인 아님) | 의존성 | 실행 전 필수 |
|---|---|---|---|---|---|---|
| U1 α | UNRESOLVED | 0.025 / 0.05 / 0.10 | 크기 기준과 최종 판정 수준 | 0.05 | U8 | 예 |
| U2 τ | UNRESOLVED | 0.005 / 0.01 | 허용 과대 크기. K15의 τ/2 조건에도 쓰인다 | U17 결정 뒤 판단. 0.005~0.01 | U17, K15 | 예 |
| U3 m | UNRESOLVED | 0 / 0.0005 / 0.001 / 0.002 | 셀 역할을 정한다. m > 0이면 경계 240셀과 내부 셀이 생기고 단계 S 계산량이 크게 는다 | 0 | U5(L1), K11 | 예 |
| U4 형식 | UNRESOLVED | (a) 이분형 / (b) 삼분형 | (a)의 FAIL은 "입증 실패"와 "열등 입증"을 섞는다 | (a) | U4b | 예 |
| **U4b (NEW)** 삼분형 하위 상태 | UNRESOLVED | 참 / 거짓 | PASS 규칙은 불변. INCONCLUSIVE_BELOW_M(실질 개선 부재 입증)과 INCONCLUSIVE_UNCERTAIN을 구분한다 | 참 | U4 = b이고 U3 > 0일 때만 | 조건부 |
| U5 e\* | UNRESOLVED | 0.0004 / 0.001 / 0.002 / 0.004 | 검정력 판단 효과. 시나리오 집합을 정한다 | 0.001 (실행 가능성 우선이면 0.002) | L1, L2 | 예 |
| U6 검정력 목표 | UNRESOLVED | 0.8 / 0.9 | 길이 선택 문턱 | 0.8 | U16 | 예 |
| U7 우선순위 확인 | UNRESOLVED | 틀 확인·수정 | 7단계 틀(JSON `final_selection_priority`) | 틀 확인 | 전부 | 예 |
| U8 최종 = 선택 | UNRESOLVED | 참 / 거짓 | 참이면 결과를 본 뒤 α·m·형식을 바꿀 수 없다 | 참 | U1, U3, U4 | 예 |
| U9 집계 | UNRESOLVED | 최악값 / 중앙값 / 기준 시나리오 | 중앙값은 "셀의 절반 이상이 목표 도달"이라는 뜻일 뿐이다. 최악값은 잡음으로 아래로 치우친다 | 중앙값(최악값·그룹별 병기) | U11, K12, K14 | 예 |
| U9_reference_cell_ids | UNRESOLVED | 셀 ID 목록 | 시나리오 집합의 부분집합(L5) | — | U9 = 기준 시나리오 | 조건부 |
| U10 종료 | UNRESOLVED | 고정 길이 / 사건 관문 | 관문은 선택적 중지 편향, D0 한정, 다른 모집단 | **고정 길이(기준안)** | U19, K7 | 예 |
| U11 정보 구조 | UNRESOLVED | 다른 / 같은 / 둘 다 | 둘 다이면 같은 정보로 가중치가 쏠린다. 같은 정보만이면 크기는 다른 정보 귀무에서만 확인된다 | 다른 정보만 | U9, K12 | 예 |
| U12 naive | UNRESOLVED | 개발 사건률 상수(유일한 허용 선택지) | 개발 1..1497행 라벨만 쓴다. D3·U15에 naive 추정 잡음이 들어간다 | 개발 사건률 상수 | U15, D3 | 예 |
| U13 T7 흉내 | **FIXED (OFF)** | — | — | OFF | K16, C2 | — |
| U14 국면 가정 | PROPOSED | 수용 / 수정 | 보완 3가지 포함 | 수용 | K10 | 예 |
| U15 낮은 기준 | UNRESOLVED | (i) 없음 / (ii) 보고만 / (iii) 두 번째 조건 | (iii)이면 결합 PASS가 크기·검정력에 들어간다 | (ii) (감사 권장) | U12, U15b | 예 |
| **U15b (NEW)** 결합 검정 구조 | UNRESOLVED | 교집합-합집합 / Holm | 교집합-합집합은 보정 없이 수준 α. Holm은 더 보수적 | 교집합-합집합 | U15 = iii | 조건부 |
| U16 길이 선택 | UNRESOLVED | A / B / A + B | A: 불편 보고 + V 계산. B: 보수적 선택, 보고는 편향 표시 | A + B | 하위 필드, U6 | 예 |
| U16.B_bound_level (NEW) | UNRESOLVED | 0.90 / 0.95 | B의 Wilson 하한 수준 | 0.95 | U16에 B | 조건부 |
| U16.V_margin (NEW) | UNRESOLVED | none / mc_one_sided_0.05 | 여유가 없으면 경계 근처 길이가 잡음으로 미확인되기 쉽다 | mc_one_sided_0.05 | U16에 A | 조건부 |
| U17 크기 기준 모수 | UNRESOLVED | γ: 0.05 / 0.10<br>size_rule: R1 / R2 / R3<br>pooled_margin: none / mc_one_sided<br>크기 보정 순위: 참 / 거짓 | R4(전체 통합)는 폐기. γ는 셀별 조건의 오탈락 상한일 뿐이다 | γ 0.05, **R2**, none, 크기 보정 순위 참 | U1, U2, K14 | 예 |
| **U18 (NEW)** setup 실패 처리 | UNRESOLVED | halt_before_S / continue_conservative | 멈춤: 운영 특성을 보지 않고 사용자에게 되돌린다. 계속: 실패 셀을 보수적으로 셈(셀 삭제 없음) | halt_before_S | K1~K3, K15 | 예 |
| **U19 (NEW)** 관문 한계 수용 | UNRESOLVED | accept_with_stated_limits / not_applicable | 편향 보고만, D1·D2 증거 없음, 일반화 대상이 다름 | not_applicable (U10 고정 길이와 함께) | U10, K7 (L7) | 예 |
| **U20 (NEW)** D1·D2 맞춤 규칙 | UNRESOLVED | per_length_window_average / fixed_onset | 길이별: 추정 대상은 같고 비교 모델이 다르다. 고정 시작점: 비교 모델은 같고 창 참값이 길이에 따라 변해, 셀 역할이 길이마다 다르다 | per_length_window_average | K13 | 예 |

## 2. K 확인 항목 (작성자 제안 상수, 확인 전 미확정)

| K | 계승 | 제안 | 근거 / 감사 연결 | 상태 |
|---|---|---|---|---|
| K1 참값 SE | RETAINED | ≤ 4e-5 | N-1 | PROPOSED |
| K2 맞춤 오차 | RETAINED | max(2e-5, 3 × SE). 최악 1.2e-4 | N-1, V22-9 | PROPOSED |
| K3 모집단 | RETAINED | 100만에서 두 배씩, 최대 800만 | N-1 | PROPOSED |
| K4 a 맞춤 | RETAINED | 0.0005 | 감사 B4-④ | PROPOSED |
| K5 반복 수 | MODIFIED | S 크기 1,000 / 시나리오 300<br>C 크기 2,000 / 검정력 1,000 / D3 1,000 / 민감도 1,000·2,000<br>V 크기 2,000 / 검정력 1,000 / D3 1,000 | 크기 셀 집합 통일 | PROPOSED |
| K6 부트스트랩 | RETAINED | S 999, C·V 2,000 (대안: 모두 2,000) | 감사 B4-⑦ | PROPOSED |
| K7 관문 사건 수 | RETAINED | 60 (근거 없음 명시) | U10 = 관문일 때만 | PROPOSED |
| K8 FAILED 처리 | MODIFIED | 크기에서 PASS, 검정력에서 not-PASS. FAILED > 1%면 허용 불가. INCONCLUSIVE_SAMPLE은 둘 다 not-PASS | 감사 B4-② | PROPOSED |
| K9 후보와 정의 | MODIFIED | 11개(DM_NW40 포함)와 `uncertainty_methods` 정의(비순환 MBB, type 7 분위수) | V22-1, B5 | PROPOSED |
| K10 민감도 과정 | MODIFIED | X01~X08, X06은 길이당 1셀, 맞춤 없음, 귀무 없음 | NEW-4, B8 | PROPOSED |
| K11 계산 상한 | MODIFIED | 파일럿 뒤 사용자가 정함. C11이 비교 | B7 | UNRESOLVED |
| K12 셀 목록 | MODIFIED | 제외 전 완전 목록 + 역할. SHA-256이 계획 해시에 포함 | V22-5 | UNRESOLVED |
| **K13 (NEW)** 고정 시작 행 | NEW | 253 | U20 = fixed_onset일 때만 | PROPOSED |
| **K14 (NEW)** 그룹 | NEW | 정보, 과정 계열(AR / RS), D | V22-18. R3이면 통합 그룹 | PROPOSED |
| **K15 (NEW)** 정밀도-크기 연결 | NEW | φ(z_{1−α})·\|참값 − m\| / SE_win ≤ τ/2 | V22-9 | PROPOSED |
| **K16 (NEW)** 승인 파일 | NEW | `experiments/phase8c/sim_approvals.json`(승인 때만 생성). 실행, T7 흉내, 파일럿 항목 형식 | V22-14. S2 파일은 쓰지 않음 | PROPOSED |
| **K17 (NEW)** 파일럿 정책 | NEW | "pilot" 시드 공간, 시간·연산 수만 기록, 운영 특성 없음, 별도 승인 | V22-19 | PROPOSED |

## 3. 결정 순서 (권장, 승인 아님)

1. U10, U19: 고정 길이로 정하면 관문 관련 항목(K7, U19)은 not_applicable이 된다.
2. U3, U5, U6 (L1, L2)
3. U1, U2, U17: 크기 기준. U2는 R2/R3과 통합 여유를 정한 뒤에.
4. U4, U4b, U8
5. U20, K13
6. U9, U11, K14 → K12 생성 조건 충족
7. U12, U15, U15b
8. U16과 하위 필드
9. U14, K10
10. U18, K1~K3, K15
11. K4~K9
12. U7로 우선순위 확인
13. K16, K17 → (별도 승인) 타이밍 파일럿 → K11
14. K12 셀 목록 생성과 커밋 → 실행 전 검증. READY_FOR_USER_APPROVAL이어도 실행 승인이 아니다.
