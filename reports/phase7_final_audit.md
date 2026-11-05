# Phase 7 — 최종 감사와 연구 종료 기록

작성: 2026-11-05. 브랜치 `ccr-05dd63a9-lbkkfr`, 감사 시작 시점 HEAD `7ffc620` (원격과 같음).

**이번 작업은 기존 연구의 감사와 문서화다.** 새 모델 채택이나 운영 승인 절차가 아니다.
OOS 평가는 다시 실행하지 않았다. 판정, 모델, 임계값도 바꾸지 않았다.

## 0. 결론

| 항목 | 값 |
|---|---|
| 최종 OOS 판정 | **FAIL** (등록 기준 2: ECE 0.0682 > 0.05) |
| 운영 추천 | **HOLD** (`operational_recommendation: "withhold adoption"`) |
| 운영 승인 | **NOT_GRANTED** |
| 전향적 검증 | **시작하지 않음.** 등록 규칙상 FAIL이면 시작 대상이 아니다(`docs/prospective_protocol.md` 1절) |
| 모델 `T7-F6-20261104T235208Z` | 실패한 연구 모델로 보존. 수정하지 않음 |
| OOS 결과 불변성 | 확인(1절) |
| MTS 진단 | PASS — 지표 정의 일치(`reports/mts_diagnostic_report.md`). 판정과 무관 |

**한 줄 요약:**
- 순위 성능(PR-AUC, 상위 경보 정밀도)은 naive와 사전 등록 기준선보다 분명히 좋았다.
- 확률 보정 기준(ECE)은 실패했다. 그래서 등록 규칙대로 판정은 FAIL, 추천은 HOLD다.

## 1. OOS 결과 불변성 감사

### 1.1 파일

| 파일 | 커밋 수 | 마지막 커밋 | 지금과 커밋 시점 blob | 그 뒤 변경 |
|---|---:|---|---|---|
| `experiments/oos/result.json` | 1 | `a849979` | 같음 (`f7a1322…`) | 없음 |
| `experiments/oos/LOCK` | 1 | `a11df63` | 같음 (`15cd57d…`) | 없음 |
| `experiments/oos/registration.json` | 4 | `4639c0d` (승인 발급) | 같음 (`5c6f37f…`) | 없음 |
| `models/registry/T7-F6-20261104T235208Z/card.json` | 1 | `afe89b7` | 같음 (`343328a…`) | 없음 |

- `result.json` SHA-256: `92f3a176e6e34bc627ab518effd8bfda58ec21959d42daddce81effea962a2c8`
- `LOCK` 내용: `{"started_utc": "2026-11-05T00:49:02+00:00", "registration_id": "REG-4bb43ef43d6d4636"}`
- `registration.json`의 4개 커밋은 다음과 같다. 모두 lock 이전이다.
  - `d1015d9`: 첫 등록
  - `08ac706`: 보호장치 수정 때 superseded로 보존
  - `7d47575`: 새 등록
  - `4639c0d`: 승인 SHA-256 기록
- 결과 파일의 판정 필드는 커밋 당시 그대로다:
  - `final_verdict: FAIL`
  - `operational_recommendation: withhold adoption`
  - `operational_approval: NOT_GRANTED`
  - `status: COMPLETE`
- 등록 ID `REG-4bb43ef43d6d4636`이 결과, lock, 등록 파일에서 모두 같다.

### 1.2 등록 이후 바뀐 것

`git diff 7d47575 HEAD`의 범위는 `src`, `config`, `pyproject.toml`, `requirements-lock.txt`, `data`, 두 프로토콜, `models`다.
그 안에서 바뀐 파일은 세 개뿐이다.

| 파일 | 변경 | 판정 영향 |
|---|---|---|
| `config/default.yaml` | `research.oos_evaluated: false → true` (`cc5fff0`, 프로토콜 9절이 정한 결과 뒤 커밋) | 없음 |
| `src/soxl_alert/cli.py` | `oos-report` 명령 추가 (`7ffc620`) | 없음 |
| `src/soxl_alert/reports/oos_report.py` | 커밋된 기록만 읽는 보고서 생성기, 신규 (`7ffc620`) | 없음 (평가를 실행하지 않음) |

모델 카드, 임계값, Feature, 라벨 설정, 합격 기준, 표본 규칙, 두 데이터 manifest, 의존성은 바뀌지 않았다.

