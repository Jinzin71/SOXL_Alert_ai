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
