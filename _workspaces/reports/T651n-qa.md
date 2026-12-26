# T651n QA report

## Round 0

### Scope & change-set check
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T651n`: 0 `REFUSED` lines. Stages `_workspaces/reports/T651n-report.md`, `_workspaces/reports/T651n-qa.md`, 5 compiler files (`compiler/driver/pipeline.ax`, `compiler/driver/target_linux.ax`, `compiler/lir/builder.ax`, `compiler/mir/builder.ax`, `compiler/target/x64/frame.ax`), 6 tests under `tests/run/runtime_names/` (5 from impl + 1 QA seam test), and 4 tests under `tests/run/simd_lane_panic/`.
- `harness_check.py`: timed out on `harness_check.py:335` (`os.walk(ROOT)` scanning `_workspaces/artifacts/axtest-cache`, confirmed via `faulthandler`); verified directly via `git status --porcelain bootstrap/axiom0 docs/` (clean, 0 changes) and `taskctl.py changes T651n` (0 `REFUSED`).
- Snapshot `build-snap-T651n/` built on HEAD `a9204ab` + T651n with `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == cdfb921828737e30e5f2b33a193528a3d8063347972503a9179b8b9dd92bc033`) and `STAGE0-GUARD OK`. After adding `tests/run/runtime_names/qa_unwind_and_simd_seam.ax`, refreshed snapshot via `taskctl.py snapshot T651n` (47 bundle generators, 163 files regenerated cleanly).

### Acceptance criteria verification
1. **`tests/run/runtime_names`** (`ax_main.ax`, `axiom_panic.ax`, `host_print.ax`, `runtime_misc.ax`, `static_reserved.ax`, plus QA seam test `qa_unwind_and_simd_seam.ax`):
   - Verified in `build-snap-T651n` via `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --filter run/runtime_names --filter run/simd_lane_panic`: `TOTAL 30 PASS 30 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (covers `interp`, `native`, `native-O1`, exact stdout & exit code).
   - Verified Windows runtime symbol set against `compiler/link/import.ax`, `compiler/link/linker.ax`, and `compiler/driver/pipeline.ax`: all hosted runtime symbols (`axiom_panic`, `ax_main`, `axiom_start`, `__ax_host_print`, `__ax_host_print_int`, `__ax_panic_hook`, `__ax_panic_hook_set`, `__ax_main_guard`, `__C_specific_handler`, `_tls_index`, `_tls_used`, `_tls_start`, `_tls_end`, `__xl_a`, and all 10 `__ax_unwind_*` symbols) are handled in `tx_reserved_name`, while bodyless `extern` declarations and optional DLL extension hooks (`_DllMainCRTStartup`, `__ax_resolve_module_bindings`, `__ax_dll_entry_*`) are preserved.
   - Verified `--target x86_64-linux` in WSL (`wsl.exe -d Ubuntu-26.04 --exec <path>`):
     - `ax_main`: `ok 3` + `panic: index out of bounds`, exit `101`
     - `axiom_panic`: `hi 5` + `panic: index out of bounds`, exit `101`
     - `host_print`: `hi 41 43` + `panic: index out of bounds`, exit `101`
     - `runtime_misc`: `sum 258` + `panic: index out of bounds`, exit `101`
     - `static_reserved`: `statics 48` + `panic: index out of bounds`, exit `101`
   - Verified all 4 `_workspaces/parked/arch-findings-1225/*.ax` repros on Windows:
     - `panicname.ax`: `interp` and `native` both print `panic: index out of bounds`, exit `101`.
     - `mainname.ax`: `interp` and `native` both exit `3`.
     - `name_host_print.ax`: `interp` and `native` both print `hi 41` + `panic: index out of bounds`, exit `101`.
     - `simd.ax`: `interp` and `native` (default abort) print `panic: index out of bounds`, exit `101`; `native --panic unwind` prints `caught err`, exit `0`.

2. **`tests/run/simd_lane_panic`** (`extract_abort.ax`, `insert_abort.ax`, `extract_unwind.ax`, `insert_unwind.ax`):
   - All 4 pass in `interp`, `native`, and `native-O1` (`TOTAL 30 PASS 30 FAIL 0` combined with `runtime_names`).
   - `extract_abort` and `insert_abort` pass under `--target x86_64-linux` in WSL (`panic: index out of bounds`, exit `101`).
   - Verified no `ExitProcess(101)` fallback remains in `compiler/target/x64/frame.ax` (only comments remain; both unreachable traps use `x64_ud2`), and the `ExitProcess` -> `__ax_linux_exit$rt` rewrite is removed from `compiler/driver/target_linux.ax`.

3. **Native-evidence mutation spot-proof** (in `build-snap-T651n/` only, restored immediately):
   - Mutated `tests/run/runtime_names/host_print.ax` (`stdout: hi 41 43\n` -> `stdout: hi 41 999\n`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter run/runtime_names/host_print.ax`:
     - Mutated: `FAIL` on `interp`, `native`, `native-O1` (`TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0`, exit `1`).
     - Restored: `PASS` on all 3 legs (`TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0`, exit `0`).

4. **Full `taskgate.py` in `build-snap-T651n/`**:
   Command:
   `python tools/taskgate.py --task T651n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --json-out _workspaces/artifacts/taskgate-T651n.json`

   - Planned: 756 ids (own 9, affected 727, smoke 38; deduplicated), 29 under `selfhost/` (13 deferred to periodic full run)
   - Smoke: `seed=513934012`
   - Cache: `CACHED 0, miss 296, uncacheable 460, stored 271, dep_source exact, mismatch none`
   - `WEAK-NATIVE: 19 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 118 s`
   - `memgate: PASS (exit 0, 10.4 s, milestone M2)`

   | workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
   |---|---|---|---|---|---|
   | b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
   | b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
   | b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
   | b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.1 (-1.5 %) | rss_mb<=128 | PASS |
   | b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

   - `axtest: TOTAL 1303 PASS 1289 FAIL 0 SKIP 14 XFAIL 0 (exit 0)`
   - `TASKGATE T651n exit=0`

### Findings
None.

### Follow-ups
- `harness_check.py` line 335 (`os.walk(ROOT)`) does not prune `_workspaces/artifacts/axtest-cache`, which causes `harness_check.py` to time out in the main working tree when the cache is populated (runs in ~1 s inside a clean snapshot without `axtest-cache`).
- As noted in the implementation report, `x86_64-linux` does not yet support `--panic unwind` (`AX_TARGET_UNSUPPORTED_OP`), so `extract_unwind.ax`, `insert_unwind.ax`, and `qa_unwind_and_simd_seam.ax` are verified on Windows and interp only until Linux unwinding is implemented.

## Files changed
- tests/run/runtime_names/qa_unwind_and_simd_seam.ax

VERDICT: PASS round=0
