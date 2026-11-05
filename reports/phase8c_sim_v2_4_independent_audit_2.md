# P8C-SIM-v2.4 본 실행 전 독립 감사 (2차)

작성: 2026-11-05 (UTC). 감사 대상: 브랜치 `ccr-05dd63a9-lbkkfr`, 커밋 `ac33deb`. 감사 전용 문서이며, 이 파일 외에는 아무것도 바꾸지 않았다.

## 0. 감사자 독립성 확인

- 이 세션(`session_01TEKsZ7fn1L99iPxMv3Sz9e`)은 계획·코드·보고서를 작성한 적이 없다.
- 대상 브랜치의 커밋 50개는 모두 다른 세션(`session_01TEKsZ6cP5owgXGFczkmzWL`)의 것이다(`git log --format='%(trailers:key=Claude-Session)'`로 확인).
- 이 세션의 작업 브랜치 `ccr-aca1f685-doc8np`는 감사 시작 시점에 대상 브랜치와 같은 커밋(`ac33deb`)이었다. 이 보고서는 그 위에 한 커밋으로 올린다.
- 다만 감사자는 작성 세션과 같은 Claude 계열 모델이다. 같은 계열의 맹점을 공유할 위험은 남는다(6절).

## 판정: NO_GO

- 계획과 코드의 핵심 수식(반복 배치, 마스크, 라벨, 예측, 왜곡, 11개 방법, 판정, 크기 기준, 선택, 길이 선택, V)은 일치한다. 참값 수식도 수학적으로 타당하고, 참값이 판정 입력으로 새는 경로는 없다.
- 그러나 **BLOCKING 1건(B1)**이 있다. 실행 패키지의 명령 순서대로 진행하면, 첫 샤드가 저장된 직후부터 `run record S`, 이어 하기, 이후 모든 명령이 `REFUSED`된다. 이전 감사도 이것을 찾지 못했다.
- 실행 승인은 코드 트리 해시(`sim_main d41d143d…`)에 묶인다. B1을 고치면 트리 해시가 바뀌므로, **현재 패키지의 승인 문구 초안으로는 승인할 수 없다.** 그래서 조건부 GO가 아니라 NO_GO다.
- 결과를 틀리게 만드는 결함은 아니다. B1은 안전한 쪽(거부)으로 실패한다. 그러나 실행이 끝까지 갈 수 없다.
- **GO로 가는 조건**
  1. B1과 MAJOR M1~M5를 고친다(core는 바꾸지 않는다).
  2. 각 수정에 실패를 재현하는 시험을 붙인다. 특히 B1은 "샤드 + 메타 파일이 있는 결과 폴더에서 `validate()`" 시험이 필요하다.
  3. 격리 사본에서 sim_main 시험과 `run validate`를 다시 돌려 새 트리 해시로 READY_FOR_USER_APPROVAL을 확인한다.
  4. 패키지(해시, 승인 문구, 운영·복구 문구)를 갱신한다.
  5. 수정분(diff)에 대한 독립 재감사를 받는다.

## 1. 감사 범위와 방법

**읽은 것:** 결정 기록 8~14절(**15절은 존재하지 않는다**: 최종 절이 14절이다), `phase8c_sim_v2_4_plan.md`, `sim_plan_v2_4.json` 전체, `phase8c_sim_v2_4_execution_package.md`, `sim_main/`, `exact_truth/`, `generator/`, `pilot/`(구조와 네임스페이스), 이들의 시험 파일. 이전 감사(`phase8c_sim_v2_4_independent_audit.md`)는 판정을 정한 뒤에만 읽었다(7절).

**실행한 것(모두 계획 외):**
- 고정 파일 해시 계산(sha256sum, `git rev-parse HEAD:<dir>`).
- 표준 라이브러리만으로 C15 샤드 검사 논리 재현(B1, M1).
- numpy만으로 `np.quantile`의 ±∞ 동작 확인(m6).
- `exact_truth.kernels`를 **계획 외 과정**(국면 전환, ρ 0.8, σ 0.5, rate 0.15, κ 2, 작은 격자 801/32/801, n = 64)에서 호출해 D2 닫힌 형태, H0_eq_D2 = 0, F4(c = 0) = Var(p₀)를 확인.
- 셀 목록에서 도달 불가·시나리오 셀 개수 세기(생성기 출력이며 OCRC 아님).

**하지 않은 것:** `run stage/record/report/reproduce`, `sim_approvals.json` 수정, 실행 승인 항목 생성, 계획 셀이나 P01~P10·X01~X08의 크기·검정력·포함률·d·SE_win 계산, 계획·코드·기존 보고서 수정, 데이터·네트워크 접근, 전체 pytest.

