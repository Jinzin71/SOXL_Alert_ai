# CLAUDE.md

이 저장소에서 작업하는 Claude Code 세션을 위한 규칙.

> **최우선 규칙 (사용자 지시, 2026-11-04): 사용자에게 하는 모든 설명은 한국어(한글)로 한다.**
> 진행 상황 보고, 결과·테스트 설명, 계획, 질문, 오류 안내, Phase 보고서 요약 등 대화로 전달하는 모든 내용이
> 대상이다. 요청이나 자료가 영어여도 마찬가지다. 코드 식별자·코드 주석·커밋 메시지는 영어로 둔다.

1. **`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`가 지배 명세다.** 내용을 생략·축소하지 않는다. 계획을
   발전·보강하는 변경은 사용자 확인을 받은 뒤에만 한다. 진행 상황은 `docs/PROGRESS.md`에 갱신한다.
2. **Phase 순서를 지킨다.** 라벨과 Feature 누수(leakage) 테스트가 구현·통과되기 전에는 모델 최적화를
   시작하지 않는다. 각 Phase 끝에 완료 내용, 수정 파일, 테스트 결과, 데이터 한계, 위험, 다음 단계를 보고한다.
3. **main에 직접 커밋하지 않는다.** 작업 브랜치에서 커밋·푸시하고, PR은 요청이 있을 때만 만든다.
4. **데이터를 만들어내지 않는다.** 원본은 `data/raw/`(Git 제외), 출처는 `data/manifest.yaml`과
   `data/store_manifest.json`. 최신 데이터는 `soxl-alert sync-store --from <SOXL_Alert checkout>`로만 가져온다. 새 파일을
   쓰면 manifest에 출처·수집일·시간대·수정주가 기준·SHA-256을 추가한다. 네트워크가 막히면 그 사실을 보고한다.
5. **미래 정보 금지.** 새 지표·Feature는 `tests/test_no_lookahead.py` 방식의 검사를 통과해야 한다.
   최종 OOS 구간(`research.final_oos_start`, 현재 2024-01-02~)은 봉인되어 있다. 최종 평가 한 번에만
   `final_oos_rows(..., FINAL_EVALUATION_TOKEN)`로 읽는다. 라벨 임계값·Feature·모델 선택에 OOS를 쓰지 않는다.
6. **차트 지표는 메리츠 MTS 설정과 같아야 한다**(`docs/indicator_definitions.md`): E밴드 = SMA20 × (1 ± 15%),
   RSI = Cutler, Signal = EMA9, Sto %K/%D = EMA5/EMA5. 스크린샷 대조 테스트(`tests/test_vendor_chart.py`)를
   깨는 변경은 하지 않는다. 대체 정의는 민감도 측정용으로만 쓴다. 지표 위에 쌓는 값은 warm-up 130 거래일 이후만 쓴다.
7. **비밀정보 금지.** API 키·토큰·계좌번호를 코드·로그·Git에 넣지 않는다. 주문 기능은 범위 밖이다.
8. **사용자에게 하는 모든 설명은 한국어로**(위 최우선 규칙). 코드 식별자·주석은 영어.
9. 확인 명령: `.venv/bin/python -m pytest -q`, `ruff check src tests`, `ruff format --check src tests`,
   `.venv/bin/soxl-alert data-report`, `.venv/bin/soxl-alert indicator-report`.
