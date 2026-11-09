# SOXL AI 급등·급락 조기경보 연구소
## Claude Code 이식용 실행 계획서 및 마스터 프롬프트

> 목적: SOXL의 OHLCV와 기술적 보조지표를 이용해 급등·급락 가능성을 조기에 탐지하는 연구 시스템을 구축한다.  
> 핵심 원칙: AI 에이전트 토론은 가설 생성·비판에 사용하고, 모델 채택은 시간 순서 검증과 OOS 결과로 결정한다.  
> 이 문서는 Claude Code가 저장소와 데이터 환경을 먼저 조사하고, 필요한 커넥터를 사용자가 연결한 뒤 단계적으로 구현하도록 지시한다.

---

# 0. 시작 전 안내 — 커넥터/MCP 연결

Claude Code의 MCP 연결 방식은 실행 환경(로컬 Claude Code, Claude Code Web/Cloud, IDE, OS)에 따라 다르다. 먼저 현재 환경에서 사용 가능한 MCP/커넥터 목록과 연결 상태를 확인한다. 이 문서는 특정 MCP 서버가 이미 설치되어 있다고 가정하지 않는다.

## 추천 연결 우선순위

### 필수 또는 강력 권장

1. **GitHub MCP / GitHub 연결**
   - 목적: 저장소 탐색, 이슈·PR·브랜치 작업, 변경사항 추적.
   - 권한: 최소 권한 원칙. 가능하면 해당 저장소만 접근하게 하고, 필요 없는 조직·저장소 권한은 주지 않는다.
   - 자동으로 main에 직접 커밋하지 않는다. 작업 브랜치를 만들고 사용자 검토 후 PR을 제안한다.
   - Claude Code의 GitHub CLI(`gh`) 사용이 이미 가능한 환경이면 MCP를 중복 설치하지 말고 기존 인증 경로를 우선 검토한다.

2. **Filesystem MCP 또는 Claude Code의 기본 파일 접근**
   - 목적: 프로젝트 폴더와 CSV, 설정, 실험 로그, 보고서를 읽고 작성.
   - 로컬 실행이면 프로젝트 루트로 범위를 제한한다.
   - 클라우드 실행이면 업로드·마운트된 파일과 작업 디렉터리를 확인한다.
   - 파일 접근용 MCP가 이미 충분하다면 별도 설치하지 않는다.

### 선택적 — 필요할 때만 연결

3. **Context7 MCP**
   - 목적: LightGBM, XGBoost, Optuna, pandas, scikit-learn 등의 현재 공식 문서와 API 확인.
   - 패키지 API가 불확실하거나 버전 차이가 발생할 때 활용한다.
   - 문서 확인용이며, 금융 데이터나 검증 결과의 근거를 대체하지 않는다.

4. **웹 검색 / Fetch MCP**
   - 목적: 공식 문서, 데이터 공급자 문서, SOXL·SOXX 지표 정의 확인.
   - 외부 가격 데이터 접근이 필요할 때 공급자 약관·인증·요청 제한을 확인한다.
   - 네트워크 차단이 있으면 이를 명시하고, 데이터를 임의 생성하거나 제한을 우회하지 않는다.

5. **Issue/Project 관리 커넥터**
   - 목적: 장기 작업의 단계, 실험, 결함을 이슈로 관리.
   - GitHub Issues/Projects로 충분하면 별도 프로젝트 관리 커넥터는 설치하지 않는다.

## 설치 명령 및 공식 참고 링크

**Context7 — 공식 라이브러리 문서 검색 (권장)**

Claude Code에서 설치 절차를 실행한다:

```bash
npx ctx7 setup --claude
```

또는 Claude Code 플러그인 방식:

```text
/plugin install context7@claude-plugins-official
```

라이브러리/API 구현 시 Context7로 현재 버전의 문서를 확인한다. 인증이 필요한 경우 제공되는 OAuth 절차를 이용하며, API key를 채팅이나 저장소에 붙여넣지 않는다.

**GitHub — 선택 사항**

먼저 GitHub CLI 인증과 저장소 상태를 확인한다:

```bash
gh auth status
git status --short --branch
```

GitHub CLI로 충분하면 별도 MCP를 추가하지 않는다. 이슈·PR을 MCP로 다룰 필요가 있을 때만 GitHub 공식 MCP Server의 최신 설정 안내를 따라 연결한다. 토큰은 최소 권한 및 저장소 범위로 제한하고, Markdown, `.mcp.json`, 코드, Git에 하드코딩하지 않는다.

**MCP 연결 상태 확인**

Claude Code에서 `/mcp`를 실행하거나 CLI에서 다음을 확인한다:

```bash
claude mcp list
```

프로젝트별 설정은 `.mcp.json`에 둘 수 있지만 인증정보는 커밋하지 않는다. 서버 권한과 범위를 확인하고, 사용자 승인 없이 새 MCP 서버를 자동 연결하지 않는다.

공식 참고:
- Claude Code MCP: https://code.claude.com/docs/en/mcp
- Context7 Claude Code: https://context7.com/docs/clients/claude-code
- Context7 CLI: https://context7.com/docs/clients/cli
- GitHub MCP Server: https://github.com/github/github-mcp-server

## 연결 절차 — Claude Code가 먼저 수행할 것

- [ ] 현재 실행 환경을 판별한다: 로컬 / 클라우드 / IDE.
- [ ] 저장소, 브랜치, Git 상태, 프로젝트 루트, 데이터 위치를 확인한다.
- [ ] 현재 연결된 MCP 및 커넥터를 나열하고 각각의 기능·권한을 설명한다.
- [ ] 위 우선순위에 따라 이미 가능한 기능은 재설치하지 않는다.
- [ ] 필요한 연결이 없으면 **정확한 공식 설정 안내와 필요한 권한**을 제시한다.
- [ ] 사용자가 연결을 완료하기 전에는 인증정보·토큰을 요청하거나 연결 성공을 주장하지 않는다.
- [ ] 연결 확인 후 README 및 프로젝트 파일을 조사하고 Phase 1을 시작한다.

### 보안 원칙

- API key, access token, cookie, account number, broker credentials를 코드·로그·프롬프트·Git에 기록하지 않는다.
- `.env`는 Git에서 제외하고 `.env.example`에는 변수명만 둔다.
- 커넥터 권한은 최소화한다. 거래 실행 권한은 이 프로젝트에 부여하지 않는다.
- 비공개/유료 자료나 웹사이트 내부 로직에 대한 무단 접근, 인증·접근 제어 우회는 하지 않는다.
- 실제 매매 주문 기능은 개발 범위 밖이다. 알림 시스템만 구현한다.

---

# 1. 프로젝트 목표 및 산출물

## 목표

SOXL 전용 조기경보 시스템을 개발한다. 시스템은 다음을 출력한다.

- 급등 확률
- 급락 확률
- 일반 움직임 확률
- 1·3·5거래일 예측 기간별 경보
- WATCH / WARNING / HIGH ALERT 단계
- 현재 시장 국면과 주요 근거 Feature
- 모델 간 의견 차이와 신뢰도
- 최근 검증 성과, 발생 빈도 및 실패 사례

**경보는 확률적 추정이며 매매 지시가 아니다.** 실제 주문·포지션 관리 기능은 구현하지 않는다.

## 핵심 산출물

- 재현 가능한 데이터 파이프라인
- 지표·Feature·Label 구현 및 테스트
- 여러 기준 모델과 후보 모델
- AI 다중 에이전트 연구/비평 기록
- Walk-forward / purged validation 결과
- 모델 등록 및 버전 기록
- CLI 경보 실행
- Markdown 및 JSON 리포트
- README, 환경 설정, 테스트
- 최종 연구 보고서와 제한사항

---

# 2. 프로젝트 구조 제안

기존 저장소가 있으면 먼저 구조를 조사한다. 이 구조는 새 프로젝트의 제안이며, 사용자 승인 없이 기존 파일을 대량 이동하거나 덮어쓰지 않는다.

