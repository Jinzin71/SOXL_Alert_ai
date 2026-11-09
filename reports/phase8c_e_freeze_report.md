# Phase 8C E — 기존 OOS 저장소 동결 결과 (D11(b), 2026-11-09)

- **승인:** 사용자 결정 2026-11-09(결정 기록 21절)
  > D11(b) 기존 OOS 저장소 동결을 승인한다. sync-store --role oos가 2026-11-03 이후 막대를 거부하도록 기존 동작을 변경한다. OOS·개발 저장소 내용 변경, 평가 저장소 생성, sync-store 실행은 포함하지 않는다.
- **한 일:**
  1. 변경 전 동작을 시험으로 고정했다.
  2. 코드를 바꿨다.
  3. 변경 후 시험을 돌렸다.
- **하지 않은 일:**
  - 실제 `sync-store` 실행
  - 실제 OOS·개발 저장소의 읽기·쓰기
  - 평가 저장소 생성

## 1. 바뀐 동작

| 경우 | 변경 전 | 변경 후 |
|---|---|---|
| `sync-store --role oos`, 원본에 2026-11-03 이후 행이 하나라도 있음 | 그대로 복사해 OOS 저장소를 덮어씀 | **거부.** 저장소를 건드리지 않고 이유를 출력, 종료 코드 2 |
| `sync-store --role oos`, 원본 마지막 행이 2026-11-03 이하 | 복사 | 복사 (같음) |
| `sync-store --role dev` | `--allow-dev-resync`가 있어야 복사 | 같음 (동결 검사 없음) |
| `sync-store --role eval` | 승인 H와 등록이 필요 | 같음 (동결 검사 없음) |
| CLI 기본 역할(oos) | 위 oos와 같음 | 위 oos와 같음 |

**거부 규칙**
- 동결 기준은 `OOS_FREEZE_LAST_BAR = 2026-11-03`이다. T7 평가의 마지막 완전 막대다.
- 원본의 모든 파일(시장 연도 파일, 매크로 파일)에서 **날짜 열만** 읽는다. 값은 읽지 않는다.
- 2026-11-03보다 늦은 날짜의 행이 하나라도 있으면 거부한다.
  - 장중의 부분 막대(시가만 있는 행)도 막대로 보고 거부한다.
  - 매크로(VIX)만 늦어도 거부한다.
  - 새 연도 파일이 있어도 거부한다.
- 검사는 복사·삭제·쓰기 **전에** 한다. 거부되면 기존 저장소와 manifest는 바이트·수정 시각까지 그대로이고, 저장소가 없으면 아무것도 만들지 않는다.
- 출력 예:
  ```
  refused: the final-OOS store is frozen at 2026-11-03 (decision D11(b), 2026-11-09): the source has N row(s) dated after it in K file(s), first 2026-11-04 in market/SOXL/2026.csv; nothing was copied, removed or written
  ```

**주의**
- 기존 OOS 저장소를 만든 원본 커밋(`5dbaaeb`)에 2026-11-04 부분 막대가 들어 있으면, 같은 커밋으로 다시 동기화해도 이제 거부된다. 그 파일은 열어 보지 않았다.
- 기존 OOS 저장소가 손상되었을 때의 복구도 이 명령으로는 할 수 없다. 2026-11-03까지만 담긴 원본이 필요하다.

**변경 파일**
- `src/soxl_alert/data/store.py`: `OOS_FREEZE_LAST_BAR`, `OOSStoreFrozen`, 날짜 검사. `sync_store(role="oos")`만 검사한다.
- `src/soxl_alert/cli.py`: 거부를 `refused: …`로 출력하고 2를 돌려준다.
- `tests/test_oos_store_freeze.py`

## 2. 시험 결과

모든 시험은 **원본 데이터와 저장소 manifest가 없는 격리 사본**에서 돌렸고, 임시 디렉터리의 가짜 원본만 썼다. 실제 저장소는 읽지도 쓰지도 않았다.

### 변경 전 (커밋 `345638c`, 동작 고정)

