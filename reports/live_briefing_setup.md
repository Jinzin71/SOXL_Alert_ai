# 운영 브리핑 설정 보고 (결정 기록 23절, 2026-11-09)

> T7 고정 카드 경보와 Gemini 4역할 해설을 매 거래일 장 마감 뒤 텔레그램으로 보내고, 실시간 기록을 남기는 장치를 만들었다.
> **이 세션에서는 실제 데이터 가져오기, 실제 Gemini 호출, 실제 텔레그램 전송을 하지 않았다.** 첫 실제 실행은 사용자가 secrets를 등록한 뒤 workflow_dispatch로 한다.
> 개인 참고용이며 운영 승인(L)도 매매 지시도 아니다. T7 판정·결과·LOCK·카드·프로토콜은 바꾸지 않았다.

## 1. 완료 내용

| 항목 | 내용 |
|---|---|
| 기록 (코드 전) | 결정 기록 23절, 지배 명세 부록 3 "운영 브리핑"(기존 내용 그대로) `f2d9cae` |
| 정량 경보 | T7 고정 카드를 다시 학습하지 않고, 지문 검증된 적합 결과의 파라미터로 점수를 낸다. 단계 판정은 기존 경보 엔진의 채점 함수를 그대로 쓴다 |
| 운영 데이터 | `data/live/`(Git 제외), 역할 `live`. Yahoo 일봉을 수정주가 기준을 맞춰 받는다. 파일마다 manifest를 남긴다. 겹치는 날짜는 개발 저장소와 대조한다 |
| 가드 | 운영 데이터가 학습·Feature 선택·임계값·보정·모델 선택·데이터셋 생성·모델 재학습에 들어오면 `LiveDataMisuse` 오류를 낸다 |
| 4역할 해설 | Technical·Quant·Regime·Critic 의견 4회, Critic 반박 1회, 요약 1회, 모두 합쳐 최대 6회 호출 |
| 단계 잠금 | LLM은 단계를 바꾸지 못한다. 단계나 수치가 입력과 다르면 해설 전체를 버리고 정량 결과만 보낸다 |
| 텔레그램 | 한국어 요약은 4000자 이하이고, 고정 문구 4개가 들어간다 |
| 실시간 기록 | 덧붙이기 전용 `live/log.jsonl`(해시 사슬)을 브랜치 `live-log`에 남긴다. 3거래일 결과는 별도 줄로 채점한다 |
| CLI | `soxl-alert brief --dry-run` / `--send`, `soxl-alert live-report`, `soxl-alert live-notify-failure` |
| 워크플로 | `.github/workflows/live-brief.yml`: 평일 22:30 UTC 정기 실행과 수동 실행. 기록은 `live-log` 브랜치에 커밋하고, 실패하면 텔레그램으로 짧게 알린다 |

### T7 카드가 요구하는 입력 (카드와 Feature 정의에서 읽음)

| Feature (카드 순서) | 원천 | 필요 길이(막대) | 정의 |
|---|---|---|---|
| atr14_pct | SOXL | 15 | sma14(true range)/close |
| rv_20 | SOXL | 21 | 20일 로그수익률 표준편차 × √252 |
| rv_60 | SOXL | 61 | 60일 로그수익률 표준편차 × √252 |
| rv_ratio | SOXL | 61 | rv_20/rv_60 |
| rv_20_rank_252 | SOXL | **272** | rv_20의 252일 순위 |
| vol_ratio_5 | SOXL | 5 | v/sma5(v) |
| vol_ratio_20 | SOXL | 20 | v/sma20(v) |
| signed_vol_20 | SOXL | 21 | 전일 대비 부호 × vol_ratio_20 |
| clv_vol_20 | SOXL | 20 | close location value × vol_ratio_20 |
| obv_chg_10 | SOXL | 21 | (OBV_t − OBV_t−10)/sma20(v) |

- **티커와 열:** SOXL 일봉의 high, low, close, volume. open은 차트 지표에만 쓴다.
- **필요 길이:** 가장 긴 Feature가 272막대이고 warm-up이 130거래일이라 **최소 402거래일**이 필요하다. 가져오기는 약 760거래일로 잡았다(라벨 채점 여유 포함).
- T7 점수에는 SOXX·QQQ·SPY·VIX가 필요 없다. VIX와 지수들은 Regime 역할의 해설 입력으로만 쓴다.

### 고정 카드를 "다시 학습하지 않고" 쓰는 방법

- **문제:** 카드에는 가중치가 없다. 기존 엔진은 개발 저장소에서 모델을 다시 적합하고 지문(fingerprint)을 비교한다. 그런데 GitHub Actions에는 개발 저장소가 없다(`data/raw`는 Git 제외).
- **해결:** 이 세션에서 지문이 일치하는 재적합 모델의 파라미터를 한 번 내보냈다(`models/live/T7-F6-20261104T235208Z.params.json`, SHA-256 `0398a31c…`). 파라미터는 중앙값 대치, 표준화, 계수, 절편이고, 지문 날짜 13개의 Feature 행도 함께 저장했다.
- **확인:** 불러올 때마다 다음을 검사한다. 하나라도 다르면 실행하지 않는다.
  - 저장된 행을 다시 채점하면 카드의 지문 SHA-256이 정확히 나와야 한다.
  - 카드 파일이 내보낼 때와 같아야 한다.

### 재현 확인 (새 증거 아님)

- 같은 파라미터로 2024~2026(2024-01-02~2026-10-29) 경보를 다시 계산했다: **710행, 경보 60일, 적중 26 → 경보율 0.085, 적중률 0.433.** S2 보고서의 고정 카드 수치와 정확히 같다(시험 `test_frozen_card_reproduces_the_2024_2026_backtest`).
- 이것은 같은 모델을 같은 기간에 다시 계산한 **재현일 뿐 새 증거가 아니다.** 2024~2026은 T7 평가에 이미 쓰인 기간이다.

## 2. 수정 파일

**새 파일**
- `src/soxl_alert/live/`
  - `guard.py`, `secrets.py`, `params.py`, `data.py`, `quant.py`
  - `gemini.py`, `debate.py`, `telegram.py`
  - `livelog.py`, `brief.py`
- `models/live/T7-F6-20261104T235208Z.params.json`
- `models/live/reference_closes.json`: 개발 저장소의 SOXL 실거래 종가(2026-08-10~11-02, 60일). 겹치는 날짜 대조용이다.
- `tests/test_live_briefing.py` (18개)
- `.github/workflows/live-brief.yml`

**수정 파일** (동작 변경 없음, 가드 추가와 공용화만)
- `alerting/engine.py`: 출력 뼈대(`new_output`)와 채점(`score_features`)을 함수로 뽑아 운영 브리핑이 같은 코드를 쓴다.
- 가드 호출 추가
  - `alerting/tiers.py`, `alerting/freeze.py`
  - `models/baselines.py`, `optimize/calibration.py`, `optimize/nested.py`
  - `features/dataset.py`, `data/loader.py`
- `cli.py`: 새 명령 3개
- `.gitignore`: `data/live/`, `/live/`

## 3. 시험 결과

| 확인 | 결과 |
|---|---|
| 전체 `pytest` (실데이터 포함) | **267 통과**, 7 건너뜀(MTS 진단, 요청 시에만 실행) |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |
| 운영 브리핑 시험 18개 | 통과 |