**환경 제약:** 이 컨테이너에는 scipy가 없고 numpy는 2.5.3이다(잠금은 numpy 2.5.4, scipy 1.18.1). 설치는 네트워크 접근이라 하지 않았다. 그래서 scipy를 가져오는 `validate.py`, `methods.py`, `criteria.py`, sim_main 시험은 실행하지 못했다. 이들에 관한 지적은 코드 정독과, 같은 논리를 표준 라이브러리로 옮긴 재현에 근거한다.

## 2. 일치 확인 (결함 아님)

| 항목 | 계획 | 코드 | 결과 |
|---|---|---|---|
| replicate_layout | burn-in 200, 개발 1,500(라벨 1~1,497), 간격 5, 평가 L, 선행 3, 정상 시작 | `generation.py` 166~182: `rows`, `ev0`, `e[:,0]`~N(0,1), 이후 √(1−ρ²) 배 | 일치 |
| 라벨 시점 | y_t = 1 ⇔ t+1..t+3에 충격 | `generation.py` 190 `win = shock[:,1:-2] \| shock[:,2:-1] \| shock[:,3:]`, 191·192 | 일치. 개발 라벨은 개발 구간 충격만 씀 |
| D1 시작점 | ⌊L/2⌋(0 기준), 이후 비교 모델 왜곡 | `generation.py` 206~208 `arange(n) >= n//2` | 일치 |
| D2 시작점·마스크 | ⌊L/2⌋ 이후 모든 행(선행 3행 포함) 위험 ×1.5, 초기화 없음 | `generation.py` 185~187 `arange(rows) >= ev0 + n//2`; `kernels.d2_mask` 63~72 | 일치. 시작점 전 3행만 부분 마스크 |
| 위험 상한 순서 | q = min(0.5, a·e^{σz−σ²/2}·κ·×1.5) | `kernels.base_q` 46~50(생성과 참값이 같은 함수) | 일치 |
| 국면 | 0 = 평온, 1 = 격동, 격동 비중 p_ct/(p_ct+p_tc) | `generation._regimes` 136~149, `kernels.regime_params` 37~43 | 일치(P09 격동 0.25) |
| 예측 | 기본 격자 p₀·p₀ᵘ 표의 선형 보간, a는 참값 표의 a_base | `generation.Tables` 116~133, `_interp` 152~157; `run.py` 31~32 | 일치 |
| 정보 구조 | shared: 같은 x, different: 독립 x′(s = 0.5), D3 새 모델 s = 2 | `generation.py` 194~200 | 일치 |
| 왜곡 | F1·F2 odds×k, F3·F4 logit(rate) 기준 퍼짐×c | `kernels.distort` 53~60(생성·참값 공용) | 일치 |
| 셀 사양 | 교차 귀무 'Fa-Fb' = (새, 비교), D0 문제의 0.001 강도 재사용 | `generation.spec_for` 57~67, `generator/cells.py` 106~108 | 일치(K21 = U5 = 0.001이라 재사용이 정확) |
| 11개 방법 | HAC(Bartlett, HLN h = 3, t_{n−1}), 비순환 MBB, 원형 SB(Geometric 1/L), type-7 | `methods.py` 23~107 | 일치. MBB 시작점 0..n−L_b(= 1..n−L_b+1), SB 원형 누적합의 다중 감김 처리 확인 |
| 판정 (a) | L_α > m, FAILED 별도 | `criteria.a_binary`, `shards.run_cell` 103~105 | 일치 |
| K8 | FAILED: 크기 PASS, 검정력 not-PASS, 셀 1% 초과 불허 | `criteria.size_rate`/`power_rate`/`size_criterion` | 일치 |
| 크기 기준 R2 | 셀별 α+τ+z_{1−γ/K_L}√((α+τ)(1−α−τ)/n_c), 경계 평균 ≤ α+τ | `criteria.cell_size_limit`·`size_criterion` | 일치. 경계값은 계획대로 ≤ |
| 선택 | admissible → 크기 보정 PASS율 중앙값 순위 → 동률은 K9 순서 → 다른 계열 → 같은 계열 → NO_SENSITIVITY / NO_METHOD | `stages.selection_record` 178~212, `criteria.select` | 일치. 동률 임계 √(2P(1−P)/300) |
| 크기 보정 순위 | c_{M,L} = Z_L 전체 반복의 (L_α − m)의 (1−α) type-7 분위수, 순위에만 | `stages.py` 191~197, `criteria.size_adjusted_threshold` | 일치(FAILED = +∞는 m1 참조) |
| 길이 선택 | C: 주 방법 크기 통과 + 시나리오 셀 Wilson 하한 중앙값 ≥ U6인 최단 길이 | `stages.length_record` 215~257, `criteria.choose_length` | 일치(Wilson 측면은 m5) |
| V | 크기 통과 + V 검정력 중앙값 ≥ U6 − 1.645√(U6(1−U6)/1000), 최종 | `stages.verification_record` 260~289, `criteria.v_status` | 일치 |
| 집계 | U9 중앙값, 도달 불가 제외 | `shards.stage_cells` 65~75, `criteria.aggregate_median` | 일치 |
| K5·K6 | reps_per_stage(셀 목록), B = 999/2000/2000 | `cells._stages`, `Context.B` | 일치 |
| 시드 | SHA-256('{plan}\|{stage}\|{cell}\|{rep}')[:16], SHA-256('{rep_seed}\|{method}')[:16] | `common.py` 50~59, `shards.py` 100 | 일치. 배치 크기와 무관(시험 있음) |

