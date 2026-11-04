# 데이터 수급 경로 (승인됨 2026-11-04)

## 주 시계열: SOXL_Alert 데이터 저장소

사용자의 `Jinzin71/SOXL_Alert` 저장소는 GitHub Actions로 매일 저녁 Yahoo 일봉을 수집해 `data/store/`에
커밋한다. 이 프로젝트는 그 저장소를 **읽기만** 한다. 네트워크 다운로드 코드는 두지 않는다.

```bash
git clone --depth 1 https://github.com/Jinzin71/SOXL_Alert ../SOXL_Alert   # 또는 git -C ../SOXL_Alert pull
.venv/bin/soxl-alert sync-store --from ../SOXL_Alert                         # → data/raw/soxl_alert_store/
.venv/bin/soxl-alert data-report                                             # 검증
```

- `sync-store`는 market/<종목>/<연도>.csv 전부와 macro/vix.csv를 `data/raw/soxl_alert_store/`(Git 제외)에
  복사한다. 원본 커밋, 동기화 시각, 파일별 SHA-256은 `data/store_manifest.json`(커밋됨)에 기록한다.
  로더는 SHA-256이 다르면 읽기를 거부한다.
- 행마다 `source`, `retrieved_at`, `available_at`(봉이 확정된 시각, 장 마감 약 15분 후)이 있다.
  검증 단계는 `available_at`이 그 거래일의 가장 이른 마감(13:00 ET)보다 빠르면 **누수(ERROR)**로 판정한다.
- 장중 수집이 남긴 **미완성 봉**(시가만 있는 행)은 로드할 때 제외하고 보고한다(값을 채우지 않음).
- 가격 기준: open/high/low/close는 수집 시점 기준 Yahoo **분할·배당 수정주가**이고, `close_raw`는 실제
  체결 종가다. 새 배당이 나오면 과거 수정주가 전체가 일정 배율로 바뀐다. 2026-09-22 배당으로 이전 파일
  대비 0.99934배가 되었다. 동기화마다 manifest가 바뀌는 이유다.

현재 동기화 기준: 원본 커밋 `eb9fce26` (2026-11-03), SOXL 2010-03-11 ~ **2026-11-02** (4,188봉).
2026-11-03의 미완성 봉은 제외했다.

## 교차 검증용 (주 시계열과 비교만 함)

| 소스 | 비교 결과 |
|---|---|
| 사용자 SOXL CSV (2026-09-18까지, 수정주가) | 4,157일 모두 비율 1.000656로 일정. 2026-09-22 배당 하나만큼의 차이 |
| Alpha Vantage 최근 100일 (체결가) | `close_raw`와 최대 상대오차 5.3e-8 |
| 사용자 Google Sheet 종가 (체결가, 센트 반올림) | 2014년 이후 `close_raw`와 일치. 2010~2013년 340일은 1달러 미만 가격의 센트 반올림 차이. **2025-05-22 하루**는 Sheet 17.00 vs Yahoo 16.51(2.97%)로 원인 미확인 |

## 보조 시계열 (Phase 2 시장 국면 Feature 후보)

| 소스 | 기간 | 상태 |
|---|---|---|
| SOXX, QQQ, SPY 일봉 | 2009-01-02 ~ 2026-11-02 | 검증 통과 (미완성 봉 1개 제외) |
| VIX | 2009-01-02 ~ 2026-11-02 | 휴장일 2개(2026-05-25, 2026-09-07)에 값이 있음 → ERROR로 보고. Phase 2에서 SOXL 거래일에 맞추면 자동으로 빠짐. 2018-02-05의 +115%는 실제 사건(Volmageddon) |
| 반도체 구성종목 40개 (NVDA, AMD, TSM …) | 종목별 상이 | 동기화만 함. **상장폐지 종목(CCMP, IPHI, MXIM, XLNX) 없음** → breadth Feature에 생존자 편향이 생길 수 있다. Phase 2에서 반드시 명시 |

## 라이선스·보안

원본 가격 데이터(Yahoo 등)는 Git에 올리지 않는다(`data/raw/`). 커밋하는 것은 출처·체크섬과, 테스트용
외부 기준값(작은 fixture)과 사용자 스크린샷뿐이다. API 키는 쓰지 않는다.