**이번 Phase 7 커밋에서 바꾼 것은 하나다.**
- 등록 hash가 가리키는 문서 `docs/oos_protocol.md`에 최종 상태 기록(머리말 인용문과 10절)을 덧붙였다.
- 1~9절 원문은 그대로 두었다.
- 등록 hash `8996860f…`는 커밋 `7d47575`판과 일치한다(이번 감사에서 확인).
- `docs/prospective_protocol.md`는 바꾸지 않았다(hash `a652c07b…`).

### 1.3 커밋 연결 (시간순, UTC)

| 커밋 | 시각 | 내용 |
|---|---|---|
| `7d47575` | 00:46:26 | 등록 `REG-4bb43ef43d6d4636` (승인 문구 없음, OOS 미개봉) |
| `4639c0d` | 00:48:51 | 승인 문구 발급 (등록 파일에 SHA-256 `ff180e4c…`만 기록) |
| `a11df63` | 00:49:02 | 평가 lock 커밋 (이 뒤에 처음으로 OOS 데이터 로딩) |
| `a849979` | 00:49:43 | 결과 커밋 (평가 종료 00:49:03), 판정 FAIL |
| `cc5fff0` | 00:51:38 | `research.oos_evaluated = true` |
| `7ffc620` | 00:53:15 | 기록에서 생성한 보고서 `reports/oos_final_report.md` (재실행 없음) |

lock과 결과 커밋은 각각 하나뿐이다. 평가는 1회만 실행됐다.

### 1.4 재평가·재등록·재발급 차단 (이번 감사에서 다시 확인)

| 시도 | 결과 |
|---|---|
| `O.evaluate(...)` | 거부: "config says the final OOS has already been evaluated" |
| `O.register(...)` | 거부: "the final OOS has already been evaluated" |
| `O.issue_approval(...)` | 거부: "the final OOS evaluation has already been run" |

- 세 호출 모두 데이터를 읽기 전에 거부됐다. 작업 트리에 파일이 생기지 않았다.
- 설정 플래그를 되돌려도 막힌다. git 이력에 lock과 결과가 남아 있어 이력 검사가 거부한다(`tests/test_oos_guards.py`, `test_rerun_refused_after_lock_or_result_deletion`).
- 의도적 관리자 우회(원격 이력 강제 덮어쓰기, 평가 코드 직접 수정)는 코드로 막을 수 없다. 원격 브랜치 이력이 감사 근거다(`docs/oos_protocol.md` 8절).

## 2. 최종 모델 성능 (OOS 2024-01-02 ~ 2026-10-29, 710일, 사건 96, 기저율 0.135)

출처는 `experiments/oos/result.json`이다. 다시 계산한 값은 없다.

### 2.1 강점

| 항목 | 값 |
|---|---|
| PR-AUC | T7 **0.326**, naive 0.135, rule_vol 0.246 |
| PR-AUC lift (기저율 대비) | **2.41** |
| PR-AUC 차이 (T7 − naive) 90% 블록 부트스트랩 구간 | **0.127 ~ 0.300**, Holm 보정 p < 1/2,000 → 기준 1 통과 |
| PR-AUC 차이 (T7 − rule_vol, 사전 등록) 90% 구간 | 0.034 ~ 0.153 (0을 넘음) |
| 15% 목표 경보율에서 precision | **0.433** (90% 구간 0.325 ~ 0.576) |
| precision lift | **3.20 × 기저율** → 기준 3 통과 (≥ 1.5) |
| 단계별 precision | HIGH ALERT 0.488 (41일), WARNING 0.316 (19일), WATCH 0.191 (89일) — 단계 순서가 지켜짐 |
| 2024 / 2025 PR-AUC lift | **2.58 / 3.00** → 기준 4 통과 (각 사건 30 / 37, 표본 판정 OK) |
| 사전 등록 기준선(고변동 순위) 대비 precision 차이 90% 구간 | **0.217 ~ 0.481** (기준선 precision 0.098) |
| ROC-AUC | 0.698 |

### 2.2 한계

