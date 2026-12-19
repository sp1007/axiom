### taskgate T781 (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T781`, HEAD `05ce661a8463`, compiler `D:/projects/compiler/new lang/build-snap-T781/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- memory budget 6.4 GB (0.8 x 7.9 GB available at start); peak reserved 0.2 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 2 file(s) (file C:/Users/sp/AppData/Local/Temp/claude/s/674202852569/scratchpad/changed.txt)
  - `compiler/README.md`
  - `tools/memgate.py`
- planned: 36 ids (own 0, affected 0, smoke 36; deduplicated), 1 under selfhost/; ETA <= 1m29s at -j 2
- wall time: 129.0 s (axtest 106.6 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| smoke | 36 | 57 | 57 | 0 | 0 | 0 | 3 |
| **total (dedup)** | 36 | 57 | 57 | 0 | 0 | 0 | 3 |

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
| tools | 1 | 0 | smoke |
| typeck | 1 | 0 | smoke |
| ui | 1 | 0 | smoke |
| unit | 1 | 0 | smoke |
| verify | 1 | 0 | smoke |

Affected-set derivation (rule per id; rules in `tools/axtest_affected.py`):

- tool self-tests `tools/tests/memgate` <- tools: tools/memgate.py changed
- unmatched changed files: `compiler/README.md`

Smoke: seed=2547044906, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`; picks abi=`abi/win64_float/native_abi_calls.test`, build_native=`build_native/stress_4096_jumps.ax`, conformance=`conformance/p5/0114_prog_a_hello.ax`, diff=`diff/opt/const_fold.ax`, driver=`driver/help.test`, encode=`encode/atomics/encode_atomics.ax`, examples=`examples/grep.test`, ffi=`ffi/win64_abi_oracle/win64_layout_offsetof.test`, fmt=`fmt/if_comptime/if_comptime.test`, fuzz=`fuzz/qa_seed_test.ax`, hir=`hir/types.ax`, inspect=`inspect/async_layout.test`, lex=`lex/L02_tuple_index.ax`, link=`link/objdump_validate.test`, link2=`link2/multi_mod_pkg`, lir=`lir/neg.test`, mc=`mc/regalloc/fixed_regs_o2.ax`, mir=`mir/build/bitnot.ax`, modules=`modules/std_root.test`, obj=`obj/determinism/string_symbols.test`, opt=`opt/const_fold_run.ax`, opt2=`opt2/qa_boundary_sroa_inline_seam.ax`, parse=`parse/async/async_fn_and_await.ax`, perf=`perf/loop.ax`, programs=`programs/expr_interp.ax`, resolve=`resolve/simple.ax`, run=`run/numeric/qa_div_zero.ax`, selfhost=`selfhost/intrinsics/qa_intrinsic_seams.ax`, std=`std/core/qa_primitives.ax`, tools=`tools/build_axiomc_fallback/stage1_failure_is_not_a_seed_failure.test`, typeck=`typeck/int128/int128_lex_overflow_neg.ax`, ui=`ui/typeck/type_unknown.ax`, unit=`unit/kernel/hash_vectors_current.test`, verify=`verify/drop/cond_drop_flag_ok.test`

Cache: CACHED 3, miss 1, uncacheable 12, stored 1, dep_source exact, verification sample seed=824931726 n=20 of 23 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T781\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
Tool self-tests: `tools/tests/memgate` PASS (SELFTEST 54 tests, 0 failures, 0 errors, 5.0 s)
archcheck: clean (exit 0) archcheck: 279 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 82 s
memgate: FAIL (exit 1, 9.7 s, milestone M0)

### memgate (`tools/memgate.py`, corpus small, milestone M0)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.25 (+0.0 %) | - | 11.5 (+0.0 %) | - | PASS |
| b1_hello_O1 | 0.25 (+0.0 %) | - | 11.7 (+0.0 %) | - | PASS |
| b2_json_fmt_O1 | 45.49 (+5.0 %) | - | 72.3 (+0.0 %) | - | FAIL |
| b3_intrinsic_ops_O1 | 380.59 (+0.0 %) | - | 438.5 (+0.0 %) | - | PASS |
| b4_gen_large_O1 | 50.84 (+0.0 %) | - | 92.3 (+0.0 %) | - | PASS |

- MEMGATE FAIL b2_json_fmt_O1: arenas_bytes 47703725 > baseline 45432073 x 1.02 (+5.00 %)
MEMGATE FAIL (5 workload(s): b2_json_fmt_O1)

axtest: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

TASKGATE T781 exit=1 (memgate FAIL: b2_json_fmt_O1)