```text
soxl_alert_ai/
├── data/
│   ├── raw/                 # 원본 CSV (gitignore)
│   ├── processed/
│   └── external/
├── config/
│   ├── default.yaml
│   └── label_scenarios.yaml
├── src/soxl_alert/
│   ├── data/
│   │   ├── loader.py
│   │   └── validation.py
│   ├── indicators/
│   │   ├── rsi.py
│   │   ├── stochastic.py
│   │   ├── price_bands.py
│   │   └── volume.py
│   ├── features/
│   ├── labels/
│   ├── models/
│   ├── agents/
│   │   ├── technical_agent.py
│   │   ├── quant_agent.py
│   │   ├── regime_agent.py
│   │   ├── critic_agent.py
│   │   └── debate.py
│   ├── validation/
│   ├── alert/
│   ├── reports/
│   └── cli.py
├── tests/
├── experiments/
│   ├── experiment_log.csv
│   └── agent_debate/
├── reports/
├── artifacts/                # models (gitignore or LFS decision)
├── pyproject.toml
├── .env.example
├── .gitignore
├── README.md
└── CLAUDE.md
```

---

# 3. Data and indicator requirements

## Input data

Daily SOXL OHLCV:
- Date
- Open
- High
- Low
- Close
- Volume

Additional datasets are optional:
- SOXX OHLCV
- Nasdaq-100 proxy
- VIX
- Semiconductor breadth / index data

If external datasets are not available, disable related features with explicit diagnostics. Never fabricate values.

## Data validation

- Dates parse correctly and are strictly ordered.
- Duplicate dates and missing trading sessions are reported.
- OHLC consistency is checked (`High >= Open/Close`, `Low <= Open/Close`).
- Corporate-action-adjusted and unadjusted fields are distinguished.
- Source, retrieval date, timezone, and adjustment convention are recorded.
- Train/test split follows chronology.
- No future information is included in features.
- Data file schema is validated with actionable errors.

## Indicators from the supplied chart

Initial target configurations:
- RSI(14)
- RSI signal(9)
- Stochastic %K(12,5)
- Stochastic %D(5)
- E_상한 / E_중심 / E_하한
- Volume

**Important:** The chart vendor's E-band formula is unknown. Do not claim it is Bollinger Bands without evidence. Implement a pluggable band interface. If its exact formula cannot be established, mark vendor-band replication as pending and implement a clearly named standard alternative for experiments.

Validate indicator values against a trusted reference or manually computed sample. Document differences in smoothing, initialization, and lookback behavior.

## Feature groups

- RSI level, 1/3/5-day changes, RSI-signal spread, overbought/oversold duration, local extrema/divergence candidates
- Stochastic K/D, spread, crossover events, zone duration
- Price-band distances, band width and changes, center slope, crossing/breach events
- OHLC returns, gaps, range, ATR/Close, realized volatility
- Volume divided by 5/20-day moving averages, signed-volume proxies
- SOXX and market-regime features, only if available at the forecast timestamp
- Lags and rolling statistics; all rolling calculations use past/current observations only

Every feature has a description, formula, data availability timestamp, and unit.

---

# 4. Label design and event definitions

Build independent labels for horizons of 1, 3, and 5 trading sessions.

Initial candidate thresholds (not presumed optimal):
- 1 session: ±5%
- 3 sessions: ±8%
- 5 sessions: ±12%

Test multiple label definitions:
1. **Close-to-close:** future close return threshold.
2. **Barrier / intrahorizon:** whether future High or Low crosses a threshold.
3. **Volatility-scaled:** threshold is a multiple of trailing volatility/ATR.

For each definition:
- Clearly state whether the event is “at any time during horizon” or “at horizon close.”
- Define the treatment when both upside and downside barriers are touched in the same horizon. OHLC alone may not identify which barrier was first; label as ambiguous, exclude, or use a conservative rule and report it.
- Prevent overlapping future label windows from leaking across train/validation folds. Use purging and embargo where needed.
- Keep label generation separate from feature generation.
- Do not tune label thresholds on the final OOS period.

Do not assume the threshold values are final. Report event prevalence and the implications for class imbalance.

---