**참값 수식 (항목 2)**
- 라벨 항등식 E[(p−y)²|G] = (p−π)² + π(1−π)로 y가 빠진다. 각 예측을 자기 정보 집합의 조건부 기대로 분해하면(f가 σ(x′,R)-가측이면 m′ = E[π|x′,R]) E[(f−π)²] = E[(f−m′)²] + E[(m′−π)²]이고, x와 x′의 교환 가능성으로 E[(m′−π)²] = E[(m−π)²]다. 그래서 D0·교차·D1·D2를 한 개의 x 위 적분으로 계산해도 된다. 같은 정보·다른 정보 모두 성립한다.
- D3: E[(p₀−π)²] = E[π²] − E[p₀²]에서 ℓ(F1,2) − E[p₀,₀.₅²] + E[p₀,₂²]. X06: E[p₀²] − E[p₀ᵘ²]. X05: p₀ᵘ 위의 ℓ. 모두 타당하다.
- 모델 p₀는 이동을 모르는 정상 사후 z|x로 계산되고, 이동은 z의 동역학을 바꾸지 않으므로 p₀^mask가 이동 아래의 참 조건부 기대다.
- 계획 외 과정 수치 확인: `truth_d2`와 닫힌 형태 ((n−⌊n/2⌋)/n)·{E[(F(p₀)−p₀^full)²] − E[(p₀−p₀^full)²]}가 −0.002436256397356652로 일치, H0_eq_D2 = 0.0, ℓ(F4,0) − Var(p₀) = 3.0e−13.

**참값 누출:** 참값 값(`truth_base`)은 `shards.cell_truth`(43~62)를 통해 포함률 집계(`coverage_counts`, 136~138)에만 들어간다. `spec_for`는 참값 표에서 강도(`strength`)만 읽는다. `methods.py`·`criteria.py`는 생성·참값 모듈을 가져오지 않는다. 선택·길이·V 기록 함수도 포함률을 읽지 않는다. 누출 경로는 없다.

**해시 (항목 3):** 현재 파일 바이트가 고정 기록과 모두 일치한다.

| 파일 | SHA-256 / 트리 | 기록과 |
|---|---|---|
| `sim_plan_v2_4.json` | `e2d8f314…be3bc` | freeze 2 기록·패키지와 같음 |
| `v2_4_cell_list.json` | `546e3765…cb13c` | K12와 같음 |
| `v2_4_truth_table.json` | `ff450362…2f9d2` | freeze_record와 같음 |
| `generator/logs/generator_record.json` | `328d7a9c…4b9ec` | 같음 |
| `pilot/logs/pilot_record_r2.json` | `14d4088f…cca6de` | 같음 |
| `v2_4_freeze1_record.json` | `c23192f9…1fccb` | 같음 |
| `sim_main/env_lock.txt` | `abcb9bcf…23739` | 패키지와 같음 |
| 트리 sim_main / exact_truth / generator | `d41d143d…` / `a5bd7779…` / `b5f6a21e…` | 패키지와 같음 |

1차 고정 커밋 `53810bb`이 이 클론에 있다(`git cat-file -t` = commit). 셀 목록: 길이당 1,190셀 중 도달 불가 57셀, 시나리오 셀 도달 가능 119개, Z_L 도달 불가 0개로 패키지 서술과 같다.

## 3. 결함

### BLOCKING

**B1. C15가 샤드의 메타 파일까지 샤드로 읽어, 첫 샤드가 생기는 순간 검증이 NOT_READY가 된다**
- 근거:
  - `run_shard`는 결과를 `shard_NNNNN.json`, 메타를 `shard_NNNNN.meta.json`에 쓴다(`sim_main/shards.py` 141~147, 178~181).
  - `validate.c13_c15`는 `outdir.glob("*/shard_*.json")`을 돈다(`sim_main/validate.py` 211). 이 패턴은 `shard_00000.meta.json`에도 맞는다(`*`가 `00000.meta`에 맞음).
  - 메타 본문은 `{"cpu_seconds", "result_sha256"}`뿐이라 `b.get("plan_sha256") == plan_sha`가 거짓이다(`validate.py` 212~213). 그래서 C15 = FAIL, 상태 = NOT_READY다.
  - `run.py`는 validate 외의 모든 명령 앞에서 `require_ready()`를 부른다(`run.py` 44~51, 65).