운영 브리핑 시험 18개가 확인하는 것:
- **비밀정보 마스킹:** 값과 텔레그램 URL 형태가 오류 메시지·기록에 남지 않는다. 허용된 3개 이름만 쓴다. 소스와 워크플로에 값이 없다.
- **LLM 단계 변경 차단:** 다른 단계 이름, 다른 단계 값, 입력에 없는 숫자는 모두 해설을 버리게 한다. 최종 단계는 항상 T7 값이다.
- **live 데이터 학습 사용 차단:** 모델 적합, 보정 적합, 임계값 선택, 데이터셋 생성에서 막힌다. 연구용 로더도 `data/live`를 읽지 않는다.
- **고정 카드 재현:** 지문 일치와 2024~2026 재현(710 / 60 / 26)
- **휴장일 처리:** 토요일, 추수감사절, 장 마감 전, 금요일 막대 지연을 확인한다. 어느 경우든 "데이터 없음"으로 기록하고 전송하지 않는다.
- **모의 응답:** Yahoo, Gemini(정상 / 실패 후 재시도 1회 / 위반), 텔레그램(전송 1회). 실제 네트워크는 쓰지 않는다.
- **기타:** manifest 변조 거부, 겹치는 날짜 불일치 시 중단, 기록의 해시 사슬과 결과 1회 채점

## 4. 메시지 예시 (모의 데이터)

**`soxl-alert brief --dry-run --no-fetch --no-llm` (CLI, 모의 데이터, 760자)**
- 모의 SOXL의 실거래 종가는 참조 날짜에 실제 참조값과 같게 맞췄다. 나머지 값은 모두 난수다.
- 모의 파일은 실행 뒤 지웠다.

```
[SOXL 큰 변동 경보] 2026-11-06

T7 경보 단계: NORMAL (정상)
T7 원점수 0.0053 (관찰 ≥ 0.1005, 경고 ≥ 0.1525, 높은 경고 ≥ 0.1879)
국면: 변동성 high_vol, 추세 downtrend
종가 77.02 (+3.88%), E밴드 77.81~105.28, RSI 40.89 / Signal 33.69, Sto %K 24.38 / %D 21.8
VIX 21.79 (252일 순위 0.7738)

4역할 해설 없음 (정량 결과만): 사용하지 않음

알아 둘 점:
- 확률은 보정되지 않았다. 경보 단계로만 본다
- 방향(급등/급락) 정보 없음
- 경보 시 큰 움직임은 대략 열에 3~4번, 큰 움직임의 약 70%는 경보 없이 온다(2024~2026 백테스트)
- 매매 지시 아님
```

**모의 Gemini 응답을 넣은 형식 예시 (783자)**
- 해설 문장은 미리 써 둔 가짜 문장이라 그날 수치와 맞지 않는다. 형식을 보여 주기 위한 것이다.
- 호출 6회, 해설 검증 통과

```
[SOXL 큰 변동 경보] 2026-11-06

T7 경보 단계: NORMAL (정상)
T7 원점수 0.0907 (관찰 ≥ 0.1005, 경고 ≥ 0.1525, 높은 경고 ≥ 0.1879)
...
4역할 해설 (LLM, 정량 결과를 바꾸지 않음)
- Technical Analyst: …
- Quant Researcher: …
- Regime Analyst: …
- Independent Critic: …
- Critic 반박: …
요약: …

알아 둘 점: (고정 문구 4개)
```

**JSON(명세 9절)**
- 기존 엔진의 필드: `as_of`, `model_id`, `horizons`(1d/3d/5d), `direction`, `regime`, `top_features`, `model_disagreement`, `validation_snapshot`, `warnings`, `disclaimer`
- 추가 필드: `final_stage`, `thresholds`, `fixed_notes`, `facts`(LLM 입력 전부), `commentary`(라운드별 프롬프트 SHA-256, 원문 답, 파싱 결과, 오류, 사용량), `overlap_check`, `data_manifest`, `message`

## 5. 데이터 한계

- **이 컨테이너에서는 Yahoo가 막혀 있다.**
  - 연결 확인에서 HTTP 429(요청 제한)가 나왔다.
  - 브라우저를 흉내 낸 User-Agent로 다시 시도하는 것은 차단 우회로 판정되어 거부되었고, 하지 않았다.
  - 그래서 가져오기 코드는 모의 응답으로만 확인했다. 실제 응답은 첫 실행에서 처음 확인된다.
- **Yahoo 차트 API는 공식 공개 API가 아니다.**
  - 무료이고 키가 필요 없으며, 개발 저장소와 같은 공급원·같은 수정주가 기준이라서 골랐다.
  - 요청 제한이나 형식 변경으로 GitHub 실행에서도 실패할 수 있다. 실패하면 오류 알림이 가고 경보는 나가지 않는다.
  - 코드는 정직한 User-Agent(`soxl-alert/0.1 (personal research briefing)`)를 쓴다.
- **수정주가 기준은 받을 때마다 바뀐다.** 새 배당이 나오면 과거 수정주가가 일정 비율로 바뀐다. 그래서 대조는 수정과 무관한 실거래 종가로 한다(허용오차 0.5%).
- **겹치는 날짜 대조는 참조 60일(2026-08-10~11-02)에만 걸린다.** 약 760일 기록을 받으므로 이 60일은 1~2년 동안 기록 안에 남는다. 그 뒤에는 대조할 날짜가 없어지고 "no overlapping dates"로 통과한다.
- **장 마감 15분 뒤를 막대 확정 시각으로 본다.** 그보다 늦게 수정되는 값은 반영하지 못한다.
- **반일장과 임시 휴장:** NYSE 달력 규칙을 따른다. 예정에 없던 임시 휴장은 모른다. 그날 막대가 없으면 "데이터 없음"으로 기록한다.

## 6. 위험

- **LLM은 과거 날짜로 백테스트하지 않는다.** LLM의 학습 데이터에 그 날짜 뒤의 일이 들어 있을 수 있어서, 과거에 대한 해설은 미래 정보가 섞인 평가가 된다. 그래서 해설의 성적은 앞으로의 기록으로만 볼 수 있다.
- **해설 검증이 엄격하다.** 입력에 없는 숫자를 하나라도 쓰면 해설 전체를 버린다. 처음에는 해설 없는 날이 많을 수 있다. 문구를 고치면 결정 기록에 남긴다.
- **Gemini 기본 모델은 `gemini-3.6-flash`다.**
  - 출처는 https://aistudio.google.com/docs/models (2026-11-09 열람; 예전 ai.google.dev 주소는 이리로 이동)이다. Flash 중 "Stable" 표시가 붙은 모델이다. 페이지에 갱신일은 없다.
  - `GEMINI_MODEL`(저장소 변수)로 바꿀 수 있다.
  - JSON 출력 강제 필드(`responseMimeType`)는 문서에서 확인하지 못해 쓰지 않았다. 대신 답에서 JSON을 꺼내 검사한다.
- **정기 실행은 기본 브랜치에서만 돈다.** GitHub의 `schedule`은 기본 브랜치(main)의 워크플로만 실행한다. 이 작업은 `ccr-05dd63a9-lbkkfr` 브랜치에만 있으므로, 정기 실행과 Actions 화면의 수동 실행 버튼은 이 변경이 main에 들어간 뒤에 생긴다(사용자 결정).
- **실시간 기록 브랜치:** 워크플로가 `live-log` 브랜치를 처음 만들 때는 빈 브랜치(orphan)로 시작한다. 이 브랜치는 main에 합치지 않는다.
- **텔레그램 메시지는 서식 없는 평문이다.** 4000자를 넘으면 잘린다(현재 예시는 760~790자).

## 7. 사용자가 할 일