# 5. AI multi-agent research protocol

Use agents as structured research roles, not as an unverified “AI consensus.”

## Roles

### Agent 1 — Technical Analyst
Proposes hypotheses from RSI, Stochastic, bands, price and volume sequence patterns.

### Agent 2 — Quant Researcher
Builds and compares statistical/ML baselines; checks feature importance and robustness.

### Agent 3 — Regime Analyst
Studies trend, range, high-volatility and low-volatility regimes; checks regime-specific performance.

### Agent 4 — Independent Critic
Audits leakage, overfit, label flaws, small sample sizes, late signals, calibration, selection bias and reproducibility.

## Debate rounds

1. Independent proposals: agents cannot see one another's first proposals.
2. Critique: each role reviews candidates from other roles.
3. Rebuttal and revision.
4. Shortlist candidates with explicit testable claims.
5. Python experiments adjudicate; AI opinions do not override evidence.

Persist each agent's structured proposal:
- hypothesis
- target label/horizon
- features
- model family
- proposed parameters
- expected mechanism
- failure modes
- validation plan
- acceptance criterion
- evidence and experiment ID

Use deterministic seeds where supported. Log model/provider/version, prompt version, run timestamp, and outputs. If Claude API or another LLM API is unavailable, run the research protocol manually or via configured tools; do not assume a free API is available or silently add paid usage.

---

# 6. Model ladder

Start with simple and interpretable baselines:

1. Naive prevalence baseline
2. Rule-based baseline
3. Logistic Regression
4. Random Forest
5. LightGBM
6. XGBoost
7. Calibrated ensemble

Only add temporal deep learning (TCN/LSTM) if tabular models have a credible OOS baseline and enough data. Deep learning is not a default requirement.

For probability outputs:
- assess calibration
- use calibration fit only on training/validation folds
- avoid calibrating against final OOS
- report class-wise precision/recall and confidence intervals where feasible

Do not use accuracy alone. Prioritize PR-AUC, precision, recall, Brier score, calibration, event frequency and actionable lead time.

---

# 7. Validation and anti-leakage requirements

Use time-ordered validation:
- expanding or rolling walk-forward folds
- purged splits for overlapping outcome horizons
- embargo where appropriate
- untouched final OOS period

Never use random shuffle split for the main evaluation.

Keep all of the following inside training/validation only:
- feature selection
- threshold selection
- hyperparameter optimization
- ensemble weights
- probability calibration
- model choice

The final OOS segment must be used once for final evaluation, not iterative tuning.

Report by horizon, event direction and regime:
- PR-AUC
- ROC-AUC (secondary)
- precision, recall, F1
- Brier score and calibration
- confusion matrix
- number of alerts
- average/median lead time
- post-alert MFE and MAE within a defined horizon
- performance by year/regime
- confidence intervals or bootstrap uncertainty when practical

Alert event metrics are primary. Do not present a high accuracy score as proof of usefulness.

---

# 8. Optimization

Use Optuna only within training/validation folds.

Search:
- model parameters
- feature subsets or feature-group ablations
- alert thresholds
- label alternatives
- calibration methods

Optimization objective must reflect event utility and alert burden, not only accuracy. Report Pareto trade-offs between precision, recall, alert count and calibration.

Avoid unbounded agent debate or endless optimization. Use a finite budget, log all trials, and stop when improvement is not robust.

---

# 9. Alert output and delivery

CLI should emit JSON and a readable summary. Example schema:

```json
{
  "as_of": "YYYY-MM-DD",
  "symbol": "SOXL",
  "horizons": {
    "1d": {"up_probability": 0.0, "down_probability": 0.0, "normal_probability": 0.0, "status": "WATCH"},
    "3d": {"up_probability": 0.0, "down_probability": 0.0, "normal_probability": 0.0, "status": "WATCH"},
    "5d": {"up_probability": 0.0, "down_probability": 0.0, "normal_probability": 0.0, "status": "WATCH"}
  },
  "regime": "unknown",
  "top_features": [],
  "model_disagreement": null,
  "validation_snapshot": {},
  "warnings": []
}
```

