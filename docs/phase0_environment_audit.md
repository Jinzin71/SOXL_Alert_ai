# Phase 0 — 실행 환경 및 커넥터 점검 (2026-11-04)

## 실행 환경

| 항목 | 상태 |
|---|---|
| 실행 위치 | Claude Code on the web (클라우드 컨테이너, 세션 종료 시 회수). 로컬 PC 연결 없음 |
| 저장소 | `Jinzin71/SOXL_Alert_ai` (private). 원격에 커밋·브랜치가 하나도 없는 빈 저장소였음 |
| 작업 브랜치 | `ccr-05dd63a9-lbkkfr` (main에는 커밋하지 않음). 빈 저장소라 이 브랜치가 첫 브랜치가 됨 |
| Python | 3.13.18, 프로젝트 가상환경 `.venv` (`uv venv --system-site-packages`) |
| 설치된 패키지 | 시스템: pandas 3.0.5, numpy 2.5.3, PyYAML 6.0.3. 가상환경: pytest 9.2.0(테스트용). **정정**: Phase 1의 `uv pip install -e .`가 가상환경에 numpy 2.5.4·pandas 3.1.0을 설치했고, 이후 모든 결과는 이 버전으로 만들어졌다. 현재 정확한 버전은 `requirements-lock.txt` |
| 이후 설치(승인) | scikit-learn 1.9.1(+scipy 1.18.1), LightGBM 4.7.0, xgboost-cpu 3.4.1. 미설치: Optuna(Phase 5) |

## 네트워크 (데이터 공급원)

| 호스트 | 결과 |
|---|---|
| query1.finance.yahoo.com | HTTP 429 (요청 제한) — 사용 불가 |
| stooq.com | 연결 실패 |
| www.alphavantage.co | 접속 가능, API 키 필요(무료 키는 최근 100거래일만) |
| pypi.org, api.github.com | 접속 가능 |

→ 새 가격 데이터를 내려받지 않았고, 사용자의 기존 파일(아래)만 사용했다. 데이터를 임의로 만들지 않았다.

## MCP / 커넥터

| 커넥터 | 상태 | 이 프로젝트에서의 용도 |
|---|---|---|
| GitHub (MCP + git 프록시) | **연결됨**. 세션 범위: SOXL_Alert_ai, dp-portfolio-manager, soxl-galaxy-watch(E밴드 수식 검색용으로 읽기 전용 추가) | 브랜치·커밋·푸시, 이슈/PR(요청 시) |
| 파일 시스템 | Claude Code 기본 기능 | 코드·데이터·보고서 읽기/쓰기 |
| Context7 (claude.ai 커넥터) | **연결됨** (pandas 문서 조회 확인) | pandas / scikit-learn / LightGBM / Optuna API 확인 |
| Context7 (plugin 버전) | 인증 필요 — claude.ai 커넥터 버전이 이미 동작하므로 불필요 | — |
| 웹 검색 / 웹 페이지 읽기 | 사용 가능 | 공식 문서, 지표 정의 확인 |
| Google Drive, Sentry, Figma, Claude Docs | 연결됨 | 이 프로젝트에는 불필요(사용 안 함) |
| Asana, Linear, Notion, Slack 등 | 미연결/인증 필요 | 불필요 — 이슈 관리는 GitHub Issues로 충분 |

계획서의 필수 커넥터(GitHub, 파일 접근)와 선택 커넥터(Context7, 웹)가 모두 동작하므로 추가 설치는 하지
않았다. 거래(주문) 권한이 있는 커넥터는 이 프로젝트에 연결하지 않는다.

## 기존 프로젝트·데이터 조사

- `SOXL_Alert_ai`: 비어 있음(새 프로젝트). 계획서 2절의 구조를 따르되, Phase 1에 필요한 부분만 만들었다.
- `dp-portfolio-manager` (사용자의 Android DP 전략 앱): 테스트 리소스에 검증된 데이터가 있음 → 복사해 사용.
  - `soxl_daily_user_2026-09-18.csv`: SOXL 일봉 OHLCV 4,157행 (2010-03-11..2026-09-18), 분할·배당 수정주가.
  - `alphavantage_soxl_daily_2026-09-20.csv`: Alpha Vantage 최근 100거래일(체결가 기준) — 교차 검증용.
  - `workbook_daily_ledger.csv`: 사용자 Google Sheet의 SOXL 종가(체결가, 센트 반올림) — 교차 검증용.
  - QQQ 주간 종가 + Google Sheet RSI + 사용자 CSV의 RSI 열 — RSI 공식 외부 대조용(테스트 fixture로 커밋).
- 원본 가격 데이터는 `data/raw/`에 두고 Git에서 제외했다(라이선스). 출처·SHA-256은 `data/manifest.yaml`.
- SOXX, Nasdaq-100(QQQ 일봉), VIX 일봉, 반도체 breadth 데이터: **없음** → 해당 Feature는 Phase 2에서
  비활성화하고 진단 메시지로 명시할 예정(계획서 3절). QQQ는 주간 종가만 있다. → 이후 SOXL_Alert 데이터
  저장소에서 SOXX·QQQ·SPY·VIX 일봉과 구성종목을 확보함(아래 추가 항목).
- E밴드 계산식: 저장소에서는 찾지 못했다. 이후 사용자가 제공한 차트 스크린샷으로 확정했다(아래 추가 항목).

## 보안

- `.env`는 `.gitignore`에 포함, `.env.example`에는 변수 이름만.
- API 키·토큰·계좌번호를 코드·로그·Git에 기록하지 않았다. 주문 기능 없음.

## 추가 (2026-11-04, 계획 보강 승인 후)

- 사용자의 `Jinzin71/SOXL_Alert` 저장소를 읽기 전용으로 세션에 추가했다. 이 저장소의 일봉 데이터 저장소를
  주 데이터 경로로 채택했다(`docs/data_sources.md`). 이 저장소에는 아무것도 쓰지 않는다.
- 메리츠 MTS 차트 스크린샷으로 E밴드·RSI·스토캐스틱의 업체 수식을 확정했다(`docs/indicator_definitions.md`).
- 테스트용 `pillow`(이미 설치되어 있던 패키지)를 dev 의존성에 명시했다. 새로 설치한 패키지는 없다.
