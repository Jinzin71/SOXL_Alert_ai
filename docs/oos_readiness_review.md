# 최종 OOS 실행 준비성 검토 (2026-11-05)

범위: `docs/oos_protocol.md`, `src/soxl_alert/final/oos.py`, CLI, 설정, `data/store_manifest.json`(메타데이터만), 테스트.
**최종 OOS의 행·레이블·통계는 읽지 않았고, 평가·등록 명령도 실행하지 않았다.** 등록된 승인 문구는 사용하지 않았다.
동작 확인은 합성 데이터(자체 봉인 구간)로만 했다: `experiments/oos_review/guards_demo.py`와 출력 `guards_demo_output.json`.
연도별 안정성은 개발 구간 결과(Phase 5 외부 예측 2016~2023)로만 계산했다.

결론: **NOT READY — FIXES REQUIRED.** 현재 등록(`experiments/oos/registration.json`)은 아래 수정 뒤 폐기(대체 기록)하고 다시 등록해야 한다.

## A. 검토 결과

### 1. OOS 기간

| 항목 | 판정 | 근거 |
|---|---|---|
| 2024~2026 포함 | PASS | 평가 행 = `final_oos_rows`(2024-01-02부터) 중 3일 라벨이 확정된 행. 2026은 일부 |
| 2026 최신 거래일까지 포함 | **FAIL** | 저장소 동기화 2026-11-04 02:20 UTC, 상류 마지막 성공 2026-11-03 20:36 UTC(장 마감 전이라 11-03 막대는 부분 막대로 제외). 마지막 완전 막대 2026-11-02 → 3일 라벨이 확정되는 마지막 행은 2026-10-28(달력 계산). 11-03·11-04 막대는 없다. 프로토콜에 종료일이 명시되어 있지 않다 |
| 학습·OOS 경계 분리 | PASS | 개발 행은 라벨 끝 + 엠바고 5일 < 2024-01-02(마지막 개발 행 2023-12-14). 2023-12-15~12-29 행은 어디에도 쓰지 않음. OOS 초기 행의 Feature는 2023년 막대를 쓰지만 과거 정보라 정상 |
| OOS 행을 읽기 전에 lock 생성 | **FAIL(부분)** | `evaluate()` 안에서는 lock → `final_oos_rows` 순서다. 그러나 CLI가 `build_dataset(cfg)`를 승인 확인·lock **이전에** 호출해 원시 OOS 행이 메모리에 적재된다(평가 계산은 없음) |
| 허용 파일 밖의 OOS 접근 경로 | **FAIL(구조)** | `FINAL_EVALUATION_TOKEN`·`final_oos_rows`는 두 파일에만 있다(테스트 강제). 그러나 `build_dataset`가 OOS 행을 포함한 전체 표를 모든 호출자에게 돌려주고, `load_source`도 원시 전체를 준다. 연구 코드의 봉인은 `dev_mask` 사용, 실행 중 날짜 검사, OOS 교란 불변성 테스트라는 **관례·검사**에 의존한다 |

### 2. 연도별 조건

| 항목 | 판정 | 근거 |
|---|---|---|
| 2024·2025 표본·이벤트 수 계산 | PASS | `by_year`에 일수·사건 수가 기록됨 |
| 표본 부족 처리 (INSUFFICIENT_SAMPLE) | **FAIL** | 없음. 사건 0이면 lift가 None → 실패로 처리되고, 사건이 적어도 점추정 lift > 1만 본다 |
| 적은 이벤트에서의 불안정성 | **FAIL(위험 큼)** | 개발 구간(연 19~37건)에서 연내 블록 부트스트랩 lift 90% 구간이 넓다(예: 2020 1.73~5.89). 성능이 양호한 해(lift 약 2~3)에서는 P(lift ≤ 1) ≈ 0이지만, 경계에 가까운 해에서는 크다: 2022(19건) 0.34, 2023(23건) 0.04. 252일 이동 창 84개 중 4.8%가 lift ≤ 1 |
| 전체 평가의 필수 조건으로 작동 | PASS | 기준 4는 합격 판정 `all()`에 포함됨 |
| 사후 완화 불가 | **FAIL(미규정)** | 기준 자체는 코드와 해시로 고정됐다. 그러나 표본 부족 시 판정 규칙이 없어 결과를 본 뒤 해석 논쟁의 여지가 있다 |
| 참고 | — | 사용자 요약의 "전체 OOS PR-AUC lift > 1"은 등록 기준과 다르다. 등록 기준 1은 더 엄격한 "PR-AUC − naive의 90% 구간 하한 > 0 + Holm p < 0.05"다 |

### 3. 실시간 운영 전 조건 (프로토콜 문구)

