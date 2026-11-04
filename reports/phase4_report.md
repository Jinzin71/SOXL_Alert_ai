# Phase 4 report: multi-agent research and Python adjudication

Debate `D4-20261104T035227Z` (prompt version p4-v1, briefing sha256 `1726f7ef561fca95…`). Generated from `experiments/agent_debate/D4-20261104T035227Z/`; do not edit by hand.

## Execution

- **mechanism**: Claude Code sub-agents launched by the orchestrating Claude Code session with its Agent tool (one fresh context per call, subagent_type general-purpose). No Claude API call from project code, no API key.
- **billing**: Counts against the Claude Code session's plan usage and rate limits; no separate API charge.
- **model**: Same model as the orchestrating session unless overridden (recorded per call).
- **determinism**: Sub-agents have no seed or temperature control; replies are recorded verbatim with sha256, so the debate is reproducible from files, not re-runnable bit for bit.
- **isolation**: Round 1 prompts contain only the shared briefing; round 1 calls are launched in parallel so no agent can see another's proposals. Agents are told not to use tools.
- **budget**: {"roles": 4, "rounds_with_agents": 3, "max_agent_calls": 12, "max_proposals_per_role": 3, "max_shortlist": 8}

| round | role | parsed | validation errors | model | started | finished | usage |
|---:|---|---|---|---|---|---|---|
| 1 | technical | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T03:52:56Z | 2026-11-04T03:54:10Z | {"subagent_tokens": 223616, "tool_uses": 2, "duration_ms": 60094} |
| 1 | quant | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T03:52:56Z | 2026-11-04T03:54:10Z | {"subagent_tokens": 222786, "tool_uses": 2, "duration_ms": 49950} |
| 1 | regime | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T03:52:56Z | 2026-11-04T03:54:10Z | {"subagent_tokens": 224830, "tool_uses": 2, "duration_ms": 70770} |
| 1 | critic | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T03:52:56Z | 2026-11-04T03:54:10Z | {"subagent_tokens": 224248, "tool_uses": 2, "duration_ms": 69445} |
| 2 | technical | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:15:55Z | 2026-11-04T06:21:32Z (recorded) | {"subagent_tokens": 242484, "tool_uses": 3, "duration_ms": 118319} |
| 2 | quant | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:15:55Z | 2026-11-04T06:21:32Z (recorded) | {"subagent_tokens": 243302, "tool_uses": 3, "duration_ms": 120725} |
| 2 | regime | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:15:55Z | 2026-11-04T06:21:32Z (recorded) | {"subagent_tokens": 241544, "tool_uses": 3, "duration_ms": 107379} |
| 2 | critic | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:15:55Z | 2026-11-04T06:21:32Z (recorded) | {"subagent_tokens": 248826, "tool_uses": 3, "duration_ms": 172747} |
| 3 | technical | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:21:53Z | 2026-11-04T06:30:16Z (recorded) | {"subagent_tokens": 244222, "tool_uses": 3, "duration_ms": 105505} |
| 3 | quant | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:21:53Z | 2026-11-04T06:30:16Z (recorded) | {"subagent_tokens": 242183, "tool_uses": 3, "duration_ms": 111343} |
| 3 | regime | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:21:53Z | 2026-11-04T06:30:16Z (recorded) | {"subagent_tokens": 242853, "tool_uses": 3, "duration_ms": 113225} |
| 3 | critic | True | 0 | claude-opus-5-5 (inherited from session) | 2026-11-04T06:21:53Z | 2026-11-04T06:30:16Z (recorded) | {"subagent_tokens": 242166, "tool_uses": 3, "duration_ms": 116731} |

## Proposals by round

