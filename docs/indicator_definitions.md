# 보조지표 정의

기준은 **사용자의 메리츠 MTS 차트 설정**(스크린샷 `tests/fixtures/meritz_mts_soxl_daily_2026-08-20.jpg`)이다.
스크린샷의 선을 픽셀에서 읽어 106개 봉(2026-03-20..08-20) 전부를 후보 수식과 대조했고, 결과는
`reports/indicator_report.md` 1절과 `tests/test_vendor_chart.py`에 있다. 설정 위치: `config/default.yaml`의
`indicators.chart`, 계산: `src/soxl_alert/indicators/suite.py::chart_indicators`.

모든 값은 **t일 종가 시점에 확정**되며 t일까지의 데이터만 쓴다. `tests/test_no_lookahead.py`가 모든 지표에
대해 "t 이후 데이터를 잘라내거나 바꿔도 t 이전 값이 변하지 않는다"를 검사한다.

## 차트 지표 (확정)

| 차트 표기 | 계산식 | 코드 컬럼 | 스크린샷 대조 (중앙 오차) | 차선 후보 |
|---|---|---|---|---|
| 5, 20 (이동평균) | 종가 단순이동평균 SMA(5), SMA(20) | `ma_5`, `ma_20` | MA20은 E_중심과 같아 차트에서 가려짐 | — |
| E_상한(20,15.00,15.00) | SMA(종가,20) × 1.15 | `e_upper` | $0.17 | EMA 중심 $4.86, Bollinger $31.0 |
| E_중심 | SMA(종가,20) | `e_center` | (MA20과 동일) | — |
| E_하한 | SMA(종가,20) × 0.85 | `e_lower` | $0.13 | EMA 중심 $3.62, Bollinger $30.3 |
| RSI(14) | Cutler 방식(상승·하락폭의 14일 **단순평균**) | `rsi` | 0.49pt, 마지막 값 53.531 = 차트 53.5 | Wilder 4.51pt |
| Signal(9) | RSI의 **EMA(9)** (alpha=2/10) | `rsi_signal` | 0.51pt | SMA 1.11pt |
| Sto %K(12,5) | fast %K(12)의 **EMA(5)** | `sto_k` | 0.40pt, 마지막 값 38.318 = 차트 38.32 | SMA 3.78pt |
| Sto %D(5) | %K의 **EMA(5)** | `sto_d` | 0.27pt | SMA 3.21pt |
| 거래량 | 일 거래량, 5·20일 평균과 비율 | `volume`, `volume_ma_*`, `volume_ratio_*` | 마지막 봉 50,501K = 차트 50,501K | — |

E밴드의 "E"는 Envelope다. 괄호 안 숫자는 (기간 20, 상한 15%, 하한 15%)다. Bollinger가 아니다.

### 수식 세부

- **RSI**: Δ_t = C_t − C_{t−1}, U_t = max(Δ_t,0), D_t = max(−Δ_t,0). avgU, avgD = 최근 14개의 단순평균.
  RSI = 100 − 100/(1 + avgU/avgD). avgD = 0이면 100, 그 외 avgU = 0이면 0. 첫 값은 15번째 봉(index 14).
  사용자의 DPsplit Google Sheet와 같은 공식이다(주간 QQQ RSI 827주 중 809주 완전 일치).
- **Stochastic**: fast %K = 100 × (C − LL12)/(HH12 − LL12), LL/HH = 당일 포함 12일 최저가·최고가.
  가격 범위가 0이면 값을 만들지 않고 NaN으로 둔다.
- **EMA**: alpha = 2/(n+1). 첫 n개의 단순평균으로 시작(seed)한 뒤 avg ← avg + alpha × (x − avg).
  메리츠의 시작 방식은 관측할 수 없다. 시작 방식의 영향은 수십 봉 안에 0.001 아래로 사라진다(아래 warm-up 참조).
- **Envelope**: 중심 = SMA(종가, 20), 상한 = 중심 × (1 + 15/100), 하한 = 중심 × (1 − 15/100).

### 가격 기준

차트 대조는 실제 체결가(`close_raw`) 기준으로 했다. 연구용 주 시계열(`soxl_store`)은 Yahoo의 분할·배당
**수정주가**다. RSI·스토캐스틱은 일정한 배율에 영향받지 않지만, 배당락일 전후에서는 체결가 차트와 아주 조금
다를 수 있다. 밴드와 이동평균의 가격 수준은 수정 배율만큼 다르다. 2025-09-23 ~ 2026-09-21 구간의 배율은
1.00066으로 일정하고, 그 이후는 1이다.

## Warm-up (승인됨: 130 거래일)

시계열 시작 후 **130 거래일**은 연구에 쓰지 않는다(`indicators.warmup_sessions`, `chart_indicators()`의
`warm` 컬럼). 실측한 필요량은 다음과 같다. 같은 지표를 300일 늦게 시작해 전체 이력 값과 0.001 이내로 수렴할
때까지 걸린 봉 수다.

| 컬럼 | 필요한 봉 수 |
|---|---:|
| RSI(Cutler), 밴드, MA20 | 14~19 (창이 차면 즉시 정확) |
| Sto %K / %D | 37 / 43 |
| Signal(9) | 54 |

130은 실측 최대치의 약 2.4배인 보수적 여유다. Phase 2에서 이 지표들 위에 쌓는 Feature(장기 이동평균,
변동성 백분위 등)는 각자의 창 길이를 더해 다시 점검한다.

## 대체 정의 (민감도 측정용으로만 유지)

`config/default.yaml`의 `indicators.alternatives`. 정의 선택이 결과를 얼마나 바꾸는지 보고서 3절에 기록한다.

- RSI Wilder·EMA 방식: SOXL에서 Cutler와 평균 6.4~6.7pt 차이가 나고, 30/70 구간 판정이 17%의 날에서 다르다.
  Wilder는 StockCharts 교재 예제(19/19)와 일치하도록 구현했다.
- Signal SMA: 평균 2.1pt 차이.
- Stochastic SMA형·합계비율형: %K 평균 4.3~4.5pt 차이, 교차 신호가 다른 날 약 850일.
- Bollinger(20,2), EMA 중심 Envelope.

## 거래량

`volume_sma(v, n)`: 최근 n일 평균(당일 포함, `include_current=False`면 t−n..t−1).
`volume_ratio(v, n)` = v_t / 평균. 평균이 0이면 NaN이다.