1. **텔레그램 봇을 만들고 chat id를 확인한다.**
   - 텔레그램에서 @BotFather에게 `/newbot` → 이름 입력 → 받은 토큰을 보관한다(`TELEGRAM_BOT_TOKEN`).
   - 만든 봇에게 아무 메시지나 보낸 뒤, 브라우저에서 `https://api.telegram.org/bot<토큰>/getUpdates`를 열어 `"chat":{"id":…}` 값을 확인한다(`TELEGRAM_CHAT_ID`). 이 주소에는 토큰이 들어가므로 남에게 보이지 않게 한다.
2. **Gemini API 키를 만든다.** Google AI Studio에서 API 키를 만든다(`GEMINI_API_KEY`).
3. **GitHub secrets 3개를 등록한다.**
   - 저장소 Settings → Secrets and variables → Actions → New repository secret
   - `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
   - (선택) Variables에 `GEMINI_MODEL`
4. **워크플로를 기본 브랜치에 넣는다.** 정기 실행과 수동 실행 버튼이 생기려면 필요하다. 병합 여부는 사용자 결정이다.
5. **첫 수동 실행을 한다.** Actions → live-brief → Run workflow.
   - 처음에는 `dry-run`을 골라 데이터 가져오기와 메시지를 확인한다.
   - 그 다음 `send`로 실제 전송을 확인한다.
   - 실행 뒤 `live-log` 브랜치에 `live/log.jsonl`이 생겼는지 본다.
6. **누적 성적은 `soxl-alert live-report --log <live-log 브랜치의 live/log.jsonl>`로 본다.** 사건 50건·경보일 30일 전에는 "판정 불가, 서술용"으로 나온다.

---

## 8. 변경 (결정 기록 24절, 2026-11-09)

### 8-1. 메시지 형식

**메시지에서 뺀 것**
- "T7 원점수 … (관찰 ≥ …)" 줄
- "알아 둘 점" 블록

**JSON과 실시간 기록에만 남긴 것**
- JSON: `horizons.3d.raw_score`, `thresholds`, `fixed_notes`, `next_day.note`
- 실시간 기록: `t7_raw_score`

**바뀐 표기**
- 국면 값을 한국어로 쓴다. `low_vol` → 저변동, `mid_vol` → 중간 변동, `high_vol` → 고변동, `uptrend` → 상승 추세, `downtrend` → 하락 추세, `unknown` → 알 수 없음. 엔진이 내는 값 전부다.
- VIX 순위는 백분율로 쓴다(예: 1년 순위 72%).
- 경보 단계는 한국어로 쓴다: 정상 / 관찰 / 경고 / 높은 경고 / 판단 보류(사유).
- 해설이 없으면 "AI 토론" 아래에 "없음 (사유)" 한 줄만 쓴다.

### 8-2. 다음 거래일 큰 움직임 빈도 (서술 통계, 모델 아님)

**정의**
- **표적:** Phase 5 T8 = `close_fixed, 1, any`. |close(t+1)/close(t) − 1| ≥ 5%이고, 문턱은 그대로다. 상승은 ≥ +5%, 하락은 ≤ −5%다.
- **변동성 순위:** `rv_20_rank_252`. Phase 6이 변동성 순위 경보 기준선에 쓰는 순위다(`alerting/rates.VOL_RANK`, `features/build.py`).
  - 정의: `pct_rank(rv_20, 252)` = 최근 252개 rv_20 가운데 오늘 값 이하인 것의 비율(오늘 포함)
  - rv_20 = 20일 로그수익률 표준편차 × √252
- **기간:** 2011-04-06 ~ 2023-12-14, 3,195행. 개발 저장소만 썼고, warm-up 130거래일 뒤부터, 라벨 끝이 2024-01-02 이전인 행이다. 첫 행이 2011-04인 이유는 순위에 272막대가 필요하기 때문이다.
- **분위 경계:** 2010~2023 분포의 20·40·60·80% 분위로 고정했다(e1~e4 = 0.1500, 0.3810, 0.5952, 0.8135). Q1은 순위 ≤ e1, Q5는 순위 > e4다.
- **파일:** `models/live/next_day_table.json`, SHA-256 `41ab832ec06d453217cca6e0af010bbaa6517dc9f3dfbd04e56242487bc9c979`. 코드(`live/nextday.TABLE_SHA256`)에 고정했다. 불러올 때 SHA-256만 검사하고 다시 계산하지 않는다.

**2010~2023 표 (메시지에 쓰는 표)**

| 분위 | 순위 범위 | 행 | ±5% 이상 | 상승 ≥ +5% | 하락 ≤ −5% |
|---|---|---|---|---|---|
| Q1 | 순위 ≤ 0.1500 | 639 | 20.2% | 11.4% | 8.8% |
| Q2 | 0.1500 < 순위 ≤ 0.3810 | 651 | 21.2% | 11.2% | 10.0% |
| Q3 | 0.3810 < 순위 ≤ 0.5952 | 633 | 25.0% | 15.0% | 10.0% |
| Q4 | 0.5952 < 순위 ≤ 0.8135 | 644 | 30.3% | 14.1% | 16.1% |
| Q5 | 0.8135 < 순위 | 628 | 42.4% | 22.9% | 19.4% |
| 전체 | | 3,195 | 27.7% | 14.9% | 12.8% |

**참고용 2024-01-02~2026-10-29 (같은 경계, 보고서에만 싣고 표 파일에는 넣지 않음)**

| 분위 | 행 | ±5% 이상 | 상승 ≥ +5% | 하락 ≤ −5% |
|---|---|---|---|---|
| Q1 | 87 | 29.9% | 17.2% | 12.6% |
| Q2 | 94 | 44.7% | 28.7% | 16.0% |
| Q3 | 143 | 37.8% | 18.2% | 19.6% |
| Q4 | 177 | 37.3% | 18.1% | 19.2% |
| Q5 | 211 | 55.5% | 33.6% | 21.8% |
| 전체 | 712 | 42.8% | 24.0% | 18.8% |

**읽는 법**
- 변동성이 높은 구간일수록 다음 날 ±5% 이상 움직인 비율이 높았다. 2010~2023 기준으로 Q1은 20%, Q5는 42%다.
- 2024~2026은 모든 분위에서 2010~2023보다 높았다(전체 43% 대 28%). 과거 빈도가 지금 시장에 그대로 맞지 않을 수 있다는 뜻이다. 메시지의 %는 2010~2023 기준이라, 최근에는 실제 빈도보다 낮게 보일 수 있다.
- 상승·하락 비율이 비슷하다. 방향을 알려 주는 숫자가 아니다.
  - JSON 고정 문구: "다음 날 방향을 맞히는 근거는 없다(Phase 5 T1 기각, 방향 AUC 0.505). 상승·하락 비율은 과거 빈도일 뿐 예측이 아니다."

**LLM과 실시간 기록**
- 이 수치(순위, 분위, 빈도 %)는 LLM 입력의 `next_day`에 넣는다.
  - 수치 잠금 검사로 다른 숫자를 쓰지 못하게 한다.
  - "상승할", "하락 전망" 같은 미래형 방향 표현은 위반으로 처리한다.
  - 시험으로 확인했다.
- 실시간 기록 brief 줄에 `vol_rank`와 `quintile`을 남긴다. 다음 거래일 실제 수익률과 T8 결과는 `outcome_t8` 줄로 한 번만 채점한다.

### 8-3. dry-run 분리

- `--dry-run`은 `live/log.jsonl`에 아무것도 쓰지 않는다. brief, no_data, outcome, error 줄 모두 해당한다.
  - 결과 JSON은 `live/dryrun/<날짜>.json`에 쓰고, 메시지는 표준출력에 찍는다.
  - 실제 데이터 가져오기와 실제 Gemini 호출은 한다. 텔레그램 전송만 하지 않는다.
- 워크플로는 dry-run일 때 `live-log` 브랜치에 커밋하지 않는다.
- 시험: dry-run 뒤 같은 날 `--send`가 정상 전송되고, brief 줄이 1개만 생긴다.

### 8-4. 재시도 실행

- **두 번째 일정:** 00:30 UTC 화~토(`--retry`)
  - 그 거래일의 brief 줄이 이미 있으면 아무것도 기록하지 않고 끝난다(ALREADY_BRIEFED).
  - 첫 실행이 지연으로 "데이터 없음"이었거나 오류였으면, 이때 다시 시도한다.
- **시험**
  - 22:30에 보낸 뒤 00:30 재시도는 다시 보내지 않고 기록도 바뀌지 않는다.
  - 첫 실행이 지연된 날은 재시도에서 한 번 보낸다.
- **Yahoo 재시도:** HTTP 429나 5xx일 때만 2·4·8초를 기다리며 최대 3회 재시도한다. 다른 오류는 바로 실패한다. User-Agent는 정직한 값 그대로다(시험으로 확인).

### 8-5. 해설 검증

- **80 추가:** STRUCTURAL_INTEGERS에 스토캐스틱 과매수 기준선 80을 더했다. 과매도 기준선 20은 이미 있었다. 다른 값은 추가하지 않았다.
- **라운드별 재질문:** 한 라운드가 규칙을 어기면, 위반 내용을 알려 주고 그 라운드만 1회 다시 묻는다. 그래도 어기면 해설 전체를 버린다.
- **호출 상한:** 라운드 6개 × 최대 2회 = **12회**. 각 호출에는 따로 통신 재시도 1회가 있으므로, HTTP 요청은 최대 24회다.
- **기록:** 버려진 사유는 JSON의 `commentary.reason`과 `code`(rejected / unavailable / disabled)에 남는다. `live-report`에 `commentary_valid_share`(해설 유효 비율)와 사유별 횟수를 더했다.

### 8-6. 새 형식 메시지 예시 (모의 데이터 dry-run 2회)

- 모의 시장 데이터와 모의 Gemini 응답이다. 수치는 난수이고, 해설 문장은 형식을 보여 주려고 미리 써 둔 가짜 문장이다.
- 두 번 모두 `live/log.jsonl`은 생기지 않았고, 결과는 `live/dryrun/2026-11-06.json`에 남았다.

**해설 있음 (570자, 호출 6회)**

```
[SOXL 브리핑] 2026-11-06 (미국 종가 기준)