| 묶음 | 결과 |
|---|---|
| `test_oos_store_freeze.py` 고정 시험 4개 | 4 passed |
| 기존 관련 시험(`test_store`, `test_two_stores`, `test_study_firewall`) | 26 passed, 1 skipped |
| **합계** | **30 passed, 1 skipped** |

고정 시험 4개:
- oos가 2026-11-03에서 끝나는 원본을 받아들인다.
- dev 역할은 2026-11-06까지의 원본도 받아들인다.
- 허용되는 oos 재동기화는 저장소를 교체한다.
- **(변경 전 동작)** oos가 2026-11-04 막대를 그대로 복사한다.

건너뛴 1개는 실제 저장소가 필요한 `test_synced_soxl_store_is_clean`이다(격리 사본에 데이터 없음).

### 변경 후

| 묶음 | 결과 |
|---|---|
| `test_oos_store_freeze.py` 13개 | 13 passed |
| 기존 관련 시험 | 26 passed, 1 skipped |
| **합계 (3회 연속)** | **39 passed, 1 skipped** |
| 격리 사본 전체 시험 | **223 passed, 19 skipped** (건너뜀은 모두 원본 데이터·저장소가 필요한 시험) |
| `ruff check src tests`, `ruff format --check src tests` | 통과 |

`test_oos_store_freeze.py`에서 변경 전 동작 시험 1개를 다음 시험들로 바꿨다. 나머지 3개는 그대로다.

| 요구 | 시험 |
|---|---|
| 거부와 이유 출력 | `test_oos_refuses_a_bar_after_the_freeze_and_says_why` |
| 경계일: 11-03 허용, 11-04 거부 | `test_boundary_11_03_allowed_11_04_refused` |
| 저장소 무변경(바이트·수정 시각) | `test_refusal_leaves_an_existing_store_byte_identical` (늦은 막대, 부분 막대, VIX만 늦음, 새 연도 파일의 4경우), `test_refusal_creates_nothing_when_no_store_exists` |
| dev 역할 영향 없음 | `test_dev_role_is_not_frozen` (그대로) |
| CLI 출력과 종료 코드 | `test_cli_prints_the_reason_and_returns_2`, `test_default_role_of_the_cli_is_oos_and_is_frozen` |
| 기존 우회 시험 | `test_dev_store_resync_needs_an_explicit_flag`, `test_dev_and_oos_roles_are_unchanged_and_sync_store_refuses_eval_roles`, `test_eval_store_collection_needs_approval_h_and_committed_registration` 등 기존 시험 그대로 통과 |

**기존 시험의 우연 실패 1건 (이번 변경과 무관)**
- 변경 후 첫 실행에서 `test_sample_gate_answers_one_bit_once_per_approved_checkpoint`가 1번 실패했다.
- 이 시험은 접근 기록 한 줄에 문자열 "71"이 없는지 검사한다. 그런데 그 줄에 든 무작위 SHA-256에 "71"이 우연히 들어 있었다.
  - 64자리 해시 하나에 "71"이 들어 있을 확률은 약 22%다.
- 다시 돌린 3회는 모두 통과했다.
- 시험은 고치지 않았다. 고치려면 별도 결정이 필요하다.

## 3. 절차 규칙과의 관계

- CLAUDE.md의 `sync-store` 절차 규칙은 바꾸지 않았다. 사용자 결정 없이 개발 저장소를 덮어쓰지 않고, 평가 저장소는 승인 H 뒤에만 만든다.
- **이제 OOS 저장소의 동결은 절차 규칙뿐 아니라 코드도 막는다.** 2026-11-03 뒤의 막대는 `sync-store --role oos`로 들어올 수 없다.
- 새 데이터는 후속 연구의 평가 저장소(`--role eval`, 승인 H와 등록 필요)로만 들어올 수 있다. 이 경로는 이번에 바꾸지 않았다.
- 실제 저장소의 manifest SHA-256은 그대로다.
  - 개발: `07aaa2bc…`
  - OOS: `67aa23d4…`
