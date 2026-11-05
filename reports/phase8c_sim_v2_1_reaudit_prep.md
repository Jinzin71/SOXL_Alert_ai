DRAFT — FOR INDEPENDENT RE-AUDIT. 실행 승인 없음.

# P8C-SIM-v2.1 — 독립 재감사 준비 자료

작성: 2026-11-05 (UTC).
- 기준 커밋(변경 전): `504ac26`. 변경 후 커밋은 이 문서를 포함한 다음 커밋이다.
- 재현 명령: `git diff 504ac26..HEAD`
- 이번 작업 범위: 문서·설정 파일의 정합성 검토와 수정, 미결정 사항 분리, 감사 준비

**하지 않은 것**
- 시뮬레이션 실행
- 실제 데이터 접근
- 평가 계수기 생성·증가
- `sync-store`
- F~L 실행
- 승인 문구·토큰 생성

**존재 확인**
- `reports/phase8c_sim_v2_1_plan_audit.md`는 **존재하지 않는다**(확인함). 이 이름의 v2.1 감사는 아직 없다. 지금까지의 감사는 v2 사전 감사(`reports/phase8c_sim_v2_preflight_audit.md`)뿐이다.

## 1. 수정 파일 목록과 변경 전후

| 파일 | 변경 전 | 변경 후 |
|---|---|---|
| `reports/phase8c_option1_plan_draft.md` | 2절 "m의 근거와 값은 SIM-v2의 효과 크기 결과를 보고 정한다", 6절 "종료 규칙은 SIM-v2 결과로 정한다" | 둘 다 "SIM 실행 전 사용자 결정(v2.1 U3, U10)"으로 바꾸고 바꾼 사실을 본문에 표시. α(U1)·판정 형식(U4)도 실행 전 결정이라고 명시. 9절에 v2.1 대체와 단계 S/C 분리를 추가. 10절 각 항목에 U 대응 표시 |
| `reports/phase8c_review.md` | 8절 "SIM-v2 결과를 본 뒤 정할 것: m, α, 판정 형식…" | "SIM 실행 전에 정할 것(U1~U14). 길이만 사전 고정 규칙으로 정함"으로 수정, 수정 사실 표시 |
| `reports/phase8c_sim_v2_plan.md` | 대체 표시 없음 | 첫머리에 "대체됨: v2.1이 대체, 5절 3번 문장 효력 없음" 추가. **본문은 그대로** |
| `reports/phase8c_sim_v2_1_plan.md` | U10 "실행 전" 모호, U12 선택지에 평가 라벨 문제 표시 없음, U3·U5 제약 없음, 실행 전 검증 절 없음 | U10은 "SIM 실행 전(R3)". U12에 요구 조건(평가 라벨 미사용)과 선택지별 적합성 표시. 2.0절 신설(논리 제약, 실행 전 검증, 예상 상태 NOT_READY). U14 보완 제안 3가지. 7절 미해결 표에 8번(해소)·9·10번 추가 |
| `experiments/phase8c/sim_plan_v2_1.json` | 위와 같은 결함 | 의미상 변경만(키 단위 비교로 확인):<br>· `U10.meaning`, 최종 선택 4단계 문구 수정<br>· `U12.option_notes`, `U12.requirement` 추가<br>· `U14.proposed_clarifications` 추가<br>· `logical_constraints`, `pre_execution_validation`, `open_design_issues_for_reaudit` 추가<br>· **U 값은 하나도 채우지 않음**<br>· 줄 배치가 바뀌어 diff 줄 수는 크다 |
| `reports/phase8c_sim_v2_1_decision_status.md` (신규) | — | U1~U14 결정 상태표, U3·U5 구분, U9 사전 고정 규칙 제안, U12·U14 검토 |
| `reports/phase8c_sim_v2_1_reaudit_prep.md` (신규) | — | 이 문서 |
| `docs/PROGRESS.md` | — | 진행 항목 추가 |

**바꾸지 않은 것**
- 결정 기록(`reports/phase8c_decision_record.md`)
- v2 사전 감사 보고서
- v2 JSON
- T7 보호 파일 전부
- S2 연구 설정·승인·접근 기록

## 2. U1~U14 결정표

`reports/phase8c_sim_v2_1_decision_status.md` 1절 참조.

| 상태 | 항목 |
|---|---|
| FIXED | U13 (OFF) |
| PROPOSED | U14 (값은 제안), U8 (true 권고, 값은 null) |
| UNRESOLVED | U1~U12. U8은 값 null이라 여기에도 해당 |

## 3. 미해결 감사 항목 (실행을 막는 것)