- 영향(패키지 4절 명령 순서 그대로):
  - `run stage S`의 첫 호출은 샤드가 없을 때 검증하므로 통과한다.
  - 그 뒤 `run record S`는 REFUSED다. 선택 기록을 만들 수 없어 C·V로 갈 수 없다.
  - `--max-minutes`로 나눈 이어 하기, 컨테이너 회수 뒤 복구(패키지 8절)도 모두 REFUSED다.
  - 본 실행은 S 샤드만 남긴 채 끝까지 갈 수 없다. 결과를 틀리게 만들지는 않는다.
- 왜 시험이 못 잡았나: `test_validate.test_record_order_and_shard_hashes`(`sim_main/tests/test_validate.py` 17~28)는 `.json`만 쓰고 메타 파일을 쓰지 않는다. `test_pipeline`은 `stages` 함수를 직접 불러 검증을 거치지 않는다.
- 재현(표준 라이브러리, `validate.py` 210~213의 논리를 그대로 옮김):
  ```python
  import json, hashlib; from pathlib import Path
  out = Path("t"); (out/"S").mkdir(parents=True)
  body = json.dumps({"plan_sha256": "p"*64, "cell_list_sha256": "c"*64}).encode()
  (out/"S"/"shard_00000.json").write_bytes(body)
  (out/"S"/"shard_00000.meta.json").write_bytes(json.dumps(
      {"cpu_seconds": 1.0, "result_sha256": hashlib.sha256(body).hexdigest()}).encode())
  ok = True
  for p in sorted(out.glob("*/shard_*.json")):
      b = json.loads(p.read_text()); ok &= b.get("plan_sha256") == "p"*64
  print([p.name for p in sorted(out.glob("*/shard_*.json"))], ok)
  # -> ['shard_00000.json', 'shard_00000.meta.json'] False
  ```
  scipy가 있는 환경에서는 같은 폴더로 `validate.c13_c15(out, "p"*64, "c"*64)`를 부르면 두 번째 반환값이 FAIL임을 직접 볼 수 있다.
- 최소 수정: C15의 패턴을 결과 파일로 한정한다(예: `shard_[0-9][0-9][0-9][0-9][0-9].json`, 또는 `p.name.endswith(".meta.json")` 제외). 메타 파일이 있는 결과 폴더에서 `validate()`가 READY를 유지하는 시험과, 다른 plan 해시 샤드가 있으면 FAIL인 시험을 함께 둔다.

### MAJOR

**M1. 손상된 샤드·메타 파일이 복구 대신 예외로 끝난다**
- 근거:
  - 세 파일은 임시 파일·`os.replace` 없이 바로 덮어쓴다(`shards.py` 175, 178, 179).
  - `shard_done`은 메타를 예외 처리 없이 파싱한다(`shards.py` 189). `consumed_cpu_hours`도 같다(208). 이것은 `run_stage`의 맨 앞 `k11_exceeded`에서 불린다(`stages.py` 103).
  - B1을 고쳐도, C15는 샤드 결과 파일을 예외 처리 없이 파싱한다(`validate.py` 212). 쓰다 만 결과 파일 하나가 `validate()` 전체를 `JSONDecodeError`로 멈춘다.
- 재현: 위 B1 재현 폴더에 `shard_00001.json`을 결과 바이트의 앞 20바이트로 쓰고 같은 루프를 돌리면 `JSONDecodeError`가 난다. 메타를 자르면 `shard_done`과 `consumed_cpu_hours`가 같은 예외를 낸다(코드 정독; 이전 감사 M1이 미니 문맥에서 재현).
- 영향: 패키지 7·8절의 "불완전한 샤드는 해시 검사로 다시 계산된다", "같은 명령으로 재시작"이 `pool.terminate()`나 컨테이너 회수 때 사실이 아니다.
- 최소 수정: 임시 파일 + `os.replace`로 원자적으로 쓴다. `shard_done`은 파싱 실패를 미완료로 본다. C15는 짝이 맞는(메타의 `result_sha256`이 맞는) 결과만 검사하고 나머지는 "미완료 n개"로 보고한다. `consumed_cpu_hours`는 손상 메타를 건너뛰고 개수를 보고한다.

**M2. 강도·참값 표, 생성기 기록, 파일럿 기록의 해시를 실행 전에 대조하지 않는다**
- 근거:
  - `plan_final.freeze_record`에 세 파일의 SHA-256이 있다(`sim_plan_v2_4.json` freeze_record).
  - `validate()`는 세 파일을 읽기만 한다(`validate.py` 266~267). C6(76~84), C17(239~257), C18(291) 어디에도 해시 대조가 없다. 셀 목록만 K12와 대조한다(C7, 86~96).
  - 본 코드는 비교 모델 강도와 a를 참값 표에서 읽는다(`run.py` 29~32, `generation.spec_for` 53~54). 참값 표는 `phase8c/` 바로 아래에 있어 C10의 깨끗한 트리 검사(`validate.py` 120, CODE_DIRS만)에도 들어가지 않는다.
