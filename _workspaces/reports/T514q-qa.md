# T514q QA Gate Report

## Round 0

### Summary
Independent QA gate of **T514q** (P0 CI fix: update 5 existing tests violating `SPEC-11 AXS-CAP-011` and skip `--profile freestanding` tests in `tests/link/dll/gnu_ld_run_oracle.py`), executed strictly inside snapshot `build-snap-T514q/` (HEAD `e6a4bdf464a1` + T514q's 7 changed test/oracle files and report; `build/axiomc2.exe` built at HEAD with zero compiler/stdlib edits).

All T514q changes are clean, surgical, preserve every original assertion, stdout checksum, and optimizer/conformance coverage, and pass in all modes (`interp`, `native`, `native-O1`, `WEAK-NATIVE 0`). The single `taskgate` failure (`link/dll/gnu_ld_run.test`, 1/1359) and the single `ci_hosted.py --check` problem (`tests/ci-hosted.list` timing budget) are independently verified as pre-existing at HEAD `e6a4bdf` outside T514q's `paths:`.

### Policy & Diff Audit
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514q` (from repo root): exit 0; stages exactly 8 files (`_workspaces/reports/T514q-report.md` + the 7 files in `paths:`), 0 `REFUSED` lines, 0 compiler/stdlib edits, 0 generated selfhost bundles listed.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `git diff` audit of all 7 modified files in `build-snap-T514q/`:
  1. `tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax`: adds `assert(mv.get([0usize, 0usize]) == 99)` immediately after `mv.set([0usize, 0usize], 99)` and moves `assert(mbuf[0] == 99)` immediately after `mv`'s last use (`mv.init_strided(...)`). All original assertions and `stdout:` preserved.
  2. `tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`: checks `txmv.write(0x41u8)` via `unsafe { assert(*(txmv.as_mut_ptr() as *const u8) == 0x41u8); }` before `txmv`'s last use, then writes `bank.tx_byte.val = 0x42u8;` and verifies via a fresh `mut_view(bank.tx_byte).as_mut_ptr()`. All original assertions and `stdout:` preserved.
  3. `tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax`: copies `let tup0 = tup.0;` immediately after `(tup.1)();` and uses `tup0` for `print_int(tup0)` and the final check so `tup` (closure capturing `mut_view(cx)`) ends its live range before `print_int(cx)`. Exact `stdout:` and all runtime assertions preserved.
  4. `tests/run/opt_bce/qa_round1_soundness_regressions.ax`, `tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax`, `tests/run/opt_bce/opt_bce_oracle.py`: replaces safe `mut_view(a)`/`mut_view(b)` in `bug_r2_f2_agg_clobber_loop` / `bug_loops_agg_clobber` with `unsafe` raw-pointer indirection (`address_of_mut(a)`/`address_of_mut(b)` -> `unsafe { mut_view(*raw) }`), matching `bug_loops_agg_clobber_raw` and preserving the exact loop aggregate-clobber aliasing soundness test and return values/checksums.
  5. `tests/link/dll/gnu_ld_run_oracle.py`: skips `tests/run/` entries whose `t.flags` contain `--profile=freestanding` or `["--profile", "freestanding"]`. Verified against `axtest.discover(tests/run)`: skips exactly the 2 freestanding tests (`simd/fma_fallback/freestanding_f64x2.ax`, `simd/fma_fallback/freestanding_no_float_import.ax`) and leaves 0 other freestanding tests unmatched.

### Taskgate Run (inside `build-snap-T514q/`)
Command:
`python tools/taskgate.py --task T514q --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out ../_workspaces/artifacts/taskgate-T514q.json`

### taskgate T514q (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T514q`, HEAD `e6a4bdf464a1`, compiler `D:/projects/compiler/new lang/build-snap-T514q/build/axiomc2.exe`, `-j 2`
- change set: 8 file(s) (working tree of build-snap-T514q vs HEAD)
  - `_workspaces/reports/T514q-report.md`
  - `tests/conformance/p12/e12_3_simd_vectors/tensor_and_matrix_views.ax`
  - `tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax`
  - `tests/conformance/p15/e15_3_loops_bce/scev_bce_and_range_elimination.ax`
  - `tests/link/dll/gnu_ld_run_oracle.py`
  - `tests/run/eval_order_operand_snapshot/qa_adversarial_nested_and_closures.ax`
  - `tests/run/opt_bce/opt_bce_oracle.py`
  - `tests/run/opt_bce/qa_round1_soundness_regressions.ax`
- planned: 56 ids (own 5, affected 21, smoke 35; deduplicated), 1 under selfhost/; ETA <= 4m00s at -j 2
- wall time: 382.8 s (axtest 364.3 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 5 | 13 | 13 | 0 | 0 | 0 | 0 |
| affected | 21 | 48 | 47 | 1 | 0 | 0 | 0 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 56 | 104 | 103 | 1 | 0 | 0 | 0 |

Counts per group:

| group | ids | failing | parts |
|---|---|---|---|
| abi | 1 | 0 | smoke |
| build_native | 1 | 0 | smoke |
| conformance | 5 | 0 | affected, own, smoke |
| diff | 2 | 0 | smoke |
| driver | 1 | 0 | smoke |
| encode | 1 | 0 | smoke |
| examples | 1 | 0 | smoke |
| ffi | 1 | 0 | smoke |
| fuzz | 1 | 0 | smoke |
| hir | 1 | 0 | smoke |
| inspect | 1 | 0 | smoke |
| lex | 1 | 0 | smoke |
| link | 6 | 1 | affected, smoke |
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
| run | 14 | 0 | affected, own, smoke |
| selfhost | 1 | 0 | smoke |
| std | 1 | 0 | smoke |
| tools | 1 | 0 | smoke |
| typeck | 1 | 0 | smoke |
| ui | 1 | 0 | smoke |
| unit | 1 | 0 | smoke |
| verify | 1 | 0 | smoke |

- Cache: `CACHED 0, miss 19, uncacheable 20, stored 19, dep_source exact, verification sample seed=1913946495 n=17 of 17 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`
- `archcheck: clean (exit 0) archcheck: 271 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 26 s`
- `axtest`: `TOTAL 104 PASS 103 FAIL 1 SKIP 0 XFAIL 0` (exit 1; only failing id: `link/dll/gnu_ld_run.test`)

### Additional Targeted Verification & Triage (inside `build-snap-T514q/`)
1. **All 5 modified `.ax` tests (`--no-cache`, all modes)**:
   `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --filter tensor_and_matrix_views.ax --filter mmio_wrappers_and_bitfields.ax --filter qa_adversarial_nested_and_closures.ax --filter qa_round1_soundness_regressions.ax --filter scev_bce_and_range_elimination.ax`
   -> `TOTAL 18 PASS 18 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit 0).
2. **`e15_3_loops_bce_oracle.test` (`--no-cache`)**:
   `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter e15_3_loops_bce_oracle.test -j 2`
   -> `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (exit 0).
   (And `run/opt_bce/opt_bce_engine.test` passed in `taskgate` above in 341.2 s.)
3. **Native-evidence spot-proof (step 4a)**:
   Temporarily mutated `tests/conformance/p13/e13_2_volatile_mmio_layout/mmio_wrappers_and_bitfields.ax` in the snapshot (`0x42u8` -> `0x43u8`) and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter mmio_wrappers_and_bitfields.ax`:
   -> `FAIL` across all 3 legs (`[interp]`, `[native]`, `[native-O1]`, exit code 101 `panic: assertion failed`, `TOTAL 3 PASS 0 FAIL 3`), then restored byte-for-byte.
4. **HEAD triage of `link/dll/gnu_ld_run.test` (1/1359 failure)**:
   - `gnu_ld_run_oracle.py` passed 1358/1359 tests, skipped both `--profile freestanding` tests cleanly, and reported 0 `AX_CAP_CONFLICT_*` and 0 `undefined reference to 'main'` failures.
   - The sole failure is `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (`AX_CAP_OUTLIVES_OWNER` at lines 62:14 and 73:14).
   - Verified `git diff HEAD -- tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` is empty and `./build/axiomc2.exe build tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` reproduces the identical `AX_CAP_OUTLIVES_OWNER` error at HEAD `e6a4bdf` (pre-existing, outside T514q `paths:`).
5. **HEAD triage of `python tools/ci_hosted.py --check`**:
   - Exited 1 solely due to pre-existing `tests/ci-hosted.list` timing budget problem: `CI-HOSTED PROBLEM id opt/optir_verify_bounds/strict_probe_static_summary.test was recorded at 132 s (> 120 s)` (outside T514q `paths:`).

### Findings
None against T514q.

### Follow-ups (pre-existing at HEAD, for axiom-architect)
- `tests/run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax:62:14,73:14` fails at HEAD `e6a4bdf` with `AX_CAP_OUTLIVES_OWNER`, causing `link/dll/gnu_ld_run.test` to report 1/1359 failure.
- `tests/ci-hosted.list` still includes `opt/optir_verify_bounds/strict_probe_static_summary.test` (recorded at 132 s > 120 s), causing `python tools/ci_hosted.py --check` to exit 1.

### Files changed
(none)

VERDICT: PASS round=0
