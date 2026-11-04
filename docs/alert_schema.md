# 경보 출력 형식 (Phase 6-7)

`soxl-alert alert --as-of YYYY-MM-DD [--input SOXL.csv] [--card card.json]`는 `output/alerts/<날짜>.json`과 `.md`를 만든다.
마스터 계획서 9절의 구조를 유지하되, 목표 변경(부록)에 따라 방향 필드는 값 대신 사유를 낸다.

| 필드 | 내용 |
|---|---|
| `as_of`, `symbol`, `model_id`, `prediction_time` | 기준일, 종목, 고정 모델 ID, 예측 시점(t일 18:00 ET, t일까지의 막대만) |
| `horizons.3d.move_probability` | T7 확률(보정 방법은 카드에 고정, 현재 none). 3거래일 안 큰 변동, 방향 없음 |
| `horizons.3d.status` / `alert` | NORMAL / WATCH / WARNING / HIGH ALERT (구간은 `docs/phase6_plan.md` 4절), 경보 = WARNING·HIGH ALERT |
| `horizons.3d.baselines` | naive 확률, rule_vol 확률, 고변동 순위 경보(사전 등록), 저변동 순위 경보(사후 민감도) |
| `horizons.1d`, `horizons.5d` | `NOT_PROVIDED`와 사유(T8 제외, 5일 미검증) |
| `direction` | `up/down/normal_probability = null`, `status = NOT_PREDICTED`, 사유 |
| `regime` | 변동성 3분위(rv_20_rank_252), 추세(200일선) |
| `top_features` | 로지스틱: 표준화 계수 × z값, LightGBM·XGBoost: 모델 자체 기여도, RF: 제공 안 함과 사유 |
| `model_disagreement` | T7 경보와 두 순위 기준선 경보의 일치 여부 |
| `validation_snapshot` | 개발 구간 수치(독립 증거 아님), 목표 경보율과 개발 실현 경보율 |
| `warnings`, `disclaimer` | 경고(학습 구간 내 날짜, 지지 범위 밖 Feature 등), 매매 지시 아님 |

**ABSTAIN(확률을 내지 않음):**
- 모델 지문 불일치
- as-of 거래일의 막대 없음(오래된 데이터)
- 필요한 Feature 결측
- 학습 분포 0.5~99.5 분위 밖 Feature가 5개 초과

**실행 거부:**
- `research.oos_evaluated: false`인 동안 2024-01-02 이후 날짜
- 거래일이 아닌 날짜

입력 CSV는 `date,open,high,low,close,volume`이 필요하다. as-of 이후 행은 쓰지 않고 잘라낸다. 보조 시계열(SOXX·QQQ·SPY·VIX)은 저장소에서 읽는다.