- 재현: `cm.TRUTH_TABLE`이 가리키는 파일의 강도 하나를 바꾸면(C6의 수렴·상태 조건만 유지되면) C1~C18 중 어느 것도 FAIL이 되지 않는다(정독). 이전 감사 M3이 스크래치 사본으로 READY_FOR_USER_APPROVAL 유지를 재현했다.
- 영향: 실행 승인이 plan_final·셀 목록·코드·잠금을 묶어도, 실험의 핵심 입력(강도)은 묶이지 않는다.
- 최소 수정: 검증에서 세 파일(그리고 freeze 1 기록)의 SHA-256을 `plan.freeze_record`와 대조하고, 다르면 FAIL. `build_context`도 같은 대조를 한다.

**M3. 샤드와 기록이 코드 트리·잠금·방법 목록에 묶이지 않아, 다른 코드나 환경의 결과가 섞일 수 있다(샤드 혼합)**
- 근거:
  - 계획 R2: "Outputs record plan, cell-list and code hashes." 샤드 본문은 plan·셀 목록 해시만 담는다(`shards.py` 165~171). 단계 기록은 `code_commit = HEAD`(문서 커밋일 수 있음)만 담는다(`stages.py` 170~175).
  - 코드를 고치면 새 승인이 필요하지만 **plan_final은 그대로이므로 시드도 그대로**다. `shard_done`은 plan 해시만 보므로(`shards.py` 185~199), 이전 트리·이전 numpy로 만든 샤드를 완료로 인정한다. 셀 목록 해시도 `shard_done`에서는 보지 않는다.
  - `_stage_results`는 셀 ID만 대조하고(`stages.py` 139~141), 샤드의 `methods`·`B`가 현재 선택 기록·K6와 같은지 보지 않는다.
  - `execution_entry`는 조건에 맞는 마지막 항목을 쓴다(`validate.py` 55~64). 단계 사이에 새 항목이 추가되면 검증은 새 항목 기준으로만 통과한다.
- 재현: 정독. `run_shard` 본문의 키는 `plan_sha256, cell_list_sha256, stage, shard, cells(, lo05_sha256)`뿐이다.
- 영향: B1 수정 뒤 재감사를 거쳐 코드가 바뀌는 바로 그 상황(이미 S 샤드 일부가 있는 경우)에서, 두 코드 버전의 샤드가 한 단계 결과로 합쳐질 수 있다. 재현(Q17)은 10%만 다시 계산하므로 다 잡지 못한다.
- 최소 수정: 샤드 본문과 세 단계 기록에 세 트리 해시와 잠금 해시를 넣는다. `shard_done`·`_stage_results`·C15가 현재 값(그리고 실행 승인 항목)과 대조한다. 셀별 `methods`와 `B`도 현재 값과 대조한다. 기록에는 사용한 샤드 결과 해시 목록(manifest)을 넣는다.

**M4. 단계 기록의 사슬과 불변성을 검사하지 않아, 커밋된 기록을 결과를 본 뒤 고쳐도 통과한다**
- 근거:
  - `committed_record`는 "파일이 커밋되어 있고 HEAD와 같으며 plan·셀 목록 해시가 맞는지"만 본다(`stages.py` 47~54). 기록 내용이 샤드에서 다시 계산한 값과 같은지, 처음 커밋 뒤 바뀐 적이 없는지는 보지 않는다.
  - 길이 기록은 `selection_record_sha256`을 담지만(`stages.py` 253), V는 그 값을 현재 선택 기록과 대조하지 않는다(`methods_for` 70~76). 검증 기록의 `length_record_sha256`(285)도 아무도 대조하지 않는다.
  - C13은 기록의 존재 순서와 plan 해시만 본다(`validate.py` 200~214). C15는 "출력 뒤 plan·셀 목록·승인 변경 없음"인데, 승인 파일 변경은 보지 않는다.
- 재현(정독): C 결과를 본 뒤 `length_record.json`의 `selected_length`나 `methods_at_selected_length`를 바꿔 다시 커밋하면, `methods_for("V")`가 그대로 받아들인다. 선택 기록의 `primary`를 바꿔 다시 커밋하는 경우도 같다(`test_pipeline.py` 172~179가 바로 이 방식으로 기록을 손으로 바꾼 뒤 C·V를 돌린다).
- 영향: 계획 R5·C13·C14·C15와 "the committed selection record is final"이 코드로 강제되지 않는다. 사전등록의 핵심인 "결과로 고르지 않음"이 운영 규율에만 기대게 된다.
- 최소 수정: 다음 단계 시작 전에 이전 기록을 커밋된 샤드에서 다시 계산해 바이트가 같은지 확인한다. 사슬 해시(`selection_record_sha256`, `length_record_sha256`)를 대조한다. `git log --follow`로 기록 파일의 커밋이 하나뿐인지 확인한다.

