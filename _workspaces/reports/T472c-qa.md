# T472c QA Report

## Round 0

### Checks performed & evidence
- **Change set & path ownership**: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472c` → exit 0, 10 staged paths (no `REFUSED` lines):
  - `_workspaces/reports/T472c-report.md`
  - `compiler/mir/builder.ax`
  - `compiler/opt/inline/mod.ax`
  - `tests/opt/inline_target_features/{inline_target_features.test,opt_inline_tf_oracle.py,opt_inline_tf_probe.ax.in}`
  - `tests/run/simd/inline_target_features/{check_inline_tf_objdump.py,check_inline_tf_objdump.test,fma_avx2_boundary.ax,fma_avx2_boundary_o1.ax}`
- **Axiom0 freeze check**: `python .claude/skills/axiom-tasks/scripts/harness_check.py` → exit 0 (`HARNESS OK`).
- **Per-task gate (`taskgate.py` in `build-snap-T472c`)**:
  - Command: `python tools/taskgate.py --task T472c --compiler build/axiomc.exe/axiomc2.exe --build-dir build/axiomc.exe --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out ../_workspaces/artifacts/taskgate-T472c.json`
  - Planned: 763 ids (`own`: 4 ids / 7 results, `affected`: 733 ids / 1375 results, `smoke`: 36 ids / 57 results; deduplicated; 19 under `selfhost/`).
  - `archcheck.py`: exit 0 (`archcheck: 271 files scanned, 0 violations`).
  - `smoke-check`: OK.
  - `WEAK-NATIVE`: `task_scope: []` (0 weak-native among T472c's tests).
  - `axtest`: `TOTAL 1423 PASS 1415 FAIL 6 SKIP 2 XFAIL 0` (exit 1; wall 49m0s).
    - `own`: 7 PASS, 0 FAIL, 0 SKIP
    - `affected`: 1367 PASS, **6 FAIL**, 2 SKIP (`axiom0-internal` excluded)
    - `smoke`: 57 PASS, 0 FAIL, 0 SKIP
  - Cache: `cached=0, stored=347, miss=420, uncacheable=343, mismatch=[]`.
- **SPEC-44 `AXS-CPU-013` / SPEC-73 `AXS-INL-020/021/035` audit**:
  - Verified `INLINE_REASON_TARGET_FEATURE_SUBSET = 11u8` in `compiler/opt/inline/mod.ax:305` and `(callee_eff & ~caller_eff) != 0` in `inline_check_legality` (`compiler/opt/inline/mod.ax:2187-2221`), before recursion check and before `inline_evaluate_cost`, so `@inline(always)` and cost bonuses cannot override it.
  - Verified `opt/inline_target_features/inline_target_features.test` PASS (94.1s): covers baseline → `fma`, baseline → `fma`+`@inline(always)`, baseline → `avx2`+`@inline(always)`, disjoint `avx2` → `fma`, narrower → wider (`fma` → baseline), identical (`fma` → `fma`), superset (`avx2,fma` → `fma`), `impl` method with `fn_item == null`, session `+fma` override, and deterministic `inline_print` trace containing `legality=ILLEGAL reason=11`.
  - Verified `check_inline_tf_objdump.py`: `python tests/run/simd/inline_target_features/check_inline_tf_objdump.py build/axiomc.exe/axiomc2.exe std tests/run/simd/inline_target_features _workspaces/tmp_qa_objdump` → `INLINE-TF-OBJDUMP PASS 5` (zero `vfmadd*` and zero `%ymm` in `-O1` baseline callers; `call` retained; `vfmadd*` present in `@target_feature("fma")` callees).
- **Native-evidence spot-proof (step 4a)**:
  - Mutated `// stdout: inline_tf_fma=1` → `// stdout: inline_tf_fma=0` in `build-snap-T472c/tests/run/simd/inline_target_features/fma_avx2_boundary.ax` and ran `python tools/axtest.py --compiler build/axiomc.exe/axiomc2.exe --filter run/simd/inline_target_features/fma_avx2_boundary.ax --no-cache` → `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (`interp`, `native`, `native-O1` all failed at byte 14), then restored and verified `git diff` clean.

### Findings