3일 내 큰 변동 경보: 정상
다음 거래일 ±5% 이상: 과거 같은 변동성 구간 42% (상승 23% / 하락 19%)
국면: 고변동 · 상승 추세
종가 2.28 (+3.66%) | E밴드 1.65~2.23
RSI 71.72 / Signal 71.88 | Sto %K 69.50 / %D 74.10
VIX 21.59 (1년 순위 72%)

AI 토론
- 기술: 종가가 E밴드 상단 근처이고 RSI가 Signal과 겹쳐 있다. 스토캐스틱은 80 기준선 아래로 내려왔다.
- 퀀트: T7 점수가 관찰 임계값 아래라 경보가 아니다. 백테스트에서도 경보 없이 오는 큰 움직임이 많았다.
- 국면: 실현변동성이 높은 국면이고 VIX 순위도 높은 편이다. 과거 같은 변동성 구간의 큰 움직임 빈도도 높았다.
- 비판: 확률은 보정되지 않았고 방향 정보도 없다. 과거 빈도는 예측이 아니다.
- 비판 반박: 높은 변동성만으로 큰 움직임을 단정할 수 없다는 점을 기억해야 한다.
요약: 경보는 없지만 변동성이 높은 구간이라 과거에는 큰 움직임이 잦았다는 데 의견이 모였다.
```

**해설 버림 (263자)**
- 모의 LLM이 "내일은 상승할 가능성이 크다"를 두 번 답했다. 다시 물은 뒤에도 위반이라 해설을 버렸다.
- JSON의 `commentary.reason`: `Violation: direction claim '상승할' (frequencies are not a forecast)`

```
[SOXL 브리핑] 2026-11-06 (미국 종가 기준)

3일 내 큰 변동 경보: 정상
다음 거래일 ±5% 이상: 과거 같은 변동성 구간 42% (상승 23% / 하락 19%)
국면: 고변동 · 상승 추세
종가 2.28 (+3.66%) | E밴드 1.65~2.23
RSI 71.72 / Signal 71.88 | Sto %K 69.50 / %D 74.10
VIX 21.59 (1년 순위 72%)