**M5. 선택 길이가 없으면(NOT_DECIDABLE_AT_THIS_SCALE) Q17 재현이 기록 없이 중단된다**
- 근거: `reproduce`는 S, C, V를 차례로 돌며(`stages.py` 302~305) V에서 `methods_for`를 부른다. 선택 길이가 None이면 `SystemExit`가 난다(72~75). 그래서 S·C 재현을 계산한 뒤 기록(`reproduction_record.json`)을 쓰지 못한다.
- 재현(정독): 길이 기록이 `selected_length: null`이면 `reproduce`는 V 단계에서 `SystemExit`. 이전 감사 M2가 미니 문맥에서 재현했다.
- 영향: 패키지 8절은 NOT_DECIDABLE을 "유효한 결과"로 안내하지만, 그 결과에는 결정 기록 9절 Q17("결과 수용 전 독립 재현")이 붙을 수 없다.
- 최소 수정: 선택 길이가 없으면 V를 `NOT_APPLICABLE (NOT_DECIDABLE_AT_THIS_SCALE)`로 기록하고 S·C 재현만 기록한다. 시험을 붙인다.

### MINOR

- **m1. K11 정지가 단계 경계가 아니라 호출 경계에서 일어난다.** `run_stage`가 호출마다 맨 앞에서 검사한다(`stages.py` 103~105). `--max-minutes`로 나누면 단계 중간에서 INCOMPLETE가 나고 기록에는 `stopped_before_stage`로 적힌다. `reproduce`는 K11을 아예 검사하지 않는다(298~). 상한 95 대 예상 상한 47.13이라 실제로 닿을 가능성은 낮고, 닿으면 안전한 쪽으로 멈춘다. 그래서 MINOR로 본다(이전 감사는 MAJOR). 수정: 단계의 샤드가 하나도 없을 때만 검사하고, `reproduce`도 시작 전에 검사한다.
- **m2. 실행 승인 항목이 커밋되었는지 보지 않는다.** C10의 깨끗한 트리 검사는 CODE_DIRS만 본다(`validate.py` 120). 작업 트리에만 있는 `sim_approvals.json` 항목으로도 READY가 된다. 또 `stages`의 함수(`run_stage`, `selection_record`, `reproduce`)는 검증 없이 직접 부를 수 있다(관문은 `run.py` 44~51에만 있다). 항목이 사용자의 승인인지는 코드로 보장할 수 없는 절차상 한계다. 수정: 승인 파일이 커밋되었는지 확인하고, 단계 함수 안에서도 `require_ready()`를 부른다.
- **m3. 고정 core의 K17과 파일럿 실제 네임스페이스가 다르고, C12가 계획이 아닌 값을 검사한다.** K17·`seeds.pilot`은 `'pilot'`인데 파일럿 r2는 `pilot_r2`를 썼다(`pilot/run_pilot.py` 28). C12는 `pilot_r2`를 기대값으로 박아 두었다(`validate.py` 196). 파일럿은 시간 측정 전용이라 결과에는 영향이 없다. 수정: 결정 기록에 이 편차를 명시하고, C12의 기대값 근거를 적는다.
- **m4. 몇몇 검사가 이름보다 약하다.** C4의 L12는 2차 고정 뒤에도 `"DEFERRED"` 문자열이다(`generator/plan_check.py` 106; C7이 실질을 대신함). C7의 "regeneration identical"은 다시 생성하지 않고 생성기 기록의 플래그를 읽는다(`validate.py` 92). C14는 소스 문자열 검색이다(217~223). C18은 생성기 기록의 `pass` 값을 읽기만 한다(291). `seeds.collision_check: true`는 구현되지 않았다(`grep collision` 결과 없음).
- **m5. Wilson 하한의 측면이 v2.4 문면에 명시되지 않았다.** 계획은 "per-cell Wilson lower bounds at level 0.95"만 적었고, 코드는 단측 z = Φ⁻¹(0.95) = 1.645를 쓴다(`criteria.py` 75~81). 하한에 대한 "수준 0.95"의 관례적 해석이 단측이고, V 여유도 단측 1.645(`U16_V_margin` mc_one_sided_0.05)라 일관된 해석이다. 그래서 MINOR로 보지만(이전 감사는 MAJOR), 길이 선택을 바꿀 수 있는 해석이므로 승인 문구에 명시해야 한다.
- **m6. c_{M,L}의 FAILED = +∞ 처리와 비표준 JSON.** FAILED를 +∞로 넣는 것(`criteria.py` 88~92)은 계획에 명시되지 않은 해석이다. numpy 확인 결과 FAILED 비율이 5%면 분위수 = inf, 6%면 NaN이다. 그런 방법은 1% 규칙으로 이미 불허라 선택에는 영향이 없다. 다만 선택 기록에 `Infinity`/`NaN`이 표준 JSON이 아닌 형태로 쓰인다(`common.dumps`가 `allow_nan` 기본값). L_0.05의 float32 저장(`shards.py` 116)도 순위 전용의 미명시 해석이다. 승인 문구에 공개한다.
- **m7. V 자동 시작과 INCOMPLETE_V가 구현되지 않았다.** 계획 `length_selection.V_criteria`는 "auto-started … V not run or aborted → INCOMPLETE_V"다. 코드에는 V를 자동으로 시작하는 경로도, INCOMPLETE_V를 쓰는 코드도, 최종 선택 우선순위 1~7의 최종 상태를 모아 쓰는 명령도 없다.
- **m8. 재현 기록에 실행 환경이 남지 않는다.** 패키지는 같은 환경 재현이면 그렇게 표시하라고 하지만(8절), `reproduce`의 기록(`stages.py` 301, 321~327)에는 환경(잠금 일치, 호스트·컨테이너 식별, numpy BLAS)이 없다. 또 "같은 환경 재현을 표시하고 진행"은 Q17("독립 재현")을 완화하는 운영 결정인데 사용자 결정으로 기록되어 있지 않다.
- **m9. 패키지의 운영 서술 일부가 코드보다 강하거나 다르다.** 복구·이어 하기 서술(7·8절)은 B1·M1 때문에 현재 사실이 아니다. "K11은 커밋된 샤드 메타의 CPU 시간 합"이라 했지만 코드는 디스크에 있는 메타를 센다(`shards.py` 202~209). "결과는 한 번에 돌린 것과 바이트 단위로 같다(시험으로 확인함)"는 같은 프로세스 안의 분할만 시험했다. 결정 기록에는 15절이 없다(감사 요청의 "8~15절" 중 15절 부재).

