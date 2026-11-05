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
   `data/store_manifest.json`. 최신 데이터는 `soxl-alert sync-store --from <SOXL_Alert checkout>`로만 가져온다(기본: OOS 저장소
   `data/raw/soxl_alert_store_oos`). 개발 저장소(`data/raw/soxl_alert_store`, 원천 `eb9fce2`)는 고정이며 사용자 결정 없이
   `--role dev --allow-dev-resync`로 덮어쓰지 않는다. 새 파일을
   쓰면 manifest에 출처·수집일·시간대·수정주가 기준·SHA-256을 추가한다. 네트워크가 막히면 그 사실을 보고한다.
5. **미래 정보 금지.** 새 지표·Feature는 `tests/test_no_lookahead.py` 방식의 검사를 통과해야 한다.
   최종 OOS 구간(`research.final_oos_start`, 현재 2024-01-02~)은 봉인되어 있다. 최종 평가 한 번에만
   `final_oos_rows(..., FINAL_EVALUATION_TOKEN)`로 읽는다. 그 호출은 `research/periods.py`와 `final/oos.py`(등록·승인 문구·커밋된 잠금·git 이력 검사로 1회만 실행)에만
   둔다. **모든 로더(`load_source`, `build_dataset`)는 기본적으로 OOS 시작일 이후 행을 돌려주지 않는다**
   (`research.periods.seal_cutoff`). 봉인은 평가기의 토큰이나 `research.oos_evaluated: true`로만 풀린다. 그동안 OOS 기간
   가격이 필요한 검사(MTS 스크린샷 대조, Alpha Vantage 대조)는 사유를 밝히고 건너뛴다. MTS 대조는 OOS 평가 확정 뒤
   별도 진단으로만 실행하고, 그 결과를 OOS 판정·모델·임계값 변경에 쓰지 않는다(사용자 결정 2026-11-05). **모델 학습, Feature 선택, Optuna 최적화, 라벨·경보
   임계값 조정, 보정, 모델 선택에 OOS를 쓰지 않는다**(사용자 지시 2026-11-04).
   **OOS 기간은 사용자 승인 없이 바꾸지 않는다.** 변경이 필요하다고 판단되면 먼저 근거와 함께 다음을 보고하고
   승인을 기다린다: (1) 현재 OOS 시작일·종료일, (2) 전체 데이터 중 비중, (3) OOS 거래일 수, (4) 급등·급락
   이벤트 표본 수, (5) 변경 시 학습(개발) 데이터 감소량. (4)를 위해 OOS 라벨을 세는 것도 OOS를 보는 일이므로,
   변경 검토가 실제로 필요할 때만 하고 그 사실을 기록한다. `tests/test_oos_pinned.py`가 설정값을 고정한다.
6. **차트 지표는 메리츠 MTS 설정과 같아야 한다**(`docs/indicator_definitions.md`): E밴드 = SMA20 × (1 ± 15%),
   RSI = Cutler, Signal = EMA9, Sto %K/%D = EMA5/EMA5. 스크린샷 대조 테스트(`tests/test_vendor_chart.py`)를
   깨는 변경은 하지 않는다. 대체 정의는 민감도 측정용으로만 쓴다. 지표 위에 쌓는 값은 warm-up 130 거래일 이후만 쓴다.
7. **비밀정보 금지.** API 키·토큰·계좌번호를 코드·로그·Git에 넣지 않는다. 주문 기능은 범위 밖이다.
8. **사용자에게 하는 모든 설명은 한국어로**(위 최우선 규칙). 코드 식별자·주석은 영어.
9. 확인 명령: `.venv/bin/python -m pytest -q`, `ruff check src tests`, `ruff format --check src tests`,
   `.venv/bin/soxl-alert data-report`, `.venv/bin/soxl-alert indicator-report`.
