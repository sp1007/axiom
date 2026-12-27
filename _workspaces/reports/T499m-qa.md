# T499m QA

## Round 0

Gate run inside the isolated snapshot `build-snap-T499m/` (HEAD `bb0a5f64` + T499m's 9 changed files, bundles regenerated cleanly; never touched the main working tree where `T558c` and `T558r` are active).

### 1. Task change check (`taskctl.py changes T499m`)

Ran `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499m` from repo root:
- Exit 0, **0 `REFUSED` lines**.
- All 9 staged paths match `paths:`/`locks:`/`_workspaces/reports/T499m-report.md`:
  - `_workspaces/reports/T499m-report.md`
  - `compiler/README.md`
  - `compiler/driver/pipeline.ax`
  - `compiler/driver/stages/build.ax`
  - `compiler/driver/stages/frontend.ax`
  - `compiler/driver/stages/inspect.ax`
  - `compiler/driver/stages/objemit.ax`
  - `tools/affected_map.txt`
  - `tools/archcheck_rules.txt`

### 2. Verbatim move check & line counts

Independently compared `HEAD:compiler/driver/pipeline.ax` against the split `compiler/driver/pipeline.ax` + `compiler/driver/stages/{frontend,inspect,objemit,build}.ax` (ignoring blank lines, comments, `use`/`pub use`, `@intrinsic`, and normalizing added leading `pub ` on declarations):
- `orig` (`HEAD:compiler/driver/pipeline.ax`): `15,693` lines
- New entry (`compiler/driver/pipeline.ax`): `2,080` lines
- `compiler/driver/stages/frontend.ax`: `3,727` lines
- `compiler/driver/stages/inspect.ax`: `786` lines
- `compiler/driver/stages/objemit.ax`: `4,966` lines
- `compiler/driver/stages/build.ax`: `4,640` lines
- Total new lines: `16,199` (all files well below ~6k lines; largest is `objemit.ax` at 4,966 lines).
- **Exact body-line diff:**
  - Orig-only lines: `9` — all 9 are `unsafe fn ...` declarations that gained `pub ` (`pub unsafe fn ...`: `ptr_from_mut`, `mem_sample_at`, `pipe_hir_item_ptr_at`, `pipe_arena_at`, `pipe_ax_type_ptr_at`, `pipe_mir_body_ptr_at`, `pipe_u32_at`, `pipe_obj_symbol_at`, `pipe_usize_at`).
  - New-only lines: `13` — the same 9 `pub unsafe fn ...` declarations plus the 4 `module compiler.driver.stages.{frontend,inspect,objemit,build}` headers.
  - **Zero logic changes, zero diagnostic code/message changes, zero renames.**

### 3. Docs, layer rules, affected map & harness

- `git -C build-snap-T499m diff compiler/README.md tools/archcheck_rules.txt tools/affected_map.txt`:
  - `compiler/README.md`: adds 4 module map rows for `compiler/driver/stages/{build,frontend,inspect,objemit}.ax` in layer `driver`.
  - `tools/archcheck_rules.txt`: adds T499m comment confirming `compiler/driver/stages/` remains in the `driver` layer.
  - `tools/affected_map.txt`: adds T499m comment confirming `compiler/driver/stages/` inherits the `compiler/driver` row.
- `python build-snap-T499m/tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations` (exit 0).
- `python build-snap-T499m/tools/axtest_affected.py --check-map`: `MAP-CHECK OK` (exit 0).
- `python build-snap-T499m/.claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; only the pre-existing optional `guard.py` hook warning).

### 4. Fixed-point Stage-2 == Stage-3 verification

Verified SHA-256 of the built compilers in `build-snap-T499m/build/`:
- `axiomc2.exe`:    `C5C4ADFF789161A2E09ABACC791D16A59062A23001A94A37A73CAEB3C1C3C920` (9,760,256 bytes)
- `axiomc2_O1.exe`: `C5C4ADFF789161A2E09ABACC791D16A59062A23001A94A37A73CAEB3C1C3C920` (9,760,256 bytes)
- `axiomc3_O1.exe`: `C5C4ADFF789161A2E09ABACC791D16A59062A23001A94A37A73CAEB3C1C3C920` (9,760,256 bytes)
- `axiomc3.exe`:    `C5C4ADFF789161A2E09ABACC791D16A59062A23001A94A37A73CAEB3C1C3C920` (9,760,256 bytes)

`FIXED-POINT (O1) OK`: Stage-2 == Stage-3 byte-identical.

### 5. Full-corpus refactor equivalence (`tools/refactor_equiv.py`)

Verified exact cached HEAD binary from `.inputs.json` hashes:
- `axiomc2_O1_0d1b15f545219765.exe` (9,760,256 bytes): `pipe=9895de128e9cee21` (exact `HEAD:compiler/driver/pipeline.ax`), `opts=72b9e93f296f62c8` (exact `HEAD:compiler/driver/opts.ax`), `opt=f24be9fe2934de06` (exact `HEAD:compiler/opt/mod.ax`), `isel=64aec522eee195ea` (exact `HEAD:compiler/target/x64/isel.ax`).

Ran inside `build-snap-T499m/`:
```
python tools/refactor_equiv.py --before "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache\axiomc2_O1_0d1b15f545219765.exe" --after build/axiomc2.exe --root . --jobs 2
```
- Result: 1,816/1,817 matched directly; 1/1,817 reported `DIFF tests/run/async/oracle_determinism/ret_tuple_then_pass.ax [mir]: line 189: let _0: type#37; vs let _0: type#69;` (exit 1, 391.5s).
- **Independent nondeterminism check** (10 runs of `before`, 10 runs of `after` with `inspect --emit=mir --std-root std tests/run/async/oracle_determinism/ret_tuple_then_pass.ax`):
  - `BEFORE raw shas`: `['41c3080f3dcf', '499808f3749b', 'a0228d28b424']`, `norm shas`: `['2fae00146a69']`, `line 189`: `['    let _0: type#37;', '    let _0: type#67;', '    let _0: type#69;']`
  - `AFTER  raw shas`: `['41c3080f3dcf', '499808f3749b', 'a0228d28b424']`, `norm shas`: `['2fae00146a69']`, `line 189`: `['    let _0: type#37;', '    let _0: type#67;', '    let _0: type#69;']`
  - Normalized SHA identical across all 20 runs (`2fae00146a69`). `refactor_equiv.py`'s 4-retry baseline check happened to draw the same raw hash on all 4 retries for this one file.
- **Conclusion:** **0 real differences across all 1,817 corpus files** (MIR dumps and native executables).

### 6. Full per-task QA gate (`tools/taskgate.py`)

Ran inside `build-snap-T499m/`:
```
python tools/taskgate.py --task T499m --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T499m.json"
```

```
taskgate T499m: compiler build/axiomc2.exe
taskgate T499m: planned: 123 ids (own 0, affected 89, smoke 37; deduplicated), 6 under selfhost/; ETA <= 7m01s at -j 2
- tool self-tests `tools/tests/archcheck` <- tools: tools/archcheck_rules.txt changed
- tool self-tests `tools/tests/axtest` <- tools: test_cache_qa.py names tools/affected_map.txt
- tool self-tests `tools/tests/taskgate` <- tools: test_taskgate.py names tools/affected_map.txt
- no-op (select nothing): `_workspaces/reports/T499m-report.md`
- unmatched changed files: `compiler/README.md`
- deferred to the periodic full run (2 ids, list in JSON `affected.deferred`): `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`

Smoke: seed=322556271, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`; picks abi=`abi/win64_float/native_abi_calls.test`, build=`build/low_memory/low_memory_per_module.test`, build_native=`build_native/qa_assert_and_backedge_fixups.ax`, conformance=`conformance/p5/0114_prog_a_hello.ax`, diff=`diff/opt/const_fold.ax`, driver=`driver/no_args.test`, encode=`encode/axiom/qa_encode_reloc_and_sym.ax`, examples=`examples/grep.test`, ffi=`ffi/win64_abi_oracle/win64_layout_offsetof.test`, fmt=`fmt/if_comptime/if_comptime.test`, fuzz=`fuzz/qa_seed_test.ax`, hir=`hir/types.ax`, inspect=`inspect/async_layout.test`, lex=`lex/L02_tuple_index.ax`, link=`link/objdump_validate.test`, link2=`link2/multi_mod_pkg`, lir=`lir/neg.test`, mc=`mc/regalloc/fixed_regs_o2.ax`, mir=`mir/build/bitnot.ax`, modules=`modules/nested`, obj=`obj/determinism/string_symbols.test`, opt=`opt/qa_dce_run.ax`, opt2=`opt2/qa_boundary_sroa_inline_seam.ax`, parse=`parse/async/async_fn_and_await.ax`, perf=`perf/bench/loop.ax`, programs=`programs/word_count.ax`, resolve=`resolve/simple.ax`, run=`run/numeric/qa_div_zero.ax`, selfhost=`selfhost/kernel/hash_native_current.test`, std=`std/core/qa_driver_std_discovery.ax`, tools=`tools/build_axiomc_fallback/seed_works.test`, typeck=`typeck/int128/int128_lex_overflow_neg.ax`, ui=`ui/typeck/type_unknown.ax`, unit=`unit/kernel/hash_vectors_current.test`, verify=`verify/uninit_use.test`

Cache: CACHED 0, miss 68, uncacheable 55, stored 60, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot
WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests
Baseline (`D:\projects\compiler\new lang\build-snap-T499m\_workspaces\baseline-failures.txt`): BASELINE OK
Failing ids: none
Tool self-tests: `tools/tests/archcheck` PASS (SELFTEST 55 tests, 0 failures, 0 errors, 5.2 s); `tools/tests/axtest` PASS (SELFTEST 177 tests, 0 failures, 0 errors, 249.6 s); `tools/tests/taskgate` PASS (SELFTEST 57 tests, 0 failures, 0 errors, 142.2 s)
archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations
smoke-check (tests/smoke.list): OK; est. worst-case draw 51 s
memgate: PASS (exit 0, 9.6 s, milestone M2)

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.0 (-4.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.6 (-2.4 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

axtest: `TOTAL 208 PASS 208 FAIL 0 SKIP 0 XFAIL 0` (exit 0)

TASKGATE T499m exit=0
```

### Findings

None (0 blocking findings).

### Follow-ups (non-blocking)

- Pre-existing `type#N` numbering nondeterminism on `tests/run/async/oracle_determinism/ret_tuple_then_pass.ax` (3 identical raw SHAs in both `before` and `after`, identical normalized SHA `2fae00146a69`). Consider increasing `refactor_equiv.py`'s retry count for baseline nondet reproduction above 4, or fixing the underlying `type#N` nondeterminism separately.
- Refresh the reduced stage-1 stub list when convenient (`python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`).

## Files changed

- none (QA report only)

VERDICT: PASS round=0