| 항목 | 판정 | 근거 |
|---|---|---|
| OOS 통과 ≠ 실시간 운영 승인 | PASS | 9절 "자동 승인하지 않는다" |
| 과거 단일 시장 경로 | PASS | 7절 "단일 기간" |
| 별도 전향적 검증 필요 | PASS | 7절 "운영 채택은 전향적 검증을 조건으로" |
| 전향적 검증 기간·성공 조건을 OOS 전에 확정 | **FAIL** | 9절은 "결과 보고와 함께 전향적 검증 계획을 별도로 제시"라고 되어 있어, OOS 결과를 본 뒤 정하게 되어 있다 |
| 실제 운영은 별도 승인 | PASS(약함) | "별도 승인"은 있으나 결과 JSON에 명시 필드가 없다 |
| 방향 없는 대형 변동 경보 | PASS | 1절·7절, 엔진 출력의 방향 필드 |

### 4. 1회 실행 보호 (합성 데이터로 확인)

| 항목 | 판정 | 근거 |
|---|---|---|
| 승인 문구 정확히 일치해야 실행 | PASS | `preflight` 비교(테스트 있음) |
| 잘못된 문구면 OOS를 읽지 않음 | **FAIL(부분)** | `evaluate()`는 봉인 행을 읽지 않음(데모 확인). 그러나 CLI 경로에서는 확인 전에 원시 OOS가 적재됨(1번과 같은 원인) |
| 카드·코드·설정·프로토콜·manifest 해시 검증 | **FAIL(범위 부족)** | 평가가 실제로 불러오는 모듈 27개 중 14개와 지연 로드되는 `alerting/rates.py`가 해시 밖이다: `research/periods.py`(봉인 함수), `features/dataset.py`, `data/loader.py`, `data/calendar.py`, `validation/splits.py`, `validation/evaluate.py`, `agents/adjudicate.py`, `config.py`, `indicators/*`(6개). `config/label_scenarios.yaml`(라벨 정의)·`data/manifest.yaml`·`requirements-lock.txt`·설치된 패키지 버전도 해시 밖이다 |
| git이 깨끗하지 않으면 거부 | PASS | 데모: 추적 안 된 파일 하나로 거부 |
| 평가 시작 전 lock 생성 | PASS(부분) | `evaluate()` 안에서 봉인 행 읽기 전 배타적 생성. CLI 적재 순서는 위와 같음 |
| 실패 후 재실행 차단 | PASS | 데모: 계산 중 오류 → lock 남음 → 재실행 거부 |
| 재등록·lock 제거 우회 | **FAIL** | 데모: (a) lock을 지우면 재실행 가능, (b) 평가 뒤 등록 파일을 지우고 재등록하면 새 문구로 재실행 가능, (c) lock·결과 삭제를 커밋해도 재실행 가능(git 이력 미확인) |
| OOS 접근이 승인된 평가 프로세스로 한정 | **FAIL(구조)** | 1번 "허용 파일 밖 경로"와 같은 원인 |

## B. 실행 전 반드시 해결할 문제 (우선순위)

1. **원시 OOS 데이터가 승인·잠금 전에 적재되고, 연구 코드 전반에서 접근 가능하다.** 기본 데이터셋을 봉인형으로 바꾸고, 평가기만 토큰으로 전체를 받게 한다.
2. **해시 범위가 평가 코드 전체를 덮지 않는다.** 패키지 전체·라벨 정의·데이터 manifest·의존성 고정까지 등록한다.
3. **1회 실행 우회 경로가 있다.** lock을 즉시 커밋하고, git 이력에 OOS lock·결과·등록이 있었으면 거부한다.
4. **OOS 종료일이 프로토콜에 명시되지 않았고, 최신 거래일이 빠져 있다.** 종료일을 명시하고, 평가기가 그 범위를 단언하게 한다(재동기화할지 결정 필요).
5. **연도별 조건에 표본 부족 규칙이 없다.** INSUFFICIENT_SAMPLE → INCONCLUSIVE(HOLD) 규칙과 최소 표본을 OOS 전에 고정한다.
6. **전향적 검증의 기간·성공 조건이 OOS 결과 뒤에 정해지게 되어 있다.** OOS 전에 등록한다.
7. 결과 JSON에 운영 승인이 아님을 명시하는 필드가 없다.

## C. 권장 수정안 (사용자 승인 후 적용; 기준 관련 항목은 제안일 뿐)

1. **봉인형 데이터셋** — `src/soxl_alert/features/dataset.py`, `research/periods.py`, `final/oos.py`, `cli.py`
   - `build_dataset(cfg)`는 원천 시계열을 OOS 시작일 이전으로 잘라 Feature·라벨을 만든다(개발 행은 바뀌지 않음, Phase 6 파이프라인 불변성으로 이미 확인). `build_dataset(cfg, sealed_token=...)`만 전체를 만든다.
   - CLI `oos-evaluate`: `preflight` → lock 생성·커밋 → 그 뒤에 전체 데이터셋 구축 순서로 바꾼다.
   - 경보 엔진은 `oos_evaluated: true` 이후에만 전체 데이터를 쓴다.
   - 테스트: 기본 데이터셋에 OOS 날짜 행이 없음, 잘못된 문구일 때 데이터 로더가 호출되지 않음(감시 함수), 개발 행·모델 지문 불변.