- `technical-1` (revised): barrier_vol h3 up, lightgbm - 변동성 수축(rv_ratio 낮음) 상태에서 차트 모멘텀이 막 돌아서는 신호(Sto %K-%D 교차 직전·RSI 1일 변화 양전환, E밴드 중심 기울기 둔화)와 거래량 증가가 겹치면 변동성 조정 급등(barrier_vol h3 up) 확률이 높아진다. 차트·변동성·거래량만으로 구성한 강하게 규제된 LightGBM은 전체 Feature를 쓴 Phase 3 최고 모델과 대등 이상의 PR-AUC를 내고 보정도 유지한다.
- `technical-2` (withdrawn): close_fixed h3 down, random_forest - 과열 소진 패턴(RSI가 Signal 위에서 꺾임, Sto 과매수 지속일, E밴드 상한 위 연속 마감, 20일 고점의 약세 다이버전스)과 MA5 대비 이격이 함께 나타나면 3일 종가 기준 급락(close_fixed h3 down) 확률이 오른다. 현재 어떤 모델도 naive를 유의하게 넘지 못한 이 타깃에서, 얕고 잎이 큰 랜덤포레스트가 rule_vol을 넘는다.
- `technical-3` (revised): barrier_fixed h3 up, logreg - barrier_fixed h3 up의 판별력은 소수의 차트 반전 신호(RSI<Signal, SOXX 당일 하락 후 반등, E밴드 하단 근접, Sto 저점)에 집중되어 있으며, 상관된 Feature를 걷어낸 강한 규제 로지스틱 회귀는 logreg_all의 PR-AUC를 유지하면서 과신(ECE 0.105)을 크게 줄인다.
- `quant-1` (revised): barrier_fixed h3 up, lightgbm - barrier_fixed h3 up에서 기본 LightGBM(PR-AUC 0.462, ECE 0.123)은 과적합이다. 잎 수를 줄이고 최소 표본·L2를 크게 한 LightGBM을 변동성·추세·시장 Feature 16개로 학습하면 PR-AUC가 best_phase3(logreg_all 0.509)를 넘고, ECE는 0.06 이하로 떨어진다.
- `quant-2` (revised): close_fixed h1 up, logreg - close_fixed h1 up에서 logreg_all은 PR-AUC 최고(0.309)지만 ECE 0.067로 과신한다. 상관된 Feature를 걷어낸 18개 Feature와 강한 L2(C=0.02)를 쓰면 PR-AUC를 거의 잃지 않고(-0.005 이내가 아니라 기준선 이상) ECE를 0.035 이하로 낮출 수 있다. 이 후보의 핵심 주장은 보정 개선이고, PR-AUC 개선은 기대하지 않는다.
- `quant-3` (withdrawn): barrier_vol h5 down, random_forest - barrier_vol h5 down에서는 rule_vol(0.095)이 모든 ML을 이긴다. 깊이를 제한하고 잎 최소 표본을 크게 한 random forest를 변동성 순위·추세·시장 체제 Feature 11개로 학습하면 rule_vol을 PR-AUC 0.01 이상 넘는다. 사건이 159건뿐이라 실패 가능성이 높다고 본다.
- `regime-1` (revised): barrier_vol h3 up, lightgbm - 변동성 스케일 상승 이벤트(barrier_vol h3 up)는 '변동성 압축(rv_ratio 낮음, rv_20 낮음) + 시장 공포(vix 높음)' 국면에서 집중 발생한다. 변동성 국면·추세 국면을 직접 나타내는 소수 Feature만 쓰고 강하게 정규화한 LightGBM은 전체 Feature를 쓴 Phase 3 최고 모델(PR-AUC 0.125)보다 PR-AUC가 0.01 이상 높고, 10개 테스트 연도 중 6개 이상에서 더 낫다.
- `regime-2` (revised): barrier_fixed h3 down, logreg - 고정 임계값 하락 터치(barrier_fixed h3 down)의 예측력은 대부분 '어느 국면에 있는가'(변동성 순위·200일선 위/아래·낙폭)에서 나온다. 국면 Feature만 쓴 강정규화 로지스틱 회귀는 rule_vol(0.358)보다 PR-AUC가 0.02 이상 높고(CI > 0) 보정도 좋으며(ECE ≤ 0.05), 전체 Feature logreg_all(0.367, 과신)보다 안정적이다.
- `regime-3` (revised): barrier_vol h3 down, random_forest - 변동성 스케일 하락 터치(barrier_vol h3 down)에서 부스팅 모델은 하락추세 국면에서 실패한다(lightgbm 0.063 vs rule_vol 0.145). 변동성·추세 국면 Feature만 쓰고 큰 리프·얕은 깊이로 제한한 random_forest는 국면별 성능 붕괴 없이 best_phase3(RF 0.136)를 PR-AUC 0.005 이상 넘고, ECE ≤ 0.03, 10년 중 6년 이상에서 낫다. 실패할 가능성이 상당하다고 본다.
- `critic-1` (revised): barrier_vol h3 up, logreg - 변동성 스케일 라벨(barrier_vol h3 up)에서 best_phase3(lightgbm/RF, PR-AUC 0.125)의 우위는 '급등 예측'이 아니라 변동성 평균회귀다. 오늘 sigma20이 낮으면 임계값(2σ√h)이 낮아지고 이후 변동성이 확대되면 넘기 쉬워진다. 그래서 변동성 Feature 8개만 쓴 강한 정규화 logreg가 best_phase3와 0.01 이내로 같은 PR-AUC를 내고 보정은 더 낫다고 본다. 이 후보가 통과하면 ML의 추가 정보가 거의 없다는 반증이 된다.
- `critic-2` (revised): close_fixed h1 up, logreg - close_fixed h1 up은 10개 시험연도 모두 lift 1.3 이상으로 가장 견고한 타깃이다. 다만 logreg_all은 과신(ECE 0.067, BSS +0.006)하고, 상관된 Feature가 반대 부호 계수를 가진다. 강하게 정규화(C=0.01)하면 판별력은 대부분 유지하면서 보정이 좋아지고, rule_vol보다 0.04 이상 높으며, 8개 연도 이상에서 rule_vol을 이긴다고 본다.
- `critic-3` (revised): barrier_fixed h1 down, random_forest - 하락 쪽에서 유일하게 의미 있어 보이는 barrier_fixed h1 down의 random_forest 우위(0.387 vs rule_vol 0.340, ECE 0.027)는 깊은 트리의 과적합과 고변동 레짐 식별의 결합일 수 있다. 얕고 잎이 큰 RF(max_depth 6, min_samples_leaf 100)로도 rule_vol보다 0.02 이상 높고, 보정이 유지되며, 7개 연도 이상에서 이긴다면 실재한다고 본다. 비평가 예상은 '연도 조건에서 실패할 가능성이 높다'는 쪽이다(2022 lift 1.0, 2023 1.1).