AI 토론
없음 (LLM 출력의 단계·수치·표현이 규칙과 달라 버렸다)
```

### 8-7. 시험 결과 (변경 뒤)

| 확인 | 결과 |
|---|---|
| 전체 `pytest` | **276 통과**, 7 건너뜀(MTS 진단) |
| 운영 브리핑 시험 | 27개 |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |

**바꾸지 않은 것:** T7 판정·결과·LOCK·카드·프로토콜, 고정 파라미터 파일(`0398a31c…`), `sync-store`, OOS 동결

### 8-8. main 병합 (PR을 만들지 못함)

- **원격 저장소에 `main` 브랜치가 없다.**
  - 원격 브랜치는 `ccr-05dd63a9-lbkkfr`과 `ccr-aca1f685-doc8np` 둘뿐이다.
  - 기본 브랜치(HEAD)가 `ccr-05dd63a9-lbkkfr` 자체다.
  - 그래서 main으로 가는 PR은 GitHub이 "base invalid"로 거부했다. main을 새로 만드는 것은 사용자 결정이라 하지 않았다.
- **6절의 "기본 브랜치에서만 정기 실행" 설명을 바로잡는다.** 기본 브랜치가 이 작업 브랜치이므로, Actions가 켜져 있다면 정기 실행(22:30 / 00:30 UTC)과 수동 실행 버튼은 지금 이미 이 브랜치에서 동작할 수 있다.
- **secrets가 없을 때의 보호:** 워크플로 맨 앞에 확인 단계를 넣었다. secrets 3개 중 하나라도 없으면 아무것도 가져오지도, 보내지도, 기록하지도 않고 정상 종료한다(값은 출력하지 않음). secrets를 등록하기 전의 정기 실행은 아무 일도 하지 않는다.
- `live-log` 브랜치는 어느 브랜치에도 합치지 않는다.

## 9. 최근 3년 빈도 추가 (결정 기록 26절, 2026-11-09)

### 9-1. 배경

- 연구 S3는 후보 없음으로 끝났다. T7과 브리핑 구성은 그대로 쓴다(사용자 확인 2026-11-09).
- 8-2의 참고표에서 2024~2026의 다음 거래일 ±5% 이상 빈도가 모든 분위에서 2010~2023보다 높았다(전체 43% 대 28%).
- 그래서 메시지가 2010~2023 빈도만 보여 주면 최근 시장의 큰 움직임 빈도를 낮게 보이게 한다. 최근 3년 빈도를 함께 보여 준다.
- 26절을 코드보다 먼저 커밋했다(`0cd3c20`). 코드는 `e8a68c2`다.

### 9-2. 정의 (서술 통계, 모델 아님)

- **자료:** 운영 데이터(`data/live`)의 SOXL 일봉. 브리핑이 매일 가져오는 막대로 매일 다시 계산한다.
- **표적:** T8 그대로(close_fixed, 1, any). 라벨은 기존 라벨 함수로 만든다(상승 ≥ +5%, 하락 ≤ −5%).
- **분위:** `rv_20_rank_252`와 `next_day_table.json`의 고정 경계 e1~e4(0.1500, 0.3810, 0.5952, 0.8135)를 그대로 쓴다. 표 파일은 읽기만 하고, SHA-256 `41ab832e…`는 그대로다(시험으로 확인).
- **대상 행:** 오늘 직전까지 다음 날 결과가 확정된 행 가운데 최근 756거래일.
  - 변동성 순위가 있고, 가져온 막대의 처음 130거래일(warm-up) 뒤의 행만 쓴다.
  - 오늘 행은 다음 날 결과가 없어 빠진다. 창의 마지막 행은 오늘 직전 거래일이다.
- **출력:** 오늘과 같은 분위의 행 수, ±5% 이상 비율, 상승 비율, 하락 비율(정수 %). 창 전체 행 수, 첫·끝 날짜, 창이 756행을 다 채웠는지도 JSON에 남긴다.
- **표본 부족:** 그 분위의 행이 30개 미만이면 "표본 부족"이다.
  - 메시지에는 비율 대신 행 수만 쓴다.
  - LLM 입력에도 비율을 넣지 않는다(행 수와 표본 부족 표시만).

### 9-3. 가져오기 길이

| 항목 | 막대 |
|---|---|
| 최근 행(창) | 756 |
| 오늘(다음 날 결과 없음) | 1 |
| 순위 계산(rv_20에 21막대, 순위에 252개 → 첫 순위는 272번째 막대) | 272 |
| warm-up | 130 |
| **필요 합계** | **1,159** |
| 여유 | 41 |
| **가져오는 길이 (`live/data.HISTORY_SESSIONS`)** | **1,200거래일** (이전 760) |

- 가져오기 시작일은 마지막 확정 거래일에서 정확히 1,200거래일 전 세션이다(NYSE 달력).
- 순위가 272번째 막대부터 나오므로 warm-up 130은 실제로는 걸리지 않는다. 지시대로 길이에는 더해 두었고, 코드에도 130 조건을 둔다.
- **T7 점수는 바뀌지 않는다.** T7 Feature 10개(`atr14_pct`, `rv_20`, `rv_60`, `rv_ratio`, `rv_20_rank_252`, `vol_ratio_5`, `vol_ratio_20`, `signed_vol_20`, `clv_vol_20`, `obv_chg_10`)는 모두 고정 길이 창이다. `obv_chg_10`은 누적합의 10일 차이라 시작점과 무관하다. 1,200막대와 마지막 800막대로 계산한 원점수가 같다(시험).
- 겹치는 날짜 대조(5절)의 참조 60일은 이제 약 4년 동안 기록 안에 남는다.
- 실제 Yahoo가 1,200거래일을 다 주지 않으면, 창은 받은 만큼만 채운다(`window_complete: false`). 막대가 700개뿐이면 창은 428행이다(시험).

### 9-4. 쓰임의 제한과 가드

- 이 값은 경보 단계·임계값·모델·보정에 쓰지 않는다. 메시지, 결과 JSON, LLM 입력, 실시간 기록에만 쓴다.
- `live/guard.DESCRIPTIVE = {"recent_next_day_frequency"}`라는 허용 목록을 두었다. 최근 빈도 계산은 시작할 때 `allow_descriptive`를 부르고, 목록에 없는 이름은 거부된다.
- **같은 운영 세션 안에서도 학습 쪽은 여전히 막힌다.** 모델 적합, 보정 적합, 임계값 선택(운영 데이터 순위로 시도해도), 데이터셋 구성 모두 `LiveDataMisuse`로 거부된다(시험).
- 최근 값을 엉터리 값(99%)으로 바꿔 넣어도 T7 원점수와 최종 단계가 같다(시험).
- 최근 빈도 계산이 실패하면 그 부분만 "계산 불가"로 쓰고 브리핑은 계속한다. 가드 거부는 실패로 삼키지 않고 그대로 올린다.

### 9-5. 메시지, LLM, 실시간 기록

- **메시지 줄**
  - 보통: `다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 56% (최근 상승 34% / 하락 22%)`
  - 표본 부족: `다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 표본 부족 (11행)`
  - 계산 불가: `다음 거래일 ±5% 이상: 같은 변동성 구간 과거 42% · 최근 3년 계산 불가`
  - 과거(2010~2023) 상승·하락 비율은 메시지에서 빼고 JSON에 남긴다.
- **LLM 입력 `next_day`:** 기존 값에 `recent_window_sessions`(756), `recent_rows`, `recent_sample_short`, 그리고 표본이 충분할 때만 `recent_event_rate_pct`, `recent_up_rate_pct`, `recent_down_rate_pct`를 더했다.
  - 수치 잠금과 방향 표현 금지는 그대로다. 최근 값을 인용하면 통과하고, 바꾼 숫자나 "하락할" 같은 표현은 거부된다(시험).
  - 규칙 문구에 "recent_로 시작하는 최근 3년 값도 과거 빈도일 뿐 예측이 아니다"를 더했다. 프롬프트 판은 `live-v2`다.
- **결과 JSON `next_day.recent`:** 위 출력 전부와 `role: "descriptive"`, 고정 문구 `recent_note`.
- **실시간 기록 brief 줄:** `recent_event_rate_pct`, `recent_up_rate_pct`, `recent_down_rate_pct`, `recent_rows`(같은 분위 행), `recent_window_rows`(창 전체), `recent_sample_short`.

### 9-6. 모의 데이터 dry-run (1회)

- 모의 시장 데이터(난수 가격 경로)와 모의 Gemini 응답이다. 수치는 난수이고 해설 문장은 형식을 보여 주려고 미리 써 둔 가짜 문장이다. 이 빈도 숫자에는 아무 의미가 없다.
- `live/log.jsonl`은 생기지 않았고, 결과는 `live/dryrun/2026-11-06.json`에 남았다(476자, 해설 유효, 호출 6회).
- 최근 창: 756행(2023-11-01~2026-11-05), 같은 분위(Q4) 180행.

```
[SOXL 브리핑] 2026-11-06 (미국 종가 기준)

3일 내 큰 변동 경보: 높은 경고
다음 거래일 ±5% 이상: 같은 변동성 구간 과거 30% · 최근 3년 26% (최근 상승 13% / 하락 13%)
국면: 중간 변동 · 상승 추세
종가 2.12 (-2.99%) | E밴드 2.11~2.85
RSI 29.86 / Signal 41.29 | Sto %K 13.37 / %D 19.64
VIX 21.08 (1년 순위 61%)

