# 보조지표 정의 (Phase 1)

모든 지표의 값은 **t일 종가 시점에 확정**되며 t일까지의 데이터만 사용한다(미래 데이터 미사용).
`tests/test_no_lookahead.py`가 모든 지표에 대해 "t 이후 데이터를 잘라내거나 바꿔도 t 이전 값이
변하지 않는다"를 검증한다. 입력에 NaN이 있으면 계산을 거부한다(검증·정리 후 사용).

| 지표 | 코드 | 단위 | 첫 값이 나오는 위치(0부터) | 확인 상태 |
|---|---|---|---|---|
| RSI(14) | `indicators/rsi.py::rsi` | 0~100 | index 14 | 수식 검증 완료, **차트 업체의 방식은 미확인** |
| RSI signal(9) | `rsi_signal` | 0~100 | RSI 첫 값 + 8 | 수식 검증 완료, 업체 방식 미확인 |
| Stochastic %K(12,5) / %D(5) | `indicators/stochastic.py` | 0~100 | %K: 15, %D: 19 | 수식 검증 완료, 업체 방식 미확인 |
| E_상한/E_중심/E_하한 | `indicators/price_bands.py` | 가격(USD) | — | **업체 계산식 미확인(pending)** |
| 거래량 이동평균·비율 | `indicators/volume.py` | 주 / 배수 | n-1 | 수식 검증 완료 |

## RSI

변화량 Δ_t = C_t − C_{t−1}, 상승분 U_t = max(Δ_t, 0), 하락분 D_t = max(−Δ_t, 0).
RSI = 100 − 100 / (1 + avgU / avgD). 예외: avgD = 0이면 100, 그 외 avgU = 0이면 0 (TradingView와 동일).

| method | 평균 방식 | 초기화 | 근거·대조 |
|---|---|---|---|
| `wilder` (기본) | avg_t = avg_{t−1} + (x_t − avg_{t−1}) / n | 첫 n개 변화량의 단순평균 | StockCharts ChartSchool 예제 19/19 일치. TradingView `ta.rsi`와 같은 정의 |
| `cutler` | 최근 n개 변화량의 단순 이동평균 | 없음(창이 차면 시작) | 사용자의 DPsplit Google Sheet 주간 QQQ RSI와 809/827주 완전 일치(최대 차 0.045, 데이터 공급원 간 1센트 차이 때문) |
| `ema` | alpha = 2/(n+1) 지수평균 | 첫 n개 변화량의 단순평균 | 일부 HTS 방식. 외부 대조 자료 없음 |

**초기화 영향(SOXL 일봉 실측)**: 같은 Wilder RSI를 250일 늦게 시작하면 처음 차이가 7.7pt이고,
0.1pt 미만이 되기까지 62일, 0.001pt 미만까지 125일이 걸린다. 그러므로 Phase 2에서 Feature로 쓸 때
**데이터 시작 후 최소 ~130 거래일은 warm-up으로 제외**하는 것을 권장한다. Cutler는 창(14일)만 차면 시작
시점과 무관하다.

**방식 선택이 결과를 바꾼다**: SOXL 일봉에서 Wilder와 Cutler의 평균 차이는 6.4pt(최대 30.9pt)이고,
30/70 구간 판정이 17.4%의 날에서 다르다. 차트 업체가 어느 방식인지 확인해야 차트와 같은 값을 재현한다.

**Signal(9)**: `sma`(기본) = RSI의 9일 단순평균, `ema` = alpha 2/10 지수평균(첫 9개 단순평균으로 초기화).
SOXL에서 두 방식의 평균 차이 1.35pt(최대 5.8pt).

## Stochastic (12, 5, 5)

fast %K_t = 100 × (C_t − LL_t) / (HH_t − LL_t), LL/HH = t를 포함한 최근 12일 최저가/최고가.

| smoothing | slow %K | 쓰는 곳 |
|---|---|---|
| `sma_of_k` (기본) | SMA(fast %K, 5) | TradingView, StockCharts "Full Stochastic" |
| `ratio_of_sums` | 100 × Σ(C−LL, 5) / Σ(HH−LL, 5) | Lane의 원래 형태, 일부 HTS |

%D = SMA(slow %K, 5). HH = LL(가격 범위 0)이면 fast %K는 정의되지 않으므로 NaN으로 둔다(값을 만들어내지 않음).
SOXL 일봉에서 두 형태의 %K 평균 차이 0.80pt(최대 10.6pt), %K/%D 교차 신호가 다른 날 142일(교차 약 620회 중).

## E_상한 / E_중심 / E_하한 (가격 밴드)

**차트 업체의 계산식은 확인되지 않았다.** 이름의 "E"는 국내 HTS에서 흔한 Envelope(엔벨로프)일 가능성이
있지만 근거가 없으므로 단정하지 않는다. 사용자의 다른 저장소(soxl-galaxy-watch, dp-portfolio-manager,
SOXL_Alert 등)에서도 계산식을 찾지 못했다.

- `VendorEBand` (`vendor_e_band`): 상태 `pending`. 호출하면 `VendorFormulaPendingError`를 낸다.
  다른 밴드로 몰래 대체하지 않기 위해서다.
- 실험용 대체 밴드(이름으로 명확히 구분, 업체 밴드라고 주장하지 않음):
  - `envelope`: 중심 = SMA(또는 EMA)(종가, n), 상한/하한 = 중심 × (1 ± p/100). 설정값 n=20, p=6.0은 **임시값**.
  - `bollinger`: 중심 = SMA(n), 상한/하한 = 중심 ± k × 표준편차. 모표준편차(ddof=0, Bollinger 원정의·
    TradingView)가 기본, ddof=1 선택 가능(폭이 √(n/(n−1)) 배, n=20에서 약 2.6% 넓음).
- 출력 컬럼은 `upper`(E_상한), `center`(E_중심), `lower`(E_하한).

**업체 수식 확정에 필요한 것** (둘 중 하나):
1. 차트 앱의 지표 설정 화면 캡처(지표 이름, 기간, 비율/배수, 이동평균 종류, 가격 기준).
2. 같은 날짜들의 E_상한/E_중심/E_하한 값 5개 이상(차트 화면에서 읽은 값). `reports/indicator_report.md`
   5절의 최근 값과 대조해 어느 수식인지 판별할 수 있다.

## 거래량

`volume_sma(v, n)`: 최근 n일 거래량 단순평균. `include_current=True`(기본)는 t일 포함, `False`는 t−n..t−1.
`volume_ratio(v, n)` = v_t / volume_sma. 평균이 0이면(종가만 있는 데이터) NaN.

## 데이터 기준(수정주가)

계산에 쓰는 주 시계열(`soxl_user_daily`)은 **분할·배당 모두 반영된 수정주가**다(Close = Adj Close).
2010–2016년은 실제 체결가보다 약 9% 낮고, 2025-09-23 이후로는 차이가 0이다. 비율 지표(RSI, 스토캐스틱)는
같은 계열 안에서 비교하므로 영향이 작지만, 같은 날 차트(실제 체결가) 값과 비교할 때는 2025-09-23 이후
구간만 그대로 비교할 수 있다. 밴드의 가격 수준은 과거 구간에서 차트와 다르다.
