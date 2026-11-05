# 최종 OOS 평가 결과 (사전 등록 1회 실행)

이 보고서는 커밋된 기록(`experiments/oos/result.json`, `registration.json`, `LOCK`, 그 git 이력)에서만 만든다. 평가를 다시 실행하지 않는다(`soxl-alert oos-report`).

## A. 실행 정보

| 항목 | 값 |
|---|---|
| 등록 ID | `REG-4bb43ef43d6d4636` |
| 승인 문구 발급 | 성공 (2026-11-05T00:48:51+00:00, SHA-256 `ff180e4c44144168…`) |
| 평가 실행 | 1회 (lock 시작 2026-11-05T00:49:02+00:00, 종료 2026-11-05T00:49:03+00:00) |
| OOS 기간 | 2024-01-02 ~ 2026-10-29 (평가 종료일 2026-10-29, 마지막 완전 막대 2026-11-03) |
| 관측일 / 이벤트 / 기저율 | 710 / 96 / 0.1352 (ABSTAIN 0) |
| 개발 저장소 | `eb9fce260bb9`, manifest `07aaa2bcfab531b5…` |
| OOS 저장소 | `5dbaaebb43b6`, manifest `67aa23d4bc236b97…` |
| 모델 | `T7-F6-20261104T235208Z` |

커밋 연결(시간순):

- registration.json 이력: `d1015d917762` 2026-11-04T23:55:06+00:00 Final OOS protocol registered (OOS not opened)
- registration.json 이력: `08ac70641b2d` 2026-11-05T00:34:58+00:00 OOS guards: sealed-by-default loading, full hash scope, history-based single run
- registration.json 이력: `7d475759dda2` 2026-11-05T00:46:26+00:00 Final OOS registration REG-4bb43ef43d6d4636 (no approval phrase issued, OOS not opened)
- registration.json 이력: `4639c0d8c6fc` 2026-11-05T00:48:51+00:00 Final OOS approval issued for REG-4bb43ef43d6d4636 (sha256 only)
- lock: `a11df636c80b` 2026-11-05T00:49:02+00:00 OOS evaluation lock REG-4bb43ef43d6d4636
- 결과: `a8499797e839` 2026-11-05T00:49:43+00:00 Final OOS result for REG-4bb43ef43d6d4636: verdict FAIL (criterion 2, ECE)
- 평가 완료 표시: `cc5fff0eb084` 2026-11-05T00:51:38+00:00 Final OOS recorded: research.oos_evaluated = true

## B. 전체 판정

**FAIL**

| 등록 기준 | 결과 |
|---|---|
| 1. PR-AUC > naive (90% 구간 하한 > 0, Holm p < 0.05) | PASS |
| 2. Brier skill > 0 그리고 ECE ≤ 0.05 | FAIL |
| 3. 15% 경보율에서 precision ≥ 1.5 × 기저율 | PASS |
| 4. 2024 PR-AUC lift > 1 | PASS |
| 4. 2025 PR-AUC lift > 1 | PASS |

## C. 통계 결과

| 지표 | T7 | naive | rule_vol |
|---|---:|---:|---:|
| PR-AUC | 0.3259 | 0.1352 | 0.2460 |
| ROC-AUC | 0.6979 | 0.5000 | 0.6517 |
| Brier | 0.1126 | 0.1171 | 0.1157 |
| Brier skill (naive 대비) | 0.0386 | 0 | 0.0120 |
| ECE | 0.0682 | 0.0147 | 0.0654 |
| 보정 기울기 / 절편 | 0.73 / 0.19 | | |

- PR-AUC 기저율 대비 배수: 2.41
- PR-AUC 차이(T7 − naive) 90% 블록 부트스트랩 구간: 0.1267 ~ 0.3002, P(차이 ≤ 0) = 0.0000, Holm 보정 p = 0.0000 (재표본 2,000회라 0은 1/2,000 미만을 뜻함)
- Brier skill 90% 구간: -0.0019 ~ 0.1023
- PR-AUC 차이(T7 − rule_vol, 사전 등록): 0.0340 ~ 0.1534

15% 목표 경보율(기준 분포에서 고정한 임계값, OOS에서 재조정 없음):

| 점수 | 지위 | 실현 경보율 | 경보일 | precision (90% 구간) | 기저율 대비 | recall |
|---|---|---:|---:|---|---:|---:|
| T7 | 후보 | 0.085 | 60 | 0.433 (0.325 ~ 0.576) | 3.20 | 0.271 |
| 고변동 순위 | 사전 등록 기준선 | 0.272 | 193 | 0.098 (0.047 ~ 0.154) | 0.73 | 0.198 |
| 저변동 순위 | **사후 민감도** | 0.062 | 44 | 0.341 (0.122 ~ 0.661) | 2.52 | 0.156 |

- T7 − 고변동 순위(사전 등록) precision 차이 90% 구간: 0.217 ~ 0.481
- T7 − 저변동 순위(**사후 민감도**, 판정에 쓰지 않음) precision 차이 90% 구간: -0.139 ~ 0.284
- T7 단계별 precision: HIGH ALERT 0.488 (41일), WARNING 0.316 (19일), WATCH 0.191 (89일)
- 경보 묶음(서술용): 17개, 묶음 precision 0.588, 사건 묶음 54개 중 0.259 포착

| 연도 | 관측일 | 이벤트 | 기저율 | PR-AUC | lift | 경보일 | precision | 표본 판정 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 2024 | 252 | 30 | 0.119 | 0.307 | 2.58 | 20 | 0.400 | OK |
| 2025 | 250 | 37 | 0.148 | 0.445 | 3.00 | 30 | 0.533 | OK |
| 2026 | 208 | 29 | 0.139 | 0.221 | 1.59 | 10 | 0.200 | OK (부분 연도, 서술만) |

- 전체 이벤트 96건: 표본 판정 OK (기준 50건). 표본 부족 여부: False.

| 국면 | 관측일 | 이벤트 | 기저율 | PR-AUC | lift | 경보일 | precision |
|---|---:|---:|---:|---:|---:|---:|---:|
| high_vol | 321 | 26 | 0.081 | 0.203 | 2.50 | 7 | 0.429 |
| low_vol | 151 | 37 | 0.245 | 0.429 | 1.75 | 43 | 0.442 |
| mid_vol | 238 | 33 | 0.139 | 0.268 | 1.93 | 10 | 0.400 |
| downtrend | 241 | 31 | 0.129 | 0.275 | 2.14 | 13 | 0.308 |
| uptrend | 469 | 65 | 0.139 | 0.351 | 2.53 | 47 | 0.468 |

## D. 운영 추천 (통계 판정과 별개)

**HOLD (등록 규칙: FAIL → 채택 보류)**

- operational_approval: `NOT_GRANTED`
- 전향적 검증: PRE-REGISTERED (docs/prospective_protocol.md), NOT STARTED

## E. 한계

- OOS는 2024-01-02~2026-10-29 **단일 과거 시장 경로**에 대한 평가다.
- 모델은 방향 예측 모델이 아니라 **방향 없는 대형 변동 경보** 모델이다.
- OOS 결과(통과 여부와 관계없이)는 실시간 운영 승인이 아니다.
- 전향적 검증(`docs/prospective_protocol.md`)이 별도로 필요하며, 시작도 별도 승인 대상이다.
- 결과 파일 고지: Passing the final OOS evaluation is NOT approval for live operation. It is one historical market path; live use requires the pre-registered prospective validation (docs/prospective_protocol.md) and a separate approval. The model predicts a large move without direction.