AI 토론
- 기술: 입력 수치로만 해설한다.
- 퀀트: 같은 변동성 구간의 큰 움직임 빈도는 과거 30%, 최근 3년 26%였다.
- 국면: 입력 수치로만 해설한다.
- 비판: 입력 수치로만 해설한다.
- 비판 반박: 최근 3년 빈도도 과거 빈도일 뿐 방향을 알려 주지 않는다.
요약: 경보 단계는 그대로이며, 같은 변동성 구간의 과거 빈도와 최근 3년 빈도를 함께 보되 둘 다 예측이 아니라는 데 의견이 모였다.
```

### 9-7. 시험 결과

| 확인 | 결과 |
|---|---|
| 전체 `pytest` | **295 통과**, 7 건너뜀(MTS 진단, OOS 봉인) |
| 운영 브리핑 시험 | 35개 (새로 8개) |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |

새 시험:
- 고정 경계: 다른 경계를 넣으면 결과가 달라진다. 표 파일은 실행 뒤에도 바이트가 같다.
- 756행 창: 창 끝은 오늘 직전 거래일이고, 따로 센 값(다음 종가 대비 수익률, 고정 경계)과 행 수·비율이 같다. 짧은 기록에서는 창이 짧다고 표시된다.
- 표본 부족 표시: 메시지 줄과 LLM 입력에서 비율이 빠진다.
- 가드 허용·차단: 허용 목록 밖 이름은 거부되고, 같은 세션의 학습·보정·임계값·데이터셋 경로는 계속 막힌다.
- 메시지 형식: 세 경우의 줄이 지정된 문구와 정확히 같다.
- 가져오기 1,200거래일과 T7 원점수 불변, JSON·실시간 기록 필드, 단계 불변, LLM 인용 허용과 날조·방향 거부.

**바꾸지 않은 것:** T7 판정·결과·LOCK·카드·프로토콜, 고정 파라미터 파일, `next_day_table.json`(2010~2023 표와 분위 경계), `sync-store`, OOS 동결.

### 9-8. 한계

- 최근 756행은 매일 한 칸씩 움직이므로 숫자가 날마다 조금씩 바뀐다. 같은 분위 행은 보통 100~200개 안팎이라 한두 번의 큰 움직임으로 몇 %포인트씩 달라질 수 있다.
- Yahoo 수정주가는 가져올 때마다 다시 계산된다. 배당이 들어오면 과거 종가 비율이 아주 조금 바뀌지만, ±5% 판정에는 거의 영향이 없다.
- 최근 3년(2023-11 무렵부터)은 2024~2026과 대부분 겹친다. 이 값은 그 구간의 서술일 뿐, 새 평가나 증거가 아니다.

## 10. 첫 실제 실행과 수정 (결정 기록 27절, 2026-11-09)

### 10-1. 첫 실제 실행 (run 42593463475, send)

| 시각(UTC) | 데이터·대조·T7 | 텔레그램 | 해설 | 실시간 기록 |
|---|---|---|---|---|
| 09:27 | 정상(60일 대조 일치, 2026-11-06 정상, 원점수 0.023881) | **403 Forbidden** | 버림(잘림) | `error` 줄 1개 |
| 09:59 (같은 run 재실행) | 정상 | **성공** | 버림(잘림) | `brief` 줄 1개, `sent: true` |

- 09:27의 403 뒤에 brief 줄이 남지 않았기 때문에, 재실행이 같은 날을 정상으로 보낼 수 있었다(설계대로).
- 09:59 재실행이 성공했으므로, 403 원인(사용자 쪽 설정)은 그 사이에 해결된 것으로 보인다.
- 실제 2026-11-06 값으로 본 새 경보 줄: JSON의 `soxl_rv_20` 2.3917(반올림된 값)로 계산하면 기준 폭은 약 ±52%다. 메시지라면 `3일 내 큰 변동 경보: 정상 (기준 ±52%)`가 된다.

**Gemini 원문** (`live-log` 브랜치 `live/briefs/2026-11-06.json`의 두 판; 시험 자료 `tests/fixtures/live/gemini_first_run_2026-11-09.json`에 그대로 옮김)

| 시도 | 질문 | 답 원문 | prompt / output / total | 종료 사유 |
|---|---|---|---|---|
| 09:27 | technical 1차 | `` `: 5, `vol_rank`: 0.9722\n\n4.  `` | 863 / 20 / 1,459 | MAX_TOKENS |
| 09:27 | technical 재질문 | `: RSI는 30.44, Signal은 29.98이며` | 903 / 19 / 1,499 | MAX_TOKENS |
| 09:59 | technical 1차 | `, MA5는 58.96, MA20은 90.29이며 E` | 863 / 23 / 1,459 | MAX_TOKENS |
| 09:59 | technical 재질문 | `{"stage": "NORMAL", "opinion": "종가는 45.97로 MA5(58` | 903 / 24 / 1,499 | MAX_TOKENS |

- **원인:** total − prompt − output ≈ 575로, 응답 상한 600에서 출력 20여 개를 뺀 값과 같다. 상한이 생각 토큰을 포함하므로(아래 문서) 생각에 상한을 거의 다 쓰고 답이 잘린 것으로 본다.
  - `thoughtsTokenCount`를 기록하지 않았으므로 추정이다. API의 원래 응답 문서는 저장하지 않아, 원문은 추출된 텍스트와 사용량뿐이다.
  - 사용자가 말한 `` `: 5, `vol_rank`: 0.9722 … `` 원문은 09:27 판(커밋 `81aae42`)이다. 09:59 재실행이 같은 파일을 덮어써, 지금 파일에는 09:59 판(`29370c9`)이 있다. 시험 자료에는 두 판 4개를 모두 넣었다.

### 10-2. Gemini 응답 처리

**근거 문서 (열람일 2026-11-09)**
- API 참조: `https://ai.google.dev/api/generate-content` (→ `aistudio.google.com/api-reference/generate-content`)
- 생각 안내: `https://ai.google.dev/gemini-api/docs/thinking` (→ `aistudio.google.com/docs/thinking`)
- 모델 페이지: `https://aistudio.google.com/docs/models/gemini-3.6-flash`

| 수정 | 문서 근거 (인용) |
|---|---|
| `thought: true`인 part를 답에서 뺀다 | Part `thought`: "Indicates if the part is thought from the model." |
| `thinkingConfig.thinkingLevel`을 모델의 최저 수준으로 | thinkingLevel: "Recommended for Gemini 3 or later models. Use with earlier models results in an error." 값: `MINIMAL`("Little to no thinking"), `LOW`, `MEDIUM`, `HIGH`. 생각 안내 표: gemini-3.6-flash 기본 medium, 지원 minimal/low/medium/high |
| `maxOutputTokens` 600 → 2,048 | 생각 안내: "sets the maximum number of tokens a response can generate, including thought tokens" (Interactions API 설명). 모델 출력 한도 65,536 |
| `responseMimeType: "application/json"` | "`application/json`: JSON response in the response candidates." |
| `finishReason` `MAX_TOKENS`면 잘림 | "`MAX_TOKENS`: The maximum number of tokens as specified in the request was reached." |
| 생각 토큰 기록 | UsageMetadata `thoughtsTokenCount`: "Number of tokens of thoughts for thinking models." |

**모델별 생각 설정** (생각 안내의 "Levels Supported" 표)
- `MINIMAL`: gemini-3.6-flash(기본 모델), gemini-3.5-flash-lite, gemini-3-flash-preview, gemini-3.1-flash-lite-image
- `LOW`(minimal이 없는 모델): gemini-3.8-flash, gemini-4-argon, gemini-3.1-pro-preview, gemini-3-pro-preview
- 보내지 않음: 그 밖의 모델(2.5 계열 포함, 모르는 모델). thinkingLevel은 이전 모델에 보내면 오류이고, 2.5 계열의 thinkingBudget 값은 읽은 문서에서 확인하지 못했다.
- 주의: 생각 안내 본문은 Interactions API(`thinking_level`) 기준으로 쓰여 있다. generateContent의 `thinkingConfig.thinkingLevel` 필드와 값 이름은 API 참조에서 확인했다.

**2,048의 근거**
- 상한에 생각 토큰이 들어간다. 첫 실행에서는 생각에 약 575토큰이 쓰였다.
- 답은 한국어 3문장 이하 JSON이라 수백 토큰이면 된다. 생각을 최소로 둔 상태에서 2,048이면 둘 다 들어갈 여유가 있다.
- 모델 출력 한도(65,536)보다 훨씬 작아, 한 번의 잘못된 응답이 비용을 크게 늘리지 않는다.