## 4. 감사 항목별 요약

| 항목 | 결과 |
|---|---|
| 1. 코드와 계획의 일치 | 수식과 규칙은 일치(2절 표). 미명시 해석: m5(Wilson 측면), m6(+∞, float32). 미구현: m7(V 자동 시작, INCOMPLETE_V), m4(충돌 검사) |
| 2. 참값 수식, 누출 | 타당. 계획 외 과정 수치로 D2 닫힌 형태·H0_eq_D2·F4 경계 확인. 누출 경로 없음 |
| 3. 해시와 고정 절차 | 현재 파일 해시는 모두 기록과 같다. 그러나 참값 표 등 미대조(M2), 결과에 코드·잠금 해시 없음(M3), 기록 사슬 미대조(M4), C15가 메타 파일을 오인(B1), 이름보다 약한 검사(m4) |
| 4. 사전등록 위반 | 결과를 본 뒤 바꿀 경로: 커밋된 기록 수정(M4), 코드 교체 뒤 샤드 혼합(M3), 강도표 교체(M2). 위임 범위: 결정 기록 11~14절은 실행 승인을 위임하지 않았고 항목도 없다(확인). 다만 core K17과 다른 파일럿 네임스페이스(m3), Q17 완화(m8)는 고정 문면 밖의 결정이다. 승인 없는 실행: CLI는 거부, 함수 직접 호출과 미커밋 승인 항목은 막지 못함(m2) |
| 5. 실행 중 충돌·복구 | 경계값: 계획의 ≤·<·≥와 일치. 검정력 0·1 동률: 수정됨. NO_METHOD 전 길이: C 0샤드 → NOT_DECIDABLE, V 거부(정상). 민감도 없음: 주 방법만으로 진행(정상). 선택 길이 없음: 재현 중단(M5). 강제 종료·손상 파일: M1. K11: m1. 샤드 혼합: M3. 가장 큰 문제는 정상 경로 자체가 B1로 막힌다는 점 |
| 6. 패키지의 정직성 | 한계(실데이터 아님, 도달 불가 57셀, D1·D2 교차 귀무 없음, 독립성 제한, NOT_DECIDABLE의 의미, 사후 조정 표시)는 정직하다. 운영·복구 약속은 현재 코드에서 성립하지 않는다(m9) |

## 5. 권고 순서

