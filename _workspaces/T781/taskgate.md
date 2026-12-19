### taskgate T781 (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T781`, HEAD `05ce661a8463`, compiler `D:/projects/compiler/new lang/build-snap-T781/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 7.0 GB (0.8 x 8.7 GB available at start); peak reserved 0.2 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 12 file(s) (working tree of build-snap-T781 vs HEAD)
  - `.claude/agents/axiom-qa.md`
  - `.claude/skills/axiom-tasks/scripts/fullrun.py`
  - `tests/perf/memory/baseline.json`
  - `tests/perf/memory/caps.json`
  - `tests/perf/memory/corpus.json`
  - `tests/perf/memory/hello.ax`
  - `tools/affected_map.txt`
  - `tools/memgate.py`
  - `tools/taskgate.py`
  - `tools/tests/memgate/run_selftests.py`
  - `tools/tests/memgate/test_integration.py`
  - `tools/tests/memgate/test_memgate.py`
- planned: 42 ids (own 0, affected 6, smoke 36; deduplicated), 1 under selfhost/; ETA <= 1m19s at -j 2
- wall time: 977.4 s (axtest 304.0 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 6 | 6 | 6 | 0 | 0 | 0 | 0 |
| smoke | 36 | 57 | 57 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 42 | 63 | 63 | 0 | 0 | 0 | 0 |

Counts per group:

| group | ids | failing | parts |
|---|---|---|---|
| abi | 1 | 0 | smoke |
| build_native | 1 | 0 | smoke |
| conformance | 1 | 0 | smoke |
| diff | 2 | 0 | smoke |
| driver | 1 | 0 | smoke |
| encode | 1 | 0 | smoke |
| examples | 1 | 0 | smoke |
| ffi | 1 | 0 | smoke |
| fmt | 1 | 0 | smoke |
| fuzz | 1 | 0 | smoke |
| hir | 1 | 0 | smoke |
| inspect | 1 | 0 | smoke |
| lex | 1 | 0 | smoke |
| link | 1 | 0 | smoke |
| link2 | 1 | 0 | smoke |
| lir | 1 | 0 | smoke |
| mc | 1 | 0 | smoke |
| mir | 1 | 0 | smoke |
| modules | 1 | 0 | smoke |
| obj | 1 | 0 | smoke |
| opt | 1 | 0 | smoke |
| opt2 | 1 | 0 | smoke |
| parse | 1 | 0 | smoke |
| perf | 1 | 0 | smoke |
| programs | 1 | 0 | smoke |
| resolve | 1 | 0 | smoke |
| run | 2 | 0 | smoke |
| selfhost | 1 | 0 | smoke |
| std | 1 | 0 | smoke |
| tools | 7 | 0 | affected, smoke |
| typeck | 1 | 0 | smoke |
| ui | 1 | 0 | smoke |
| unit | 1 | 0 | smoke |
| verify | 1 | 0 | smoke |

Affected-set derivation (rule per id; rules in `tools/axtest_affected.py`):

- `tools/taskgate_smoke_check/healthy_change_passes.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- `tools/taskgate_smoke_check/markdown_names_problems.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- `tools/taskgate_smoke_check/new_group_with_pool_passes.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- `tools/taskgate_smoke_check/new_group_without_pool_fails.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- `tools/taskgate_smoke_check/preexisting_gap_is_printed_not_failing.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- `tools/taskgate_smoke_check/range_base_decides_newness.test` <- test: cache-inputs: tools/taskgate.py names tools/taskgate.py
- tool self-tests `tools/tests/axtest` <- tools: test_cache_qa.py names tools/affected_map.txt
- tool self-tests `tools/tests/memgate` <- tools: tools/memgate.py changed
- tool self-tests `tools/tests/taskgate` <- tools: test_taskgate.py names tools/affected_map.txt
- no-op (select nothing): `.claude/agents/axiom-qa.md`, `.claude/skills/axiom-tasks/scripts/fullrun.py`
- unmatched changed files: `tests/perf/memory/baseline.json`, `tests/perf/memory/caps.json`, `tests/perf/memory/corpus.json`, `tests/perf/memory/hello.ax`

Smoke: seed=2547044906, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`; picks abi=`abi/win64_float/native_abi_calls.test`, build_native=`build_native/stress_4096_jumps.ax`, conformance=`conformance/p5/0114_prog_a_hello.ax`, diff=`diff/opt/const_fold.ax`, driver=`driver/help.test`, encode=`encode/atomics/encode_atomics.ax`, examples=`examples/grep.test`, ffi=`ffi/win64_abi_oracle/win64_layout_offsetof.test`, fmt=`fmt/if_comptime/if_comptime.test`, fuzz=`fuzz/qa_seed_test.ax`, hir=`hir/types.ax`, inspect=`inspect/async_layout.test`, lex=`lex/L02_tuple_index.ax`, link=`link/objdump_validate.test`, link2=`link2/multi_mod_pkg`, lir=`lir/neg.test`, mc=`mc/regalloc/fixed_regs_o2.ax`, mir=`mir/build/bitnot.ax`, modules=`modules/std_root.test`, obj=`obj/determinism/string_symbols.test`, opt=`opt/const_fold_run.ax`, opt2=`opt2/qa_boundary_sroa_inline_seam.ax`, parse=`parse/async/async_fn_and_await.ax`, perf=`perf/loop.ax`, programs=`programs/expr_interp.ax`, resolve=`resolve/simple.ax`, run=`run/numeric/qa_div_zero.ax`, selfhost=`selfhost/intrinsics/qa_intrinsic_seams.ax`, std=`std/core/qa_primitives.ax`, tools=`tools/build_axiomc_fallback/stage1_failure_is_not_a_seed_failure.test`, typeck=`typeck/int128/int128_lex_overflow_neg.ax`, ui=`ui/typeck/type_unknown.ax`, unit=`unit/kernel/hash_vectors_current.test`, verify=`verify/drop/cond_drop_flag_ok.test`

Cache: CACHED 0, miss 30, uncacheable 12, stored 30, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T781\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
Tool self-tests: `tools/tests/axtest` FAIL (SELFTEST 147 tests, 1 failures, 0 errors, 211.4 s); `tools/tests/memgate` PASS (SELFTEST 54 tests, 0 failures, 0 errors, 6.4 s); `tools/tests/taskgate` PASS (SELFTEST 54 tests, 0 failures, 0 errors, 136.4 s)
- NEW tool self-test failure: `tools/tests/axtest::test_axtest.OutputTests.test_cleanup_of_temp_dirs`
archcheck: clean (exit 0) archcheck: 279 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 104 s
memgate: not run (the change set touches neither compiler/ nor std/)
axtest: `TOTAL 63 PASS 63 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

TASKGATE T781 exit=1 (tool self-tests failed: tools/tests/axtest)