**잘림 재요청**
- `MAX_TOKENS`면 그 답을 `truncated: true`로 기록하고, 한도를 2배(4,096)로 올려 1회만 다시 묻는다. 규칙 위반 재질문(24-4)과는 따로 센다.
- 상한:
  - 규칙 질문: 6라운드 × 2 = 12회
  - 잘림 재요청: 질문마다 1회, 최대 12회
  - **총 24회**. 통신 재시도까지 포함하면 HTTP 최대 48회다.
- 마지막 답이 잘림이면 해설을 버리고, 메시지에 "없음 (LLM 응답이 길이 한도에서 잘려 버렸다)"라고 쓴다(`code: truncated`).
- 기록 필드: `truncation_retry`, `max_output_tokens`, `truncated`, `usage.thinking_tokens`, `usage.thought_parts_dropped`, `usage.finish_reason`, `truncated_calls`. 프롬프트 판은 `live-v3`다.

**보충: 수치 잠금의 이름 숫자 (dry-run에서 발견)**
- "T7"의 7을 입력에 없는 숫자로 읽어, T7을 언급한 해설이 모두 버려지고 있었다. 퀀트 역할의 임무 문구가 "T7 점수"를 쓰라고 하니 실제로 일어날 수 있다.
- 영문자·밑줄 바로 뒤의 숫자(T7, MA20, rv_20)는 숫자로 세지 않게 고쳤다. 따로 쓴 숫자("7%")는 여전히 거부된다(시험).

### 10-3. 텔레그램 오류 안내

- HTTP 오류이면 응답 본문의 `description`을 읽어 `Telegram HTTP 403: Forbidden: bot can't initiate conversation with a user`처럼 남긴다. 토큰과 chat id는 가린다.
- 아래 경우에는 CLI가 Actions 로그에 `::error title=텔레그램 전송 실패::<힌트> (<오류>)`를 찍는다.

| 상태 | Telegram description | 힌트 |
|---|---|---|
| 403 | bot can't initiate conversation with a user | 봇 대화창에서 Start(시작)를 누르지 않았다 |
| 403 | bots can't send messages to bots | chat id에 봇 자신의 id가 들어 있다 |
| 403 | bot was blocked by the user | 사용자가 봇을 차단했다 |
| 400 | chat not found | chat id가 틀렸다 |

- 전송이 실패한 날은 brief 줄이 남지 않으므로, 재실행(수동 또는 00:30 재시도 일정)이 같은 날을 다시 보낸다. 지금 동작 그대로이고, 시험으로 확인했다.

### 10-4. 경보 줄의 오늘 기준 폭

- **정의:** T7 라벨 `barrier_vol, 3, any`의 장벽. 라벨 함수와 같은 `labels.events.threshold_series`로 계산한다.
  - 폭 = k × σ20 × √h, k = 2, h = 3
  - σ20 = 오늘까지 20개 일간 로그수익률의 표본표준편차
  - 상단 장벽 = 종가 × (1 + 폭), 하단 장벽 = 종가 × (1 − 폭). 다음 3거래일 안에 고가가 상단에, 또는 저가가 하단에 닿으면 사건이다.
- **메시지:** `3일 내 큰 변동 경보: 정상 (기준 ±31%)`. 이 라벨은 상·하가 대칭이라 보통 ±로 쓴다. 다르면 `(기준 +31% / −24%)`로 쓴다. 판단 보류(ABSTAIN)일 때는 붙이지 않는다.
- **JSON:** `t7_barrier`(up_pct, down_pct, up_level, down_level, k, vol_window, horizon, `role: descriptive`)
- **LLM 입력:** `quant.barrier_up_pct`, `quant.barrier_down_pct`. 수치 잠금이 적용되어, 바꾼 폭은 거부된다(시험).
- **실시간 기록 brief 줄:** `barrier_up_pct`, `barrier_down_pct`
- **쓰임의 제한:**
  - 경보 단계 계산에는 쓰지 않는다. 폭을 다른 값으로 바꿔 넣어도 원점수와 단계가 같다(시험).
  - 운영 데이터 가드의 서술 통계 허용 목록에 `t7_barrier_width`를 더했다.

### 10-5. Actions 경고

| 항목 | 이전 | 이후 | 근거 |
|---|---|---|---|
| actions/checkout | v4 | **v7.0.1** | action.yml `runs: using: node24`(v5.0.0부터). v7.0.1이 최신(2026-07-20). v7.0.0 노트에 runner 요구사항 없음 |
| actions/setup-python | v5 | **v7.1.0** | action.yml `using: 'node24'`(v6.0.0 "Upgrade to node 24"). v7.1.0이 최신(2026-10-22). v7.0.0에서 `pip-install` 입력이 빠졌는데, 이 워크플로는 쓰지 않는다 |
| runs-on | ubuntu-latest | **ubuntu-24.04** | runner-images 공지 #14748: ubuntu-latest가 26.04로 바뀐다. 2026-10-19에 시작해 2026-11-19 완료 예정이고, 되돌리려면 `ubuntu-24.04`를 지정하라고 안내한다 |

- Python 3.13은 `actions/python-versions` 목록에 3.13.18이 24.04용과 26.04용 모두 있다. 어느 쪽이든 설치되지만, 실행 환경이 갑자기 바뀌지 않도록 24.04로 고정했다.
- Node 20 지원 종료 일정을 알리는 GitHub 공지 원문은 찾지 못했다. 근거는 각 action의 action.yml과 릴리스 노트다.
- 워크플로 YAML 구문 검사를 통과했다. 실제 Actions 실행은 다음 정기 실행이나 수동 실행에서 확인된다.

### 10-6. 모의 데이터 dry-run

- 모의 시장 데이터(난수 가격)와 모의 Gemini 응답이다. 시장 수치에는 의미가 없다.
- 두 경우 모두 `live/log.jsonl`이 생기지 않았다. 요청은 매번 `maxOutputTokens` 2,048(재요청 4,096), `thinkingLevel` MINIMAL, `responseMimeType` application/json이었다.

**(가) 실제 실패 원문을 모의 응답으로 넣은 경우**
- 결과: 해설 버림, `code: truncated`
- 호출 4회: technical 1차 2,048 → 잘림 재요청 4,096 → 규칙 재질문 2,048 → 잘림 재요청 4,096. 모두 MAX_TOKENS였다.
- 메시지 287자:

```
[SOXL 브리핑] 2026-11-06 (미국 종가 기준)

3일 내 큰 변동 경보: 높은 경고 (기준 ±16%)
다음 거래일 ±5% 이상: 같은 변동성 구간 과거 30% · 최근 3년 26% (최근 상승 13% / 하락 13%)
국면: 중간 변동 · 상승 추세
종가 2.12 (-2.99%) | E밴드 2.11~2.85
RSI 29.86 / Signal 41.29 | Sto %K 13.37 / %D 19.64
VIX 21.08 (1년 순위 61%)

AI 토론
없음 (LLM 응답이 길이 한도에서 잘려 버렸다)
```

**(나) 고친 형식의 응답(생각 part 1개 + JSON 답, STOP)**
- 결과: 해설 통과. 호출 6회, 잘림 0회.
- 생각 part는 버려졌고(`thought_parts_dropped: 1`), 생각 토큰 180이 기록되었다.
- 메시지 509자:

```
[SOXL 브리핑] 2026-11-06 (미국 종가 기준)

3일 내 큰 변동 경보: 높은 경고 (기준 ±16%)
다음 거래일 ±5% 이상: 같은 변동성 구간 과거 30% · 최근 3년 26% (최근 상승 13% / 하락 13%)
국면: 중간 변동 · 상승 추세
종가 2.12 (-2.99%) | E밴드 2.11~2.85
RSI 29.86 / Signal 41.29 | Sto %K 13.37 / %D 19.64
VIX 21.08 (1년 순위 61%)

AI 토론
- 기술: 종가가 E밴드 하단 아래이고 RSI가 Signal 근처다.
- 퀀트: T7 단계는 입력 그대로이고, 오늘 3일 기준 폭은 ±16%다.
- 국면: 실현변동성과 VIX 순위로 본 국면을 설명한다.
- 비판: 확률은 보정되지 않았고 과거 빈도는 예측이 아니다.
- 비판 반박: 기준 폭은 변동성에서 나온 정의일 뿐 방향을 알려 주지 않는다.
요약: 경보 단계는 그대로이며, 기준 폭과 과거·최근 빈도 모두 예측이 아니라는 데 의견이 모였다.
```

### 10-7. 시험 결과

| 확인 | 결과 |
|---|---|
| 전체 `pytest` | **310 통과**, 7 건너뜀(MTS 진단, OOS 봉인) |
| 운영 브리핑 시험 | 50개 (새로 15개) |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |

- 전체 실행 중 한 번, 기존 우연 의존 시험(`test_study_firewall.py::test_sample_gate_answers_one_bit_once_per_approved_checkpoint`)이 실패했다. 단독 실행과 재실행에서는 통과했다. 이전 세션에서도 기록된 우연 실패와 같은 종류이며, 이번 변경과 관계없다.

새 시험:
- 요청 설정: 기본 모델 MINIMAL, 다른 모델별 수준, 모르는 모델이면 생각 설정 없음, 2,048, JSON MIME, 호출 상한 24
- 실제 실패 원문 4개: 잘림으로 기록, 2배 한도로 재요청, `code: truncated`
- 잘림 뒤 회복, 생각 part가 섞인 정상 응답, ```json 코드 블록 응답
- 텔레그램: 403·400 네 경우의 description과 힌트, `::error::` 출력, 가림
- 전송 실패한 날 재실행
- 기준 폭: 따로 계산한 값과 일치, 메시지·JSON·LLM·기록 반영, 단계 불변, 비대칭 표기, LLM 인용 허용과 변조 거부
- 이름 숫자(T7)는 허용, 따로 쓴 숫자는 거부

**바꾸지 않은 것:** T7 판정·결과·LOCK·카드·프로토콜, 고정 파라미터, `next_day_table.json`, `sync-store`, 경보 단계 계산.

### 10-8. 외부 스케줄러(cron-job.org) 전환 (27절 추가, 사용자 결정 2026-11-09)

**바뀐 점**
- **이유:** GitHub의 `schedule` 실행은 지연되거나 빠지는 일이 잦다. 이제 cron-job.org가 정한 시각에 GitHub REST API로 `workflow_dispatch`를 호출한다.
- **실행 모드:** `workflow_dispatch` 입력 `mode`는 send, dry-run, retry 세 가지다.

| 실행 | 명령 | 실시간 기록 커밋 |
|---|---|---|
| dispatch `send` | `soxl-alert brief --send` | 함 |
| dispatch `retry` | `soxl-alert brief --send --retry` | 함(바뀐 것이 있을 때만) |
| dispatch `dry-run` | `soxl-alert brief --dry-run` | 안 함 |
| schedule (예비) | `soxl-alert brief --send --retry` | 함(바뀐 것이 있을 때만) |

- **retry 모드:** 그 거래일을 이미 보냈으면 ALREADY_BRIEFED로 조용히 끝나고 기록도 바꾸지 않는다. 아직 안 보냈으면 send와 똑같이 보낸다.
- **schedule:** 예비 한 줄만 남겼다. `0 1 * * 2-6`, 즉 01:00 UTC 화~토(한국 10:00)이고 retry 모드로 돈다. 이전의 22:30·00:30 UTC 두 줄은 지웠다.

**겹친 실행**
- `concurrency: live-brief`, `cancel-in-progress: false`는 그대로다.
- GitHub 문서(`docs.github.com`, 워크플로 동시성, 2026-11-09 열람): 같은 그룹은 한 번에 하나만 실행되고, 나중 실행은 대기한다. "By default, any existing pending job or workflow in the same concurrency group will be canceled and the new queued job or workflow will take its place."
- 즉 실행 중인 것이 하나 있고 둘이 더 들어오면, 먼저 대기하던 것은 취소된다.
- 그래도 전송은 빠지지 않는다. 대신 들어선 실행이 retry나 send면, 그날을 아직 안 보냈을 때 보내기 때문이다(시험). 취소될 수 있는 대기 dry-run은 전송·기록이 없다.

**외부 호출 형식** (GitHub REST API "Create a workflow dispatch event", 2026-11-09 열람)

```
POST https://api.github.com/repos/Jinzin71/SOXL_Alert_ai/actions/workflows/live-brief.yml/dispatches

헤더
  Accept: application/vnd.github+json
  Authorization: Bearer <토큰>
  X-GitHub-Api-Version: 2026-03-10
  Content-Type: application/json

본문 (send)
  {"ref":"ccr-05dd63a9-lbkkfr","inputs":{"mode":"send"}}
본문 (retry)
  {"ref":"ccr-05dd63a9-lbkkfr","inputs":{"mode":"retry"}}
```

- **응답:** 성공하면 204(본문 없음)다. 본문에 `"return_run_details": true`를 넣으면 실행 id가 담긴 200이 온다.
- **토큰:** fine-grained personal access token. 저장소는 `Jinzin71/SOXL_Alert_ai` 하나만 고르고, 권한은 문서가 요구하는 "Actions" repository permissions (write)만 준다.
  - 이 토큰은 cron-job.org에 저장된다. 같은 권한으로 워크플로 실행 취소·재실행 등도 할 수 있으므로, 만료일을 두고 이 저장소에만 쓴다.
  - 저장소 secrets(Gemini·텔레그램)와는 별개이고, 코드나 기록에 넣지 않는다.
- **API 버전 헤더:** 현재 문서 예시의 값(2026-03-10)을 적었다.
- **ref:** 워크플로 파일이 있는 브랜치여야 한다. 지금은 작업 브랜치 `ccr-05dd63a9-lbkkfr`이고, 기본 브랜치를 바꾸면 함께 바꾼다.

**시각 제안** (참고, 결정은 사용자)
- 막대가 확정되는 시각은 미국 장 마감 16:00 ET + 15분이다.
  - 겨울(EST, 지금): 21:15 UTC = 한국 06:15
  - 여름(EDT): 20:15 UTC = 한국 05:15
- 예: 한국 07:00 화~토에 send, 08:30 화~토에 retry. 예비 schedule은 10:00이다.
- 너무 이르면 "데이터 없음"이 기록되고, 뒤의 retry가 보낸다.
- 미국 휴장일 다음 날 아침의 실행은 "데이터 없음"으로 끝나고 보내지 않는다(지금 동작).

**시험 (새로 3개)**
- 워크플로 구조: 선택지 3개, schedule 한 줄, concurrency 설정. 모드별 명령 인자와 커밋 여부를 워크플로 식 그대로 평가해 확인한다.
- 같은 날 send → retry → 예비 schedule(retry)이면 전송은 1회이고, 첫 전송 뒤 실시간 기록 파일이 바이트 단위로 같다.
- 대기 중이던 send가 취소되고 retry가 대신 실행되면 retry가 1회 보내고, 그 뒤의 send는 보내지 않는다.

**확인:** 전체 `pytest` **313 통과**, 7 건너뜀. `ruff check`, `ruff format --check` 통과. 워크플로 YAML 구문 확인.