Probabilities must be actual model outputs, not placeholders in production. If input data is stale, missing, outside model support, or model calibration is poor, return an explicit degraded/abstain status.

Alert delivery (Telegram/email/etc.) is optional and should be added only after the local alert engine works. Secrets must be stored outside the repository.

---

# 10. Phased implementation and acceptance criteria

## Phase 0 — Environment and connector audit
- Inspect repo, branch, status, files and environment.
- List MCP/connectors and check GitHub, filesystem, documentation/web access.
- Provide exact connection instructions only for missing capabilities.
- Confirm data path and permissions.
- Do not install duplicate integrations.

Acceptance: environment and access report exists; user-required connector setup is clear.

## Phase 1 — Data and indicator foundation
- Load and validate OHLCV.
- Implement indicators and unit tests.
- Resolve or document E-band formula.
- Produce indicator comparison report.

Acceptance: data-quality report, tests pass, formulas documented.

## Phase 2 — Labels and features
- Implement labels for 1/3/5 sessions.
- Build features and feature availability metadata.
- Add leakage tests.

Acceptance: deterministic feature/label output and leakage tests pass.

## Phase 3 — Baselines
- Train naive, rule-based and Logistic Regression baselines.
- Add LightGBM/XGBoost if dependencies and data support them.
- Generate first chronological validation report.

Acceptance: metrics and sample counts are reported; no random split.

## Phase 4 — Multi-agent research
- Implement role prompts and structured proposals.
- Run debate rounds on a bounded number of candidates.
- Store all outputs with experiment IDs.

Acceptance: each claim is testable and reproducible; no “consensus-only” model selection.

## Phase 5 — Optimization and robust validation
- Run Optuna inside validation folds.
- Compare models, thresholds and feature ablations.
- Perform walk-forward, purged/embargoed evaluation.
- Preserve final OOS.

Acceptance: robust validation report with alert burden and calibration.

## Phase 6 — Alert engine
- Create CLI, JSON schema, status levels and abstain behavior.
- Add readable report.
- Add optional delivery integration only with user approval.

Acceptance: end-to-end run from input CSV to dated alert output.

## Phase 7 — Final audit and documentation
- Re-run tests from a clean environment.
- Audit leakage, dependencies, secrets, logs and data licensing.
- Write README and final report.

Acceptance: reproducible commands, known limitations and model version are documented.

---

# 11. Master prompt for Claude Code

Copy the following section into Claude Code after adding this file to the project (or tell Claude Code to read it).

---

## Claude Code execution prompt

You are the lead quantitative research engineer implementing the “SOXL AI 급등·급락 조기경보 연구소.”

Read this entire plan before acting. Treat it as the project's governing specification.

### First response and setup

1. Inspect the current execution environment (local, cloud, IDE), repository root, Git status, active branch, available files and existing data.
2. Audit available MCP/connectors. Explain what each connected integration can do for this task. Check for GitHub, filesystem access, and official documentation lookup (Context7 or web/fetch). Do not assume they are installed.
3. Do not duplicate an already-working capability. If a needed connector is absent, stop before dependent work and provide its official setup path, minimum permissions and the exact user action needed. Never ask the user to paste secrets into chat.
4. If the connector setup is sufficient, summarize the project state and start Phase 0/Phase 1.
5. Use a feature branch; do not directly commit to `main`. Do not make a commit or open a PR unless requested.

### Implementation behavior

- Work in phases; do not attempt a giant unreviewed implementation.
- Before changing files, inspect existing code and preserve useful work.
- Create a task checklist and update it as work progresses.
- Use Python for data calculations, experiments and optimization. Use LLM agents for hypotheses, critique and interpretation.
- Write tests alongside each core module.
- Run tests and relevant lint/type checks after each phase.
- Keep the data, formulas, labels and model versions reproducible.
- Do not fabricate data, benchmark results, API access, model performance or connector status.
- If network/data access fails, report the exact limitation and continue with locally available data where possible.
- Do not include broker order placement or account integration.
- Do not use future information in features, validation, calibration or model selection.
- Preserve a final untouched OOS segment.
- AI debate is not evidence. Only measured results can qualify a model for selection.
- Do not make expensive API calls or install packages/connectors without explaining the need and obtaining user approval where required.
- Keep secrets out of source, logs and Git.
- Ask one focused clarification only if a necessary decision cannot be safely inferred. Otherwise proceed using clearly documented defaults.