| 항목 | 값 | 의미 |
|---|---|---|
| ECE | **0.0682 > 0.05** | 기준 2 실패. 판정 FAIL의 직접 원인 |
| 보정 기울기 / 절편 | 0.73 / 0.19 | 확률이 실제보다 퍼져 있음(높은 점수 과대, 낮은 점수 과소) |
| Brier skill (naive 대비) | 0.0386, 90% 구간 **−0.0019 ~ 0.1023** | 점 추정은 기준 통과. 구간 하한이 0 바로 아래라 확률 예측 개선은 불확실 |
| 실현 경보율 | **8.45%** (60일) vs 목표 15% | 개발 구간 점수 분포로 고정한 임계값이 OOS에서 덜 울림. 재조정하지 않았음(프로토콜) |
| recall | 0.271 | 사건 4개 중 3개는 경보 없이 지나감. 사건 묶음 54개 중 25.9% 포착 |
| 2026 (부분 연도) | lift 1.59, 사건 29 | 서술만. 2024~2025보다 약함 |
| 저변동 순위(사후 민감도) 대비 | precision 차이 구간 −0.139 ~ 0.284 | 0을 포함. 판정에 쓰지 않는 사후 비교지만 우위는 확인되지 않음 |
| 개발 구간 2022~2023 불안정 | lift 1.05 / 1.29, 보정 기울기 −0.08 / 0.11 (`docs/phase6_rate_study.md` 5절) | 분포 이동 시 성능이 크게 흔들릴 수 있다는 신호. 사전에 해석 위험으로 기록 |
| 근거 범위 | 단일 과거 시장 경로 (`evidence_scope: SINGLE_HISTORICAL_MARKET_PATH`) | 다른 시장 경로에서의 성능은 알 수 없음 |
| 모델 유형 | 방향 없는 대형 변동 경보 (`DIRECTIONLESS_LARGE_MOVE_ALERT`) | 급등인지 급락인지 말하지 않음. 방향성 모델은 Phase 5에서 모두 기각 |

### 2.3 결론

- **순위 성능은 긍정적이다.** 큰 변동이 오기 전 날들을 다른 날보다 높게 매기는 능력은 OOS에서도 naive, 사전 등록 기준선, rule_vol을 넘었다.
- **확률 보정 기준은 실패했다.** 확률 값을 그대로 믿을 수 없다. Brier skill도 불확실하다.
- **등록 규칙에 따라 판정 FAIL, 추천 HOLD, 운영 승인 NOT_GRANTED.** FAIL을 PASS나 운영 승인으로 해석하지 않는다.
- 순위 성능이 좋았다는 사실을 근거로 보정만 고쳐 이 OOS로 다시 판정하는 일은 하지 않는다. OOS를 보고 고친 모델이 되기 때문이다.

## 3. 계획서 Phase 7 감사 항목 (`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`)

### 3.1 깨끗한 환경 테스트

| 환경 | 결과 |
|---|---|
| 프로젝트 `.venv` (Python 3.13.18) | 206 passed, 7 skipped (MTS 진단, 기본은 건너뜀) |
| `requirements-lock.txt`만으로 새로 만든 가상환경 (시스템 패키지 없음, `uv venv` + lock + `-e . --no-deps` + pytest·ruff·pillow) | **206 passed, 7 skipped** |
| 같은 새 환경, `SOXL_RUN_MTS_DIAGNOSTIC=1 tests/test_vendor_chart.py` | 7 passed |
| `uv pip check` (새 환경) | 29개 패키지 호환 |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |

테스트 실행 뒤 git 작업 트리에 바뀐 파일은 없었다(테스트가 저장소 파일을 쓰지 않음).

### 3.2 누수

다음 검사가 모두 통과한다. 결함 주입 검증 6종은 Phase 2에 기록했다.

- `tests/test_no_lookahead.py`
- `test_features.py` (확정 시각 `available_at ≤ 18:00 ET`)
- `test_periods_splits.py` (purge, embargo)
- `test_phase5.py` (Feature 정렬 재현 테스트)
- `test_phase6_freeze.py` (OOF, 라벨 경계)
- `test_two_stores.py`, `test_oos_guards.py` (봉인, 단일 실행)

OOS 기간은 평가 전까지 모든 로더에서 봉인돼 있었다. 다음 어디에도 OOS를 쓰지 않았다.

- 모델 학습, Feature 선택
- Optuna 최적화
- 라벨·경보 임계값, 보정
- 모델 선택

**지금은 봉인이 풀려 있다**(`oos_evaluated: true`). 로더가 2024 이후 행을 돌려준다. 따라서 OOS 재사용 금지(5절)는 현재 절차로만 지켜진다. 코드 수준 보호장치는 5.3절에 제안으로 남긴다.

