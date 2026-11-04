# CLAUDE.md

이 저장소에서 작업하는 Claude Code 세션을 위한 규칙.

1. **`docs/SOXL_AI_Alert_ClaudeCode_Plan.md`가 지배 명세다.** 내용을 생략·축소하지 않는다. 계획을
   발전·보강하는 변경은 사용자 확인을 받은 뒤에만 한다. 진행 상황은 `docs/PROGRESS.md`에 갱신한다.
2. **Phase 순서를 지킨다.** 라벨과 Feature 누수(leakage) 테스트가 구현·통과되기 전에는 모델 최적화를
   시작하지 않는다. 각 Phase 끝에 완료 내용, 수정 파일, 테스트 결과, 데이터 한계, 위험, 다음 단계를 보고한다.
3. **main에 직접 커밋하지 않는다.** 작업 브랜치에서 커밋·푸시하고, PR은 요청이 있을 때만 만든다.
4. **데이터를 만들어내지 않는다.** 원본은 `data/raw/`(Git 제외), 출처는 `data/manifest.yaml`. 새 파일을
   쓰면 manifest에 출처·수집일·시간대·수정주가 기준·SHA-256을 추가한다. 네트워크가 막히면 그 사실을 보고한다.
5. **미래 정보 금지.** 새 지표·Feature는 `tests/test_no_lookahead.py` 방식의 검사를 통과해야 한다.
   최종 OOS 구간은 한 번만, 최종 평가에만 쓴다.
6. **E밴드(E_상한/E_중심/E_하한) 업체 수식은 미확인(pending)이다.** Bollinger라고 단정하지 말고, 실험에는
   이름이 분명한 대체 밴드(`envelope`, `bollinger`)만 쓴다. 수식을 확인하면 `VendorEBand`를 구현하고
   실제 차트 값과 대조하는 테스트를 추가한다.
7. **비밀정보 금지.** API 키·토큰·계좌번호를 코드·로그·Git에 넣지 않는다. 주문 기능은 범위 밖이다.
8. **사용자에게 하는 설명은 한국어로.** 코드 식별자·주석은 영어.
9. 확인 명령: `.venv/bin/python -m pytest -q`, `ruff check src tests`, `ruff format --check src tests`,
   `.venv/bin/soxl-alert data-report`, `.venv/bin/soxl-alert indicator-report`.