### First milestone

Complete Phase 0 and Phase 1 only initially:
- environment and connector audit
- repository/data inspection
- data quality checks
- indicator formulas and unit tests
- E-band formula status
- short report describing files changed, tests run, findings, blockers and next phase

Do not start model optimization until labels and feature leakage checks are implemented and tested.

At the end of each phase, provide:
1. What was completed
2. Files changed
3. Tests and exact results
4. Data limitations
5. Risks or unresolved assumptions
6. Recommended next step

Begin now with the environment and connector audit.

---

# 부록: 목표 변경 기록 (사용자 승인 2026-11-04)

> 이 부록은 위 원문을 바꾸지 않는다. 원문(1~11절, 이 부록 앞의 546줄)은 그대로이며, 부록을 붙이기 전 파일의
> SHA-256은 `d4ec6868a7141bfd8ba6f663b969ba7153d42dec0835491f0e64bd845d1de17d`이다.

**변경 내용.** Phase 6의 주목표를 "급등·급락 방향 예측"(1절 목표의 급등 확률·급락 확률)에서 **"SOXL 큰 변동 임박 경보(방향 없음)"**로
바꾼다. 급등·급락 방향 예측은 현재 결과로 채택하지 않고 별도 연구 과제로 남긴다. 9절 JSON의 `up_probability`·`down_probability`는
방향 예측이 채택될 때까지 값 대신 사유를 표시하는 방식으로 다룬다(세부는 `docs/phase6_plan.md`).

**근거.** Phase 5(`docs/phase5_results.md`, 실행 `P5-20261104T124536Z-07ec318b`, 개발 구간만):
- 방향 모델(1일 급등, ±8% 급등·급락, 변동성 장벽 급등·급락)과 Phase 4 에이전트 후보 8개 모두 방향 정보를 보이지 않았다.
  - 방향 점수가 같은 날 방향 없는 모델의 점수보다 그 방향 라벨을 더 잘 맞히지 못했다(D1 p ≥ 0.40).
  - 한쪽만 움직인 날 "어느 쪽인가"를 가르는 AUC가 0.45~0.54였다(D2).
- 방향 없는 큰 변동(T7: 3일 안에 위나 아래 변동성 장벽 터치, T8: 1일 |종가 수익률| ≥ 5%)만 사전 정한 모든 조건을 통과했다.

**한계.**
- 이 근거는 개발 구간(2016~2023 외부 판정)에서 나왔고, 그 기간은 Phase 3~5의 모델 선택에 이미 쓰였다. 독립 증거가 아니다.
- 방향 정보가 "없다"는 결론은 이 Feature 집합·모델 범위·라벨 정의 안에서의 결론이다. 다른 정보원(옵션, 주문 흐름 등)으로 방향을
  예측할 수 있는지는 검증하지 않았다.
- 방향 없는 경보는 매매 방향을 알려주지 않으며, 원래 목표의 급등 확률·급락 확률 출력을 대신하지 못한다.
- 최종 OOS(2024-01-02~)는 아직 열지 않았다.

---

# 부록 2: 후속 연구 S2의 검증 방식 변경 (사용자 결정 2026-11-09)

> 이 부록은 원문(1~11절)과 부록 1을 바꾸지 않는다. 부록 2를 붙이기 전 파일의 SHA-256은
> `eaf0a459a33a1b397c829b779dab4c93e97650692e7ebb63ad2af2de9a20293d`이다. 근거: `reports/phase8c_decision_record.md` 20~22절.

