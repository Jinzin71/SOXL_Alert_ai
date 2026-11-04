# SOXL AI 급등·급락 조기경보 연구소

SOXL 일봉 OHLCV와 보조지표로 급등·급락 가능성을 조기에 탐지하는 **연구 시스템**이다.
경보는 확률적 추정이며 매매 지시가 아니다. **주문·계좌 연동 기능은 없고 만들지 않는다.**

- 마스터 계획서: [`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`](docs/SOXL_AI_Alert_ClaudeCode_Plan.md)
- 진행 상황: [`docs/PROGRESS.md`](docs/PROGRESS.md) — 현재 Phase 0·1 완료, Phase 2 대기
- 지표 정의: [`docs/indicator_definitions.md`](docs/indicator_definitions.md)
- 환경 점검: [`docs/phase0_environment_audit.md`](docs/phase0_environment_audit.md)

## 설치

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
# 또는: python -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

## 데이터

원본 가격 파일은 `data/raw/`에 두며 Git에 올리지 않는다. 각 파일의 출처·수집일·수정주가 기준·SHA-256은
`data/manifest.yaml`에 있고, 로더가 SHA-256이 다르면 읽기를 거부한다. 현재 파일은 사용자의
`Jinzin71/dp-portfolio-manager` 저장소 `app/src/test/resources/`에서 복사했다.

## 사용법

```bash
.venv/bin/soxl-alert data-report --as-of 2026-11-04   # 데이터 검증 → reports/data_quality_report.{md,json}
.venv/bin/soxl-alert indicator-report                 # 지표 계산·비교 → reports/indicator_report.{md,json}
.venv/bin/python -m pytest -q                         # 테스트
ruff check src tests && ruff format --check src tests # 린트
```

`data/raw/` 파일이 없으면 실제 데이터를 쓰는 테스트 2개는 건너뛴다(skip).

## 구조 (Phase 1 시점)

```text
config/default.yaml          설정 (데이터 소스, 지표 파라미터, 검증 임계값)
data/manifest.yaml           데이터 출처·체크섬
src/soxl_alert/
  data/calendar.py           NYSE 거래일 (규칙 + 비정기 휴장)
  data/loader.py             CSV 로더 (스키마 검증, 날짜 형식 판별)
  data/validation.py         데이터 품질 검사, 공급원 교차 비교
  indicators/rsi.py          RSI (wilder / cutler / ema) + signal
  indicators/stochastic.py   Stochastic slow (sma_of_k / ratio_of_sums)
  indicators/price_bands.py  밴드 플러그인 (envelope, bollinger, vendor_e_band=pending)
  indicators/volume.py       거래량 평균·비율
  reports/                   보고서 생성
  cli.py                     soxl-alert 명령
tests/                       단위·참조값·look-ahead 테스트 (fixtures/ 에 외부 기준값)
reports/                     생성된 보고서
```

계획서 2절의 나머지 디렉터리(features, labels, models, agents, validation, alert, experiments, artifacts)는
해당 Phase에서 만든다.