### 3.3 의존성

- `requirements-lock.txt`가 정확한 버전을 고정한다.
  - numpy 2.5.4, pandas 3.1.0, scikit-learn 1.9.1, optuna 5.0.0 등 29개
- 잠금 파일만으로 만든 환경에서 같은 테스트 결과가 나왔다(3.1).
- 설치 승인 기록은 `docs/PROGRESS.md`에 있다(scikit-learn, 트리 모델, Optuna).

### 3.4 비밀정보

- 추적 파일과 전체 git 이력에서 API 키·토큰·개인키·계좌번호 패턴을 찾지 못했다.
- 저장소에 `.env`는 없다(`.env.example`만 있음).
- 주문·계좌 연동 코드는 없다.
- 승인 문구는 이렇게 처리됐다.
  - 유효했던 문구(`REG-4bb43ef43d6d4636`)는 SHA-256만 기록됐다.
  - 예외가 하나 있다. 보호장치 수정 전 첫 등록 `registration_superseded_1.json`에 그때 형식의 문구 `APPROVED-OOS-7cf9b63d70ec`가 평문으로 남아 있다.
    - 이 문구는 superseded 등록의 것이라 지금 평가기가 받지 않는다. OOS는 이미 평가됐으므로 쓸 곳도 없다.
    - 보존 원칙에 따라 파일을 고치지 않고 기록만 한다.

### 3.5 로그

- 다음 실행 기록이 Git에 있다.
  - Phase 4·5 에이전트 원문(`experiments/agent_debate`, `experiments/phase5/*/agents/*.json`)
  - 실험 로그 `experiments/experiment_log.csv`
  - Phase 6 실행 기록
- 다음은 로그에 들어 있지 않다.
  - 개인 이메일, 비밀번호, 토큰
- 경로 문자열(`/home/user`)이 `experiments/oos_review/guards_demo.py`와 `requirements-lock.txt` 주석에 한 번씩 있다. 민감 정보는 아니다.

### 3.6 데이터 라이선스

- 원본 가격 데이터(Yahoo 등)는 Git에 올리지 않는다(`data/raw/*`, `data/processed/*`는 `.gitignore`).
- 추적되는 데이터는 출처·체크섬 기록과 테스트 fixture뿐이다.
  - 체크섬 기록: `data/manifest.yaml`, `data/store_manifest.json`, `data/store_manifest_oos.json`
  - 사용자 제공 MTS 스크린샷 1장
  - 사용자 제공 QQQ 주간 CSV와 통합문서 모드 시트 등 작은 파일
- `docs/data_sources.md`의 "라이선스·보안" 절과 일치한다.
- 원본이 없는 환경에서는 실데이터 테스트를 건너뛴다.

### 3.7 재현 명령과 모델 버전

- 재현 명령은 `README.md`(이번에 갱신)와 각 Phase 문서에 있다.
- 모델 버전 `T7-F6-20261104T235208Z`, 카드 `models/registry/T7-F6-20261104T235208Z/card.json`.
  - 로지스틱 회귀 C = 1.4094, 변동성·거래량 Feature 10개, 보정 없음
  - 임계값 HIGH 0.18790 / WARNING 0.15247 / WATCH 0.10046 (r\* = 15%, 2021~2023 내부 OOF 743개)
- 개발 저장소 `eb9fce2`(manifest `07aaa2bc…`), OOS 저장소 `5dbaaeb`(manifest `67aa23d4…`).

## 4. MTS 진단 요약

자세한 내용은 `reports/mts_diagnostic_report.md`에 있다.

- E밴드, RSI, Signal, Sto %K/%D 6개 선 모두 정의된 공식이 가장 잘 맞았다(중앙값 오차 0.13~0.51).
- 차트 인쇄값 7개가 정확히 같았다.
- Stochastic의 큰 오차는 0~100 범위 밖으로 읽힌 픽셀 때문이다. 지표 문제가 아니다.
- **진단 결과는 OOS 판정, 모델, 임계값 변경에 쓰지 않았고, OOS를 다시 계산하지 않았다.**

## 5. 후속 연구 정책

### 5.1 정책 (이 연구에 적용, 확정)

1. **T7은 실패한 연구 모델로 보존한다.** 카드, 임계값, 결과 파일, 등록 기록을 고치거나 지우지 않는다.
2. **기존 OOS 기간(2024-01-02 ~ 2026-10-29)은 새 모델 평가에 다시 쓰지 않는다.**
   - 라벨 결과로 쓰인 2026-10-30 ~ 11-03 막대도 같다.
   - 이 기간의 결과로 새 모델의 성능을 주장하지 않는다.