2. **해시 범위 확대** — `final/oos.py`의 `hashes()`
   - `src/soxl_alert/**/*.py` 전체, `config/*.yaml`, `data/manifest.yaml`, `data/store_manifest.json`, `requirements-lock.txt`, `pyproject.toml`을 해시한다.
   - 실행 시 설치된 numpy·pandas·scikit-learn·lightgbm·xgboost·optuna 버전이 lock 파일과 같은지 확인한다.
   - 테스트: 해시 대상이 평가가 불러오는 모든 모듈을 포함, 라벨 정의 파일 변경 시 거부.
3. **1회 실행 강화** — `final/oos.py`
   - lock을 만든 직후 `git add/commit`(OOS 읽기 전)한다.
   - `preflight`와 `register`는 `git log --all -- experiments/oos/LOCK experiments/oos/result.json`에 이력이 하나라도 있으면 거부한다.
   - 재등록은 기존 등록을 `registration_superseded_<n>.json`으로 보존할 때만 허용하고, 평가 이력이 있으면 금지한다.
   - 테스트(합성, 임시 git 저장소): lock 삭제 커밋 후 재실행 거부, 평가 후 재등록 거부, 충돌 후 재실행 거부.
   - 한계: 원격 이력을 강제로 덮어쓰는 수준의 의도적 우회는 막지 못한다. 원격 브랜치 이력이 감사 근거다.
4. **OOS 종료일 명시** — `docs/oos_protocol.md`, `final/oos.py`
   - 선택 1: 현재 저장소를 유지한다(OOS 행 2024-01-02~2026-10-28, 마지막 완전 막대 2026-11-02).
   - 선택 2: `sync-store`로 최신 막대(현재 2026-11-04)까지 받은 뒤 고정한다(종료 행은 동기화 후 달력으로 계산).
   - 평가기는 첫·마지막 OOS 행 날짜가 등록값과 같은지 단언한다.
5. **표본 부족 규칙(제안, OOS 전 고정 필요)**
   - 연도별: 사건 ≥ 20건이고 관측일 ≥ 200일이면 판정 대상이다. 미달이면 그 연도는 INSUFFICIENT_SAMPLE이다.
     - 근거: 개발 연도 사건 19~37건, 기대 약 30건/년. 20건 미만에서는 lift 구간이 매우 넓다.
   - 전체: 사건 ≥ 50건이면 판정 대상이다(사전 추정 약 85건).
   - 최종 판정은 PASS / FAIL / INCONCLUSIVE 셋이다.
     - INSUFFICIENT_SAMPLE은 통과로 보지 않는다.
     - 다른 기준이 모두 통과하고 표본 부족만 남으면 INCONCLUSIVE(HOLD)다. 성능이 나쁘다고 단정하지 않는다.
     - 표본이 충분한데 기준 실패면 FAIL이다.
   - 연도별 조건은 점추정 lift > 1 그대로 둔다(기준을 엄격하게 바꾸지 않음).
6. **전향적 검증 사전 등록(제안)** — 새 문서 `docs/prospective_protocol.md`, OOS 등록 해시에 포함
   - 기간: 데이터 고정일 다음 거래일부터 최소 12개월, 그리고 사건 60건 이상이 될 때까지. 최대 24개월.
   - 방식: 고정 엔진이 매 거래일 18:00 ET 뒤 경보를 내고, 다음 거래일 개장 전에 결과 파일을 해시 체인으로 커밋한다(사후 수정 방지).
   - 성공 조건: OOS와 같은 기준 1~3, 연도 대신 6개월 구간별 lift > 1(구간별 사건 ≥ 20, 미달 시 INCONCLUSIVE), 두 기준선 비교 보고.
   - 기간 중 모델·임계값 변경 금지. 운영 여부는 그 뒤 별도 승인.
7. **결과 문구** — `final/oos.py` 결과에 `"operational_approval": "NOT GRANTED — separate approval required"`, `"model_type": "non-directional large-move alert"`, `"evidence_scope": "single historical path 2024-01-02..<종료일>"`을 추가한다.

## D. 변경 사항

- 신규: `docs/oos_readiness_review.md`(이 문서), `experiments/oos_review/guards_demo.py`, `experiments/oos_review/guards_demo_output.json`.
- 등록·해시 대상 파일, 평가 기준, 코드는 **수정하지 않았다.** 현재 등록은 그대로 유효하다. 다만 C의 수정을 적용하면 해시가 바뀌어 다시 등록해야 하며, 새 승인 문구는 그때 만든다.

## E. 최종 상태

**NOT READY — FIXES REQUIRED**
