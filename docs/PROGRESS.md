# 진행 체크리스트

마스터 계획서: [`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`](SOXL_AI_Alert_ClaudeCode_Plan.md) (원문 그대로 보관).
계획서를 보강·변경하는 사항은 사용자 확인 후에만 반영한다.

## Phase 0 — 환경·커넥터 점검 ✅
- [x] 실행 환경(클라우드), 저장소, 브랜치, Git 상태 확인
- [x] MCP/커넥터 목록과 용도 정리 (`docs/phase0_environment_audit.md`)
- [x] 필요한 커넥터 연결 확인 (GitHub, 파일, Context7, 웹) — 추가 연결 불필요
- [x] 데이터 위치·권한 확인, 네트워크 제한 기록

## Phase 1 — 데이터·보조지표 기반 ✅ (E밴드 업체 수식만 보류)
- [x] OHLCV 로더: 열 이름 별칭, BOM, 날짜 형식 자동판별(모호하면 거부), 스키마 오류 메시지
- [x] 데이터 출처 기록: `data/manifest.yaml` (출처, 수집일, 시간대, 수정주가 기준, SHA-256)
- [x] 데이터 검증: 날짜 순서, 중복, NYSE 휴장일/누락 세션, OHLC 정합성, 결측·음수, 평탄 봉,
      분할 의심 급변, 수정/비수정 구분, 최신성, 공급원 간 교차 비교
- [x] NYSE 거래일 캘린더(규칙 기반 + 비정기 휴장일)
- [x] RSI(14) 3가지 방식 + signal(9) SMA/EMA, 외부 기준값 대조
- [x] Stochastic %K(12,5) %D(5), 두 가지 평활 방식
- [x] 가격 밴드 플러그인 구조: Envelope / Bollinger 대체안, 업체 E밴드는 `pending`
- [x] 거래량 이동평균·비율
- [x] 미래 데이터 미사용(look-ahead) 테스트
- [x] 데이터 품질 보고서 `reports/data_quality_report.md`
- [x] 지표 비교 보고서 `reports/indicator_report.md`
- [ ] **E_상한/E_중심/E_하한 업체 수식 확정** — 사용자 자료 필요 (차트 설정 또는 실제 값)
- [ ] RSI·스토캐스틱의 업체 방식 확정 — 차트 값과 대조 필요

## Phase 2 — 라벨·Feature (대기: 사용자 승인 후 시작)
## Phase 3 — 기준 모델
## Phase 4 — 다중 에이전트 연구
## Phase 5 — 최적화·강건성 검증
## Phase 6 — 경보 엔진
## Phase 7 — 최종 감사·문서
