# SOXL AI 급등·급락 조기경보 연구소

SOXL 일봉 OHLCV와 보조지표로 급등·급락 가능성을 조기에 탐지하는 **연구 시스템**이다.
경보는 확률적 추정이며 매매 지시가 아니다. **주문·계좌 연동 기능은 없고 만들지 않는다.**

- 마스터 계획서: [`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`](docs/SOXL_AI_Alert_ClaudeCode_Plan.md)
- 진행 상황: [`docs/PROGRESS.md`](docs/PROGRESS.md) — 현재 Phase 0~3 완료, Phase 4 대기
- 데이터 수급: [`docs/data_sources.md`](docs/data_sources.md)
- 지표 정의: [`docs/indicator_definitions.md`](docs/indicator_definitions.md)
- 기준 모델: [`docs/phase3_baselines.md`](docs/phase3_baselines.md)
- 라벨·Feature: [`docs/phase2_labels_features.md`](docs/phase2_labels_features.md), [`docs/feature_catalog.md`](docs/feature_catalog.md)
- 환경 점검: [`docs/phase0_environment_audit.md`](docs/phase0_environment_audit.md)

## 설치

```bash
uv venv .venv && uv pip install --python .venv/bin/python -e ".[dev]"
# 또는: python -m venv .venv && .venv/bin/pip install -e ".[dev]"
```

## 데이터

주 시계열은 사용자의 `Jinzin71/SOXL_Alert` 저장소가 매일 수집하는 Yahoo 일봉이다. 로컬 checkout에서
`data/raw/soxl_alert_store/`로 동기화한다. 원본 가격 파일은 Git에 올리지 않는다. 출처·체크섬은
`data/manifest.yaml`과 `data/store_manifest.json`에 있고, 로더는 SHA-256이 다르면 읽기를 거부한다.
자세한 내용은 `docs/data_sources.md`에 있다.

## 사용법

```bash
.venv/bin/soxl-alert sync-store --from ../SOXL_Alert   # 최신 데이터 동기화 (git pull 후)
.venv/bin/soxl-alert data-report --as-of 2026-11-04   # 데이터 검증 → reports/data_quality_report.{md,json}
.venv/bin/soxl-alert indicator-report                 # 지표 계산·비교 → reports/indicator_report.{md,json}
.venv/bin/soxl-alert build-dataset                    # Phase 2: Feature·개발 라벨 → data/processed/, reports/phase2_report.md
.venv/bin/soxl-alert baselines                        # Phase 3: 기준 모델 walk-forward → reports/phase3_baselines.md, experiments/
.venv/bin/python -m pytest -q                         # 테스트
ruff check src tests && ruff format --check src tests # 린트
```

`data/raw/` 파일이 없으면 실제 데이터를 쓰는 테스트는 건너뛴다(skip). 스크린샷 대조 테스트에는 `pillow`가 필요하다(dev extra).

## 구조

```text
config/default.yaml          설정 (데이터 소스, 지표 파라미터, 검증 임계값)
data/manifest.yaml           데이터 출처·체크섬
src/soxl_alert/
  data/calendar.py           NYSE 거래일 (규칙 + 비정기 휴장)
  data/loader.py             CSV 로더 (스키마 검증, 날짜 형식 판별)
  data/store.py              SOXL_Alert 데이터 저장소 동기화·로드
  data/validation.py         데이터 품질 검사(누수·미완성 봉 포함), 공급원 교차 비교
  indicators/suite.py        메리츠 차트 지표 묶음 + warm-up 표시
  indicators/moving_average.py  SMA / EMA
  indicators/rsi.py          RSI (cutler=차트 / wilder / ema) + signal (ema=차트)
  indicators/stochastic.py   Stochastic (ema=차트 / sma_of_k / ratio_of_sums)
  indicators/price_bands.py  E밴드(vendor_e_band = SMA20 ± 15%), envelope, bollinger
  indicators/volume.py       거래량 평균·비율
  research/periods.py        개발 / 최종 OOS 구간 분리와 봉인
  labels/events.py           급등·급락 라벨 (close / barrier × fixed / vol)
  features/build.py          Feature 74개 + 메타데이터, 확정 시각 검사
  features/dataset.py        Phase 2 데이터셋 생성
  validation/splits.py       purged walk-forward(연도별 포함) / purged k-fold
  validation/metrics.py      PR-AUC·Brier·보정·경보 지표·블록 부트스트랩
  validation/evaluate.py     Phase 3 walk-forward 평가 실행기
  models/baselines.py        naive / 규칙 / 로지스틱 회귀 기준 모델
  reports/                   보고서 생성, 차트 스크린샷 대조(vendor_chart_check.py)
  cli.py                     soxl-alert 명령
tests/                       단위·참조값·look-ahead 테스트 (fixtures/ 에 외부 기준값)
reports/                     생성된 보고서
```

계획서 2절의 나머지 디렉터리(agents, alert, artifacts, experiments/agent_debate)는
해당 Phase에서 만든다.