**변경 내용**
- 후속 연구 S2의 검증은 신규 데이터 2년 수집 뒤의 등록 독립 평가(승인 H~J) 대신, 라벨 결과 막대 ≤ 2026-11-03까지의 **중첩 워크포워드 백테스트**로 한다.
  - 선택 구간: 외부 연도 2016~2023. 시도 비교와 후보 선택은 여기서만 한다.
  - 준독립 시험: 외부 연도 2024~2026-11-03. 후보 1개와 기준선만, 후보 확정 커밋 뒤에 한 번 채점한다. T7 평가에 이미 쓰인 기간이라는 한계를 함께 적는다.
- 결과는 개인 참고용이다. 사전 등록된 독립 평가, 운영 승인, 매매 지시가 아니다.
- **합격 판정은 경보 쓰임새 지표로 한다:** 적중률(기저율의 1.5배 이상, 변동성 순위 경보 이상, T7 참조 − 0.03 이상)과 실현 경보율 10~20%. 표본 관문은 사건 ≥ 50, 경보일 ≥ 30이다. 고정 문서는 `reports/phase8c_success_criteria_v2.md`다.
  - PR-AUC, Brier, 보정, ΔB는 보고 지표다.
  - 실데이터 ΔB는 서술 지표로만 쓰고, 유의성 판정·임계값·모델 선택의 단독 근거로 쓰지 않는다.
- 8절의 유한 예산: 개발 시도는 최대 12회(조기 중단 포함)이고, 모든 시도를 덧붙이기 전용 기록에 남긴다.
- T7의 판정(FAIL / HOLD / NOT_GRANTED, `REG-4bb43ef43d6d4636`)은 바꾸지 않는다.

---

# 부록 3: 운영 브리핑 (사용자 위임 결정 2026-11-09)

> 이 부록은 원문(1~11절)과 부록 1·2를 바꾸지도 줄이지도 않는다. 부록 3을 붙이기 전 파일의 SHA-256은
> `601f63f67d39425d1e1b8db173e1a77bce03fcf65ff7157e230886f4bbbbff43`이다. 근거: `reports/phase8c_decision_record.md` 23절.

**목적**
- 9절(경보 출력)과 5절(에이전트 역할)을 운영에 적용한다.
- 매 거래일 장 마감 뒤 **T7 고정 카드 `T7-F6-20261104T235208Z`**의 경보와 4역할(Technical, Quant, Regime, Critic) 해설을 텔레그램으로 보낸다. 목표는 부록 1의 비방향 큰 변동 경보다.

**규칙**
- **정량 경보:** T7 고정 카드를 다시 학습하지 않고 그대로 쓴다. 경보 단계(WATCH / WARNING / HIGH ALERT)는 항상 T7 값이다.
  - LLM은 해설만 하고 단계나 수치를 바꾸지 못한다. 어긋나면 해설을 버린다.
  - LLM에는 그날 계산된 수치만 준다. 뉴스·웹 도구는 쓰지 않는다.
  - LLM으로 과거 날짜를 백테스트하지 않는다. LLM의 학습 데이터에 그 뒤의 정보가 들어 있을 수 있기 때문이다.
- **운영 데이터:** `data/live/`(Git 제외, 역할 `live`)는 운영 추론과 실시간 기록 채점에만 쓴다. 학습·Feature 선택·임계값·보정·모델 선택에 쓰면 코드가 오류를 낸다. OOS 동결(2026-11-03)과 개발 저장소는 그대로다.
- **고정 문구:** 출력마다 다음을 넣는다.
  - "확률은 보정되지 않았다. 경보 단계로만 본다"
  - "방향(급등/급락) 정보 없음"
  - "경보 시 큰 움직임은 대략 열에 3~4번, 큰 움직임의 약 70%는 경보 없이 온다(2024~2026 백테스트)"
  - "매매 지시 아님"
- **실시간 기록:** 매 거래일 한 줄을 덧붙이기 전용 `live/log.jsonl`(브랜치 `live-log`)에 남기고, 3거래일 결과를 별도 줄로 채점한다. 사건 50·경보일 30에 닿기 전에는 "판정 불가, 서술용"으로 표시한다.
- **위상:** 이 브리핑은 개인 참고용이다. 운영 승인(L)도 매매 지시도 아니고, T7 판정을 바꾸지 않는다.