1. B1, M1~M5를 고친다. core와 셀 목록·참값 표는 바꾸지 않는다. 결정 기록에 새 절로 적는다.
2. 각 수정에 실패 재현 시험을 붙인다. 특히 "메타 파일이 있는 결과 폴더에서 `validate()`"와 "CLI(`run.main`)로 S → record S → C를 미니 문맥에서 끝까지" 시험을 둔다. 현재 시험은 CLI 관문을 지나는 다단계 경로를 한 번도 지나지 않는다.
3. 잠금 환경(scipy 포함)의 격리 사본에서 sim_main 시험과 `run validate`를 다시 돌리고, 새 트리 해시로 패키지와 승인 문구를 갱신한다. m5·m6의 해석을 승인 문구에 명시한다.
4. m1~m9는 같은 수정에서 처리하거나, 처리하지 않는 항목을 패키지에 한계로 적는다.
5. 수정분에 대해 새 세션의 독립 재감사를 받는다.
6. 사용자가 승인 문구를 검토하고 실행 항목을 직접 만든다(위임 불가).

## 6. 감사자의 한계

- 같은 Claude 계열 모델이다. 세션은 독립이지만 사고방식의 맹점은 공유할 수 있다.
- scipy가 없어 `validate.py`·`methods.py`·`criteria.py`와 sim_main 시험을 실행하지 못했다. B1·M1은 같은 논리를 표준 라이브러리로 옮겨 재현했고, M2~M5와 MINOR는 정독에 근거한다. 이전 감사가 M2·M3·M5에 해당하는 것을 실제 코드로 재현했다고 적었다(7절).
- 실제 SIGKILL, 다중 작업자 병렬 실행, 다른 환경의 부동소수점 재현은 확인하지 않았다.
- 계획 셀의 크기·검정력은 금지라 계산하지 않았다. 그래서 방법들의 실제 동작 특성(예: 어떤 길이에서 NO_METHOD가 날지)에 관한 판단은 하지 않았다.
- 결정 기록의 위임이 실제로 사용자가 한 것인지는 문서로만 확인했다.

## 7. 이전 감사(`phase8c_sim_v2_4_independent_audit.md`, 작성자 자신의 감사)와 대조

판정을 정한 뒤에 읽었다. 이전 판정은 **조건부 GO**(BLOCKING 0, MAJOR 6, MINOR 7)이고, 이번 판정은 **NO_GO**(BLOCKING 1, MAJOR 5, MINOR 9)다.

| 이번 | 이전 | 관계 |
|---|---|---|
| **B1** C15 메타 파일 오인 | 없음 | **이전 감사가 놓침.** 이전 감사는 미니 문맥에서 샤드를 만들었지만 그 폴더로 `validate()`를 부르지 않았다. 원 작성자의 시험도 같은 공백을 가졌다 |
| M1 손상 파일 | M1 | 같음. 이번에는 C15의 결과 파일 파싱 예외도 추가 |
| M2 참값 표 등 해시 미대조 | M3 | 같음 |
| M3 샤드 혼합 | M4 + m6 | 같음. 이번에는 `shard_done`의 셀 목록 해시 미검사, 시드 불변(plan 불변) 때문에 혼합이 조용히 일어나는 이유를 추가 |
| M4 기록 사슬·불변성 | 일부(m6, m4의 C13) | 이번이 더 강하게 봄. 커밋된 기록을 손으로 고쳐 다시 커밋하는 경로를 사전등록 위반 경로로 MAJOR 처리 |
| M5 NOT_DECIDABLE 재현 중단 | M2 | 같음 |
| m1 K11 호출 경계 | M5 | 같은 현상. 심각도 다름(이번 MINOR: 닿을 가능성 낮고 안전 쪽 정지). `reproduce`의 K11 미검사는 이번에 추가 |
| m5 Wilson 측면 | M6 | 같은 지점. 심각도 다름(이번 MINOR: 관례·V 여유와 일관). 승인 문구 명시 요구는 같음 |
| m2 승인 항목·직접 호출 | m5 | 같음 + 미커밋 승인 항목 추가 |
| m3 파일럿 네임스페이스 | 없음 | 이번에 추가 |
| m4 약한 검사 | m4 + m2 | 같음 |
| m6 +∞·float32·비표준 JSON | m1 | 같음 + NaN/Infinity 직렬화 추가 |
| m7 V 자동 시작·INCOMPLETE_V | m3 | 같음 |
| m8 재현 환경 미기록 | 없음 | 이번에 추가 |
| m9 패키지 운영 서술 | m7 | 같음 + 결정 기록 15절 부재 |

- 두 감사 모두 계획·코드 수식 일치와 참값 타당성·무누출에서 결론이 같다.
- 결정적 차이는 B1이다. 이전 감사는 "지금 파일 그대로 실행해도 결과 자체가 틀린다는 근거는 없다"고 했고, 그것은 맞다. 하지만 실행이 끝까지 갈 수 없다는 점을 놓쳤다. 승인이 트리 해시에 묶이므로 현재 패키지로는 승인할 수 없어 NO_GO로 본다.
- 이전 감사의 GO 조건(M1~M5 수정, 시험, 재검증, 해석 명시)은 이번 권고와 대부분 겹친다. 여기에 B1, 기록 사슬(M4), CLI 경로 시험을 더해야 한다.