| 번호 | 항목 | 근거 | 성격 |
|---|---|---|---|
| B1 | U1~U12와 U14 미정 | 사전 감사 F-2, F-13, F-3 | 사용자 결정 |
| B2 | 최종 선택 3단계의 크기 조건(점 추정)과 단계 S의 몬테카를로 오차 반영 규칙이 다름 | v2.1 7절 9번 | 설계 문제, 제안만 함 |
| B3 | U9·U11의 시나리오 집합 구성 미고정 | v2.1 7절 10번 | 사용자 결정 + 설계 |
| B4 | 제안 상수 확인: Bonferroni 0.05, FAILED 표시 1%, a 맞춤 허용 0.0005, 효과 맞춤 허용 2e-5, 단계별 반복 수, 사건 관문 60건 | v2.1 7절 4번 | 재감사 확인 |
| B5 | DM_NW40 추가 여부 | v2.1 7절 5번 | 재감사 결정 |
| B6 | 단계 S가 e\* 하나에만 의존 | v2.1 7절 6번 | 재감사 검토 |
| B7 | 계산량 추정 미검증 | v2.1 7절 7번 | 참고 |
| B8 | 국면 미관측 모델, κ·격동 비중 민감도 미포함 | U14 한계 | 사용자 판단 |
| B9 | T7 흉내 모델 OFF의 코드 강제 | 사전 감사 F-11 | 코드가 없어 NOT_VERIFIABLE. 규칙만 있음 |

## 4. 실행 방지 조건

`sim_plan_v2_1.json`의 `pre_execution_validation`에 다음 검사가 정의돼 있다. 하나라도 어긋나면 거부한다.

1. U13을 뺀 모든 U 값이 null이 아닐 것
2. U13이 false이거나, 켰다면 커밋된 승인 기록이 있을 것
3. 논리 제약을 만족할 것: e\* > m(m = 0이면 e\* > 0), U12가 평가 라벨을 쓰지 않을 것, U8 참이면 최종값 = 선택값
4. 계획 JSON과 그 SHA-256이 커밋돼 있을 것
5. 코드 커밋이 계획 커밋보다 뒤일 것
6. 실행 승인 기록이 있을 것

**현재 예상 상태: NOT_READY.** 1번이 어긋난다(U 값 13개가 null).
- 기본값은 채우지 않았다.
- 모든 조건이 갖춰지면 상태는 READY_FOR_USER_APPROVAL이 된다. 그래도 그것은 실행 승인이 아니다.
- 실행 코드는 아직 없으므로, 이 검사의 동작 자체는 확인할 수 없다(NOT_VERIFIABLE).

## 5. 보호 파일 불변성 (읽기 전용 검사)

| 검사 | 결과 |
|---|---|
| T7 기록 4개의 SHA-256 대 S2 참조값 | 모두 일치: 결과 `92f3a176…`, LOCK `a9ba434b…`, 등록 `8cc86eb4…`, 카드 `66066cbb…` |
| T7 결과 판정 필드 | FAIL / withhold adoption / NOT_GRANTED / `REG-4bb43ef43d6d4636` |
| T7 lock·결과 커밋 | 각 1개(`a11df63`, `a849979`) |
| Phase 8B(`1b66941`) 이후 변경 없음 | `experiments/oos/`의 결과·LOCK·등록·superseded 등록, 카드, 두 프로토콜, `config/default.yaml`, `final/oos.py`, `research/periods.py`, 두 저장소 manifest, `reports/oos_final_report.md` |
| 이번 작업에서 변경 없음 | `config/studies/S2.yaml`, `experiments/S2/approvals.json`(A~D 승인, E 보류), `experiments/S2/access_log.jsonl`, 결정 기록, v2 사전 감사, v2 JSON |

이 검사는 기록 파일의 해시와 필드만 읽었다. 원본 평가 데이터에는 접근하지 않았고, 재평가하지 않았다.

## 6. 데이터·시뮬레이션·계수기·sync-store

| 항목 | 결과 |
|---|---|
| 실제 시장·개발·평가 데이터 접근 | **없음.** 데이터 로더 호출 없음, 시험 실행 없음 |
| OOS 저장소 생성·수정·읽기 | **없음.** 저장소 폴더 수정 시각이 원래 동기화 시각 그대로(개발 2026-11-04T02:20:06, OOS 2026-11-05T00:43:38) |
| 평가 저장소 | **없음** |
| 시뮬레이션 실행 | **없음** (v2·v2.1 모두. 코드도 없음) |
| 평가 계수기 | **변화 없음.** S2 접근 기록은 1줄(`development_unblock_recorded`)뿐이고 `sample_gate` 호출 0회. S2 등록·LOCK·결과 파일 없음 |
| `sync-store` | **실행하지 않음** (금지 유지, E 보류) |
| 실데이터 회귀 시험 12개 | 실행하지 않음, 계속 미확인 |
| 승인 문구·토큰 | 생성하지 않음 |

## 7. 재감사자에게 요청할 확인

1. 1절의 문서 수정이 값을 정하지 않고, 충돌 문장만 바꿨는가
2. JSON의 의미상 변경이 1절 목록과 같은가(키 단위 비교)
3. 실행 방지 조건이 모든 U 항목과 논리 제약을 덮는가
4. B2·B3의 설계 문제와 제안이 타당한가
5. B4의 제안 상수가 적절한가
6. 결정 상태표의 권장안이 근거와 함께 제시됐고, 확정값처럼 쓰이지 않았는가