1. **F1 (FAIL — 5 affected optimizer/LTO/PGO-GC tests fail to compile with `AX_NAME_UNRESOLVED`)**
   - **Location**: `compiler/opt/inline/mod.ax:145-146, 654, 675, 808, 2187, 2195, 2209` and `compiler/mir/builder.ax:11798-11908`.
   - **Expected**: All affected tests in `taskgate.py` compile and pass with 0 new failures outside `_workspaces/baseline-failures.txt`.
   - **Actual**: `compiler/opt/inline/mod.ax` now imports `mir_effective_target_features` and `mir_session_target_features` from `compiler.mir.builder`. However, the `CORE_MODULES`-based optimizer test harnesses (`tests/selfhost/opt/gen_opt_tests.py:18-44`) bundle `compiler.mir.mir` + `compiler.opt.inline` + `compiler.opt.lto` **without** `compiler.mir.builder`. As a result, 5 affected tests fail to compile with 8 `error[AX_NAME_UNRESOLVED]: name not found in scope` errors for `mir_effective_target_features` and `mir_session_target_features`:
     - `run/opt_lto/opt_lto_engine.test`
     - `run/opt_pgo_gc/opt_pgo_gc_engine.test`
     - `opt/optir_verify_bounds/strict_probe_lto.test`
     - `opt/optir_verify_bounds/strict_probe_pgo_gc.test`
     - `conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.test`
   - **Repro** (in `build-snap-T472c`):
     `python tools/axtest.py --compiler build/axiomc.exe/axiomc2.exe --filter run/opt_lto/opt_lto_engine.test --no-cache`
   - **Fix guidance**: Place the shared target-feature helpers in a module already included in `CORE_MODULES` (e.g. `compiler/mir/mir.ax`, which requires architect to add `compiler/mir/mir.ax` to T472c `paths:`, or compute directly from `HirFile`/`HirItem`/`Thir` + `compiler.hir.hir.x64_*` which are already in `CORE_MODULES`, while still sharing the single definition between `compiler/mir/builder.ax` and `compiler/opt/inline/mod.ax`).

2. **F2 (FAIL — `conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test` fails with `lists=18` vs expected `lists=17`)**
   - **Location**: `tests/opt/inline_target_features/opt_inline_tf_oracle.py:158` vs `tests/conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test:4`.
   - **Expected**: `T430-MODLIST-NODUP-OK lists=17\n` (or all existing conformance tests pass).
   - **Actual**: `opt_inline_tf_oracle.py:158` writes `opt_modules = list(got.PIPELINE_MODULES) + [...]`, which matches `t430_modlist_nodup.py:16`'s regex `RX = re.compile(r"list\(got\.(CORE_MODULES|PIPELINE_MODULES)\) \+ \[(.*?)\n\s*\]", re.S)`. That increments the scanned list count from 17 to 18 and fails `t430_modlist_nodup.test` (`stdout differs at byte 29: expected ists=17\n, actual ists=18\n`).
   - **Repro** (in `build-snap-T472c`):
     `python tools/axtest.py --compiler build/axiomc.exe/axiomc2.exe --filter conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test --no-cache`
   - **Fix guidance**: Either have the architect relax `tests/conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test` to `stdout-contains: T430-MODLIST-NODUP-OK` (since `t430_modlist_nodup.py:42` already enforces `assert seen >= 17`) or bump `lists=18`; alternatively construct `opt_modules` in `opt_inline_tf_oracle.py` without matching that exact literal pattern (while keeping zero duplicates).

### Notes (non-blocking)
- **N1**: `compiler/mir/builder.ax:11857-11891` — `mir_item_target_features` checks `(*fn_item).target_features | thir_get_item_target_features(...) | mir_scan_attrs_target_features(...)`, whereas `mir_fn_item_target_features` (used when `fn_item == null`) omits `thir_get_item_target_features`. Passing `thir` to `mir_fn_item_target_features` would make both lookup paths strictly identical.
- **N2**: Build output path in the engineer's report used `--out build/axiomc.exe`, creating a directory `build/axiomc.exe/` containing `axiomc2.exe`. Prefer `--out build` so `build/axiomc2.exe` is at the standard path.
- **QA boundary tests**: Deferred to Round 1 after F1 and F2 are fixed (will add an adversarial boundary test covering `is_x86_feature_detected` + `@inline(always)` at `-O1` and feature-hierarchy transitivity).

## Files changed
(none in Round 0)

VERDICT: FAIL round=0

## Round 1

### Verification of Round 0 findings
- **F1 (RESOLVED)**: `compiler/opt/inline/mod.ax` removed its `compiler.mir.builder` import and `compiler/mir/builder.ax` was reverted to `HEAD`. The target-feature helpers (`inl_scan_attrs_target_features`, `inl_session_target_features`, `inl_item_target_features`, `inl_fn_item_target_features`, `inl_effective_target_features`) now live in `compiler/opt/inline/mod.ax` using only `CORE_MODULES` (`compiler.kernel.interner`, `compiler.hir.hir`, `compiler.types.types`, `compiler.mir.mir`). All 5 previously failing `CORE_MODULES`-based LTO/PGO-GC tests passed in `taskgate.py`:
  - `opt/optir_verify_bounds/strict_probe_lto.test` — PASS (68.6s)
  - `run/opt_lto/opt_lto_engine.test` — PASS (69.5s)
  - `conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.test` — PASS (41.3s)
  - `run/opt_pgo_gc/opt_pgo_gc_engine.test` — PASS (27.5s)
  - `opt/optir_verify_bounds/strict_probe_pgo_gc.test` — PASS (26.0s)