3. **개선 작업은 별도 브랜치나 별도 실험 ID로만 한다.** 이 브랜치의 OOS 기록과 섞지 않는다.
4. **새 모델은 새 등록과 독립 데이터가 필요하다.** 다음을 모두 결과를 보기 전에 등록한다.
   - 새 모델 카드, 새 프로토콜, 새 hash 등록, 새 승인
5. **2026-11 이후 데이터만 새 연구나 전향적 검증의 후보다.**
   - 구체적으로는 2026-11-04 막대부터다.
   - 2026-11-02·11-03 막대는 OOS 마지막 라벨의 결과로 이미 쓰였다.
6. **새 계획과 성공 기준은 데이터를 보기 전에 사전 등록한다.**
7. **MTS 진단 결과는 판정·모델 선택과 분리한다.** 지표 정의 확인용으로만 쓴다.
8. **"FAIL이면 전향적 검증을 시작하지 않는다" 규칙을 완화하지 않는다.** T7의 전향적 검증은 시작하지 않는다.

### 5.2 새 연구 프로토콜 (제안만, 사용자 승인 전에는 아무것도 시작하지 않음)

T7 결과에서 배운 점을 새 연구로 가져가려면 다음이 필요하다. 아래는 제안일 뿐이고, 시작 여부와 내용은 사용자가 정한다.

- **목적 후보:** 순위 성능은 유지하고 확률 보정을 개선한 방향 없는 경보 모델.
  - 예: 보정 방식(Platt, isotonic)을 개발 구간 안의 내부 OOF로만 정하는 방식
- **데이터:**
  - 학습·선택: 2023-12-29까지의 개발 구간만
  - 평가: 2026-11-04 이후 새로 쌓이는 막대만
  - 기존 OOS 기간(2024~2026-10)은 학습에도 평가에도 넣지 않는다. 이미 결과를 본 기간이기 때문이다.
- **절차:**
  - 새 등록 ID, 새 승인, 새 lock
  - 기존 `docs/prospective_protocol.md`와 같은 수준의 hash chain 기록
  - 최소 기간·사건 수 규칙
- **합격 기준:** 새로 사전 등록한다. 기존 기준을 그대로 쓸지, 바꿀지도 결과를 보기 전에 정한다.
- 이 제안은 T7의 전향적 검증이 아니다. 기존 규칙의 예외도 아니다.

### 5.3 코드 보호장치 제안 (구현하지 않음)

- 봉인이 풀린 지금, 새 연구 브랜치에서 기존 OOS 기간을 실수로 학습에 넣는 것을 막는 장치가 없다.
- 제안: 새 연구를 시작할 때 연구 ID별 허용 기간을 설정에 등록하게 한다. 로더는 그 범위만 돌려주고, 2024-01-02 ~ 2026-11-03 행은 거부한다.
- 새 연구 시작과 함께 승인받아 구현한다.

## 6. 남은 위험

- **단일 경로:** OOS 결과는 2024~2026 한 번의 시장 경로에 대한 것이다.
- **보정 실패의 의미:** 경보의 상대 순위는 쓸모가 있었지만 확률 숫자는 믿을 수 없다. 이 모델의 경보를 실제 판단에 쓰면 안 된다(운영 승인 없음).
- **봉인 해제 상태:** 5.3절의 장치가 없는 동안 OOS 재사용 금지는 절차로만 지켜진다.
- **관리자 우회:** 원격 이력 덮어쓰기는 코드로 막을 수 없다. 이 문서와 원격 이력이 감사 근거다.

## 참조

- OOS 결과: `experiments/oos/result.json`
  - 커밋 `a849979`
  - SHA-256 `92f3a176e6e34bc627ab518effd8bfda58ec21959d42daddce81effea962a2c8`
- 등록 `experiments/oos/registration.json` (`7d47575`, 승인 `4639c0d`), lock `experiments/oos/LOCK` (`a11df63`)
- OOS 보고서 `reports/oos_final_report.md` (`7ffc620`), 프로토콜 `docs/oos_protocol.md`, 전향적 검증 `docs/prospective_protocol.md`
- MTS 진단 `reports/mts_diagnostic_report.md`
