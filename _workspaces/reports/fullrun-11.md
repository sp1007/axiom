# Fullrun-11 (Tier-1 `non-selfhost` sweep)

- **HEAD**: `5461af07` (`T472c: E12.5 fix — the inliner never inlines a callee whose effective target features are not a subset of the caller's (AXS-CPU-013)`)
- **Mode**: `non-selfhost` (Tier-1 periodic sweep, 25 tasks accepted since `721aafbb`)
- **Snapshot**: `build-snap-fullrun-11/` (detached worktree at `5461af07`, removed after run)
- **Status**: **REGRESSIONS FOUND** (3 reproducible test IDs outside baseline; 1 additional perf test failed under `-j 2` load and PASSED standalone)

## Summary
- **Selfhost bundles (`gen_selfhost_bundles.py -j 2`)**: PASS (`47 generator(s), 163 file(s), 36.7s`)
- **Stage-3 compiler build (`build_axiomc.py --out build --stage 3`)**: PASS
  - `STAGE1 OK`: `axiomc1.exe` (`42183680` bytes, `sha256=31a672f34742f7d6`, `wall=179.57s`)
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == e1c880a559ba470b31b5b98d542008da8c60a58b7bc765ba0adff14e304a5a60` (`11316224` bytes)
  - `STAGE0-GUARD OK`: 6 smoke programs byte-identical
- **Tier-1 ID list (`fullrun.py non-selfhost-ids`)**: `3999` test IDs
- **`archcheck.py`**: PASS (`272 files scanned, 0 violations`)
- **`axtest.py` (`--gate --baseline _workspaces/baseline-failures.txt -j 2`, 1h59m35s)**:
  - `TOTAL 8430 PASS 8391 FAIL 6 SKIP 33 XFAIL 0`
  - `CACHED 305 HITS 203 MISS 2478 UNCACHEABLE 1318 STORED 2293 dep_source=exact`
  - `VERIFY-SAMPLE seed=2045987270 n=20 of 203 hits` (0 `CACHE-MISMATCH`)
  - `WEAK-NATIVE 128`
  - `NEW FAILURES` (4 IDs in sweep, 3 reproducible + 1 load-sensitive perf test):
    1. `conformance/stress/e003.ax` (reproducible)
    2. `run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (reproducible — fails in `[interp]`, `[native]`, `[native-O1]`)
    3. `link/dll/gnu_ld_run.test` (reproducible — cascade failure caused solely by `concurrency/disjoint/disjoint_struct_fields_and_slices.ax`)
    4. `perf/build_scaling/build_scaling.test` (transient under `-j 2` load; **PASS** on standalone `--no-cache` re-run)

## New Failures Outside `_workspaces/baseline-failures.txt`

### 1. `conformance/stress/e003.ax` (reproducible)
- **Standalone repro** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v conformance/stress/e003.ax`): FAIL
- **axtest diagnostic**:
  ```
  FAIL conformance/stress/e003.ax: missing diagnostics: ERROR AX_CAP_CONFLICT_MUT at line 9 | unexpected diagnostics: ERROR AX_VERIFY_TYPE_MISMATCH at line 9
  ```
- **Exact compiler stderr** (`.\build\axiomc2.exe check tests\conformance\stress\e003.ax`, exit 1):
  ```
  error[AX_VERIFY_TYPE_MISMATCH]: mutable borrow of immutable local in MIR
   --> tests/conformance/stress/e003.ax:9:12
    | 
  9 |     mutate(mut_view(b)); //~ ERROR AX_CAP_CONFLICT_MUT
    |            ^^^^^^^^
    | 
  1 error, 0 warnings
  ```
- **Notes & likely culprit**: `tests/conformance/stress/e003.ax:6` declares `let b = Buffer { x: 1 };` (immutable) and line 9 passes `mut_view(b)`. `git log -S "mutable borrow of immutable local" 721aafbb..5461af07` points to **`70705031`** (`T514m: E13.3 MIR fix — nested closure re-capture of an enclosing capture emits &(*_v)...`, `axiom-semantics`), or the MIR verifier / `cap.ax` ordering change introduced in the `T514*` series.

### 2. `run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (reproducible; 3 legs: `interp`, `native`, `native-O1`)
- **Standalone repro** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax`): FAIL (3/3 legs)
- **Exact compiler stderr** (`.\build\axiomc2.exe check tests\run\concurrency\disjoint\disjoint_struct_fields_and_slices.ax`, exit 1):
  ```
  error[AX_CAP_OUTLIVES_OWNER]: active view outlives its originating owner place
   --> tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax:62:14
     | 
  62 |     let r4 = par_join(
     |              ^^^^^^^^
     | 
  error[AX_CAP_OUTLIVES_OWNER]: active view outlives its originating owner place
   --> tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax:73:14
     | 
  73 |     let r5 = par_join(
     |              ^^^^^^^^
     | 
  2 errors, 0 warnings
  ```
- **Notes & likely culprit**: Lines 58–65 (`let ms0: mut_view<[i32]> = mut_view(arr); let mut s_lo = ms0[0..2]; let mut s_hi = ms0[2..4]; let r4 = par_join(|| ..., || ...);`) and lines 68–76 (`sp_lo = ms[..mid]`, `sp_hi = ms[mid..]`) now trigger `AX_CAP_OUTLIVES_OWNER` at the `par_join(...)` calls. Likely culprit is one of the `compiler/own/cap.ax` commits in the `T514*` (`axiom-semantics`) series since `721aafbb`: `70681dd8` (T514g), `70705031` (T514m), `82cbf764` (T514h), `b118c12e` (T514l), `d88d49d9` (T514n), or `5f547ef3` (T514o).

### 3. `link/dll/gnu_ld_run.test` (reproducible — cascade from #2)
- **Standalone repro** (`python tests\link\dll\gnu_ld_run_oracle.py build\axiomc2.exe build\tmp_gnu_ld .`): FAIL (exit 1)
- **Exact stderr**:
  ```
  Traceback (most recent call last):
    File "D:\projects\compiler\new lang\build-snap-fullrun-11\tests\link\dll\gnu_ld_run_oracle.py", line 577, in <module>
      sys.exit(main())
               ^^^^^^
    File "D:\projects\compiler\new lang\build-snap-fullrun-11\tests\link\dll\gnu_ld_run_oracle.py", line 570, in main
      raise ValidationError(f"{len(failures)}/{len(selected)} GNU ld cross-linked tests failed:\n  {preview}")
  ValidationError: 1/1361 GNU ld cross-linked tests failed:
    concurrency/disjoint/disjoint_struct_fields_and_slices.ax: self build failed (rc=1): error[AX_CAP_OUTLIVES_OWNER]: 
  active view outlives its originating owner place
   --> tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax:62:14
     | 
  62 |     let r4 = par_join(
     |              ^^^^^^^^
     | 
  error[AX_CAP_OUTLIVES_OWNER]: active view outlives its originating owner p
  ```
- **Notes**: 1360/1361 tests passed GNU ld cross-linking; the single failure is `concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (#2 above). Fixing #2 will clear `link/dll/gnu_ld_run.test`.

### 4. `perf/build_scaling/build_scaling.test` (transient under `-j 2` contention — PASS standalone)
- **During `-j 2` sweep**: FAIL (`exit code 1, expected 0`, 61.0s; timing/scaling threshold exceeded while running concurrently with other tests and T562 on the 4-core machine).
- **Standalone re-run** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v perf/build_scaling/build_scaling.test`): **PASS** (`TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`).