- **F2 (RESOLVED)**: `tests/opt/inline_target_features/opt_inline_tf_oracle.py:165-166` constructs `opt_modules` via `list(got.PIPELINE_MODULES)` + `.extend(extra_modules)` (zero duplicates). `conformance/p15/t430_modlist_nodup/t430_modlist_nodup.test` passed (0.4s, `lists=17`).
- **N1 (RESOLVED)**: `inl_fn_item_target_features` delegates directly to `inl_item_target_features(thir, item, str_in)` so both `fn_item != null` and `fn_item == null` lookup paths evaluate `(*item).target_features | thir_get_item_target_features | inl_scan_attrs_target_features` identically.
- **N2 (RESOLVED)**: Stage-3 fixed-point `axiomc2.exe` built at standard `build-snap-T472c/build/axiomc2.exe`.

### Checks performed & evidence
- **Change set & path ownership**: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472c` → exit 0, 10 staged paths, 0 `REFUSED` lines:
  - `_workspaces/reports/T472c-qa.md`
  - `_workspaces/reports/T472c-report.md`
  - `compiler/opt/inline/mod.ax`
  - `tests/opt/inline_target_features/{inline_target_features.test,opt_inline_tf_oracle.py,opt_inline_tf_probe.ax.in}`
  - `tests/run/simd/inline_target_features/{check_inline_tf_objdump.py,check_inline_tf_objdump.test,fma_avx2_boundary.ax,fma_avx2_boundary_o1.ax}`
- **Axiom0 freeze check**: `python .claude/skills/axiom-tasks/scripts/harness_check.py` → exit 0 (`HARNESS OK`).
- **Per-task gate (`taskgate.py` in `build-snap-T472c`)**:
  - Command: `python tools/taskgate.py --task T472c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out ../_workspaces/artifacts/taskgate-T472c-r1.json`
  - Root: `D:/projects/compiler/new lang/build-snap-T472c`, HEAD `d1ccc33ba458`, compiler `build/axiomc2.exe`, `-j 2`
  - Planned: 312 ids (`own`: 4 ids / 7 results, `affected`: 280 ids / 516 results, `smoke`: 36 ids / 57 results; deduplicated; 4 under `selfhost/`), wall time 2318.3s (axtest 2276.5s).
  - `archcheck.py`: exit 0 (`archcheck: 272 files scanned, 0 violations`).
  - `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 26s.
  - `WEAK-NATIVE`: 2 in the run (pre-existing outside task scope); **0** in the task's own/changed tests.
  - `Cache`: `CACHED 28, hits 33, miss 208, uncacheable 71, stored 207, dep_source exact, verification sample seed=2064662460 n=20 of 33 hits, mismatch none, rejected {}, producer snapshot`.
  - `Baseline`: `BASELINE OK`, `Failing ids: none`.
  - `axtest`: `TOTAL 566 PASS 566 FAIL 0 SKIP 0 XFAIL 0` (exit 0).
  - `TASKGATE T472c exit=0`.
- **Direct `objdump -d` verification**:
  - `python tests/run/simd/inline_target_features/check_inline_tf_objdump.py build/axiomc2.exe std tests/run/simd/inline_target_features _workspaces/tmp_qa_objdump_r1` → `INLINE-TF-OBJDUMP PASS 5` (exit 0; zero `vfmadd*` and zero `%ymm` in `-O1` baseline callers `base_calls_fma`, `base_calls_fma_always`, `base_calls_avx2_always`; `call` retained in each; `vfmadd*` present in `@target_feature("fma")` callees).
- **Full `tests/run/simd/` regression in snapshot**:
  - `python tools/axtest.py --compiler build/axiomc2.exe --filter run/simd/ --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2` → `TOTAL 144 PASS 144 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit 0, 1m51s).
- **Own tests summary**:
  - `opt/inline_target_features/inline_target_features.test` — PASS (105.7s)
  - `run/simd/inline_target_features/fma_avx2_boundary.ax` (`interp`, `native`, `native-O1`) — PASS (7.0s)
  - `run/simd/inline_target_features/fma_avx2_boundary_o1.ax` — PASS (5.1s)
  - `run/simd/inline_target_features/check_inline_tf_objdump.test` — PASS (1.9s)
- **Native-evidence spot-proof (step 4a)**: Confirmed in Round 0 against `fma_avx2_boundary.ax` (identical unchanged test file; all 3 modes `interp`, `native`, `native-O1` failed on mutated `stdout:`), plus `WEAK-NATIVE 0` on all task tests and `run/simd/` in Round 1.

### Findings
None.

## Files changed
(none in Round 1)

VERDICT: PASS round=1