Round-2 critique issues by severity: `{"major": 62, "minor": 68, "blocking": 4}`

## Shortlist (deterministic rule)

Rule: Deterministic: every valid, non-withdrawn round-3 proposal, at most
``MAX_SHORTLIST_PER_ROLE`` per role in the role's own order, duplicates (same target,
features, family, parameters) removed, at most ``MAX_SHORTLIST`` in role order.

- rejected `technical-2`: withdrawn by its author
- rejected `quant-3`: withdrawn by its author
- rejected `regime-3`: over the per-role or total budget
- rejected `critic-3`: over the per-role or total budget

## Adjudication (development walk-forward 2014-2023, same protocol as Phase 3)

8 candidates were tested on the same development folds; with this many tries some pass by chance. Passing here qualifies a candidate for Phase 5 robust validation, not for use.

| candidate | target | family | features | baseline | baseline PR | candidate PR | Δ | Δ 90% CI | years better | ECE | checks | PASS |
|---|---|---|---:|---|---:|---:|---:|---|---:|---:|---|---|
| `technical-1` | barrier_vol__h3__up | lightgbm | 27 | lightgbm | 0.125 | 0.102 | -0.024 | -0.053 .. -0.004 | 3/10 | 0.024 | min_delta=fail, ci_above_zero=fail, max_ece=ok | no |
| `technical-3` | barrier_fixed__h3__up | logreg | 20 | logreg_all | 0.509 | 0.498 | -0.011 | -0.029 .. +0.006 | 6/10 | 0.042 | min_delta=fail, max_ece=ok | no |
| `quant-1` | barrier_fixed__h3__up | lightgbm | 74 | logreg_all | 0.509 | 0.479 | -0.030 | -0.056 .. -0.004 | 4/10 | 0.072 | min_delta=fail, ci_above_zero=fail, max_ece=fail, min_years_better=fail | no |
| `quant-2` | close_fixed__h1__up | logreg | 12 | logreg_all | 0.309 | 0.299 | -0.010 | -0.030 .. +0.011 | 6/10 | 0.035 | min_delta=ok, max_ece=fail | no |
| `regime-1` | barrier_vol__h3__up | lightgbm | 15 | lightgbm | 0.125 | 0.133 | +0.008 | -0.020 .. +0.039 | 5/10 | 0.020 | min_delta=fail, ci_above_zero=fail, max_ece=ok, min_years_better=fail | no |
| `regime-2` | barrier_fixed__h3__down | logreg | 7 | rule_vol | 0.358 | 0.404 | +0.046 | +0.004 .. +0.083 | 9/10 | 0.049 | min_delta=ok, ci_above_zero=ok, max_ece=ok, min_years_better=ok | **yes** |
| `critic-1` | barrier_vol__h3__up | logreg | 8 | lightgbm | 0.125 | 0.162 | +0.037 | -0.001 .. +0.101 | 9/10 | 0.017 | min_delta=ok, max_ece=ok | **yes** |
| `critic-2` | close_fixed__h1__up | logreg | 70 | rule_vol | 0.222 | 0.304 | +0.081 | +0.053 .. +0.109 | 10/10 | 0.032 | min_delta=ok, ci_above_zero=ok, max_ece=ok, min_years_better=ok | **yes** |

**3 of 8 candidates passed their own criterion.**

## Context (information only; does not change PASS)

Each candidate chose its own baseline. The table below also compares it with the best Phase 3 model for its target, and adjusts the bootstrap probability that it is no better than its own baseline (P(Δ≤0)) for the number of candidates tried (Holm). P(Δ≤0) comes from 500 block-bootstrap replicates, so 0.000 means below 1/500.

| candidate | best Phase 3 | best Phase 3 PR | candidate PR | Δ vs best Phase 3 | P(Δ≤0) | Holm-adjusted |
|---|---|---:|---:|---:|---:|---:|
| `technical-1` | lightgbm | 0.125 | 0.102 | -0.024 | 0.978 | 1.000 |
| `technical-3` | logreg_all | 0.509 | 0.498 | -0.011 | 0.834 | 1.000 |
| `quant-1` | logreg_all | 0.509 | 0.479 | -0.030 | 0.970 | 1.000 |
| `quant-2` | logreg_all | 0.309 | 0.299 | -0.010 | 0.760 | 1.000 |
| `regime-1` | lightgbm | 0.125 | 0.133 | +0.008 | 0.336 | 1.000 |
| `regime-2` | random_forest | 0.395 | 0.404 | +0.009 | 0.028 | 0.196 |
| `critic-1` | lightgbm | 0.125 | 0.162 | +0.037 | 0.054 | 0.324 |
| `critic-2` | logreg_all | 0.309 | 0.304 | -0.005 | 0.000 | 0.000 |

