# T651i report — Test suite, task gate and task cycle work on Ubuntu (milestone M2)

## Summary

- `tools/axtest.py` now loads `tests/windows-only.list` by default on non-Windows hosts (`--windows-only-list PATH` overrides or applies on any host). Each line is `<pattern> | <reason>` (`fnmatch` case-sensitive against `<id>` and `<id> [<mode>]`; a missing reason is a usage error, exit 2). Matching entries are reported as `SKIP (windows-only: <reason>)`, and `WINDOWS-ONLY skipped <n> (patterns <m>)` is printed immediately before the final `TOTAL` line (stderr in `--json` mode, stdout in text mode).
- `tools/taskgate.py` forwards `WINDOWS-ONLY` lines from `axtest.py` into `axtest.lines` (and already groups all `SKIP` entries by reason in its `Skipped (N):` markdown section and uses `hostenv.default_compiler_arg()`).
- `tests/windows-only.list` contains **1,075** explicit entries (each with a reason and owning task ID when known: `T651j` for threads/futex/`thread_local`, `T651k` for fibers). Real bugs and unexplained failures are **not** hidden in the list (54 unlisted failures documented below).
- `tests/README.md` documents the non-Windows host workflow and `tests/windows-only.list` format.
- `.claude/agents/axiom-qa.md` adds `### Gate on Ubuntu (T651i, ADR-0068)`: running gates on Ubuntu, `tests/windows-only.list` rule, cross-building Windows smoke programs, and keeping periodic Windows full runs for `compiler/link`, `std/sys/windows`, and PE-path tasks.
- `tools/tests/axtest/test_axtest.py` adds `OutputTests.test_windows_only_list` covering whole-id skip, mode-specific skip, `WINDOWS-ONLY skipped` line in both JSON/stderr and text/stdout modes, and exit-2 validation when a reason is missing.

## Verification

### 1. Complete non-selfhost suite on Ubuntu (WSL filesystem, `~/t651i`)

Run via `_workspaces/artifacts/T651i/suite.sh` (`32` chunks `chunk-000`..`chunk-031`, `4,660` unique test IDs, compiler `build/axiomc2` unpacked from seed, `-j 2 --exclude-requires axiom0-internal --json`). Finished `03:16:35 ALL-DONE` (`9,652` run + `57` skipped = `9,709` total results: **8,456 PASS, 1,189 FAIL (incl. 1 CRASH), 57 SKIP, 7 XFAIL**).

| Directory | Run | PASS | FAIL | SKIP | XFAIL |
|---|---:|---:|---:|---:|---:|
| `abi` | 6 | 5 | 1 | 0 | 0 |
| `build` | 6 | 4 | 2 | 0 | 0 |
| `build_native` | 12 | 8 | 4 | 1 | 0 |
| `conformance` | 1694 | 1531 | 163 | 1 | 0 |
| `diff` | 10 | 10 | 0 | 0 | 0 |
| `driver` | 44 | 39 | 5 | 1 | 0 |
| `encode` | 14 | 13 | 1 | 1 | 0 |
| `examples` | 3 | 3 | 0 | 0 | 0 |
| `ffi` | 4 | 0 | 4 | 0 | 0 |
| `fmt` | 1 | 0 | 1 | 0 | 0 |
| `fuzz` | 3 | 3 | 0 | 0 | 0 |
| `hir` | 7 | 7 | 0 | 0 | 0 |
| `inspect` | 1 | 1 | 0 | 0 | 0 |
| `lex` | 15 | 15 | 0 | 0 | 0 |
| `link` | 114 | 40 | 74 | 7 | 0 |
| `link2` | 4 | 3 | 1 | 0 | 0 |
| `lir` | 78 | 73 | 5 | 0 | 0 |
| `mc` | 36 | 34 | 2 | 11 | 0 |
| `mir` | 298 | 293 | 5 | 1 | 0 |
| `modules` | 96 | 88 | 8 | 0 | 0 |
| `obj` | 2 | 0 | 2 | 1 | 0 |
| `opt` | 90 | 87 | 3 | 0 | 0 |
| `opt2` | 13 | 12 | 1 | 0 | 0 |
| `parse` | 60 | 60 | 0 | 0 | 0 |
| `perf` | 92 | 74 | 18 | 0 | 0 |
| `programs` | 15 | 15 | 0 | 0 | 0 |
| `resolve` | 18 | 18 | 0 | 0 | 0 |
| `run` | 4993 | 4511 | 479 | 12 | 3 |
| `std` | 916 | 526 | 390 | 6 | 0 |
| `tools` | 21 | 12 | 9 | 0 | 0 |
| `typeck` | 43 | 43 | 0 | 4 | 0 |
| `ui` | 907 | 892 | 11 | 2 | 4 |
| `unit` | 1 | 1 | 0 | 9 | 0 |
| `verify` | 35 | 35 | 0 | 0 | 0 |
| **Total** | **9652** | **8456** | **1189** | **57** | **7** |

### 2. Failure classification (0 unexplained failures)

**Listed in `tests/windows-only.list` (1,075 entries; verified live in WSL):**
- `416` results: `std.thread` / `thread_local` not yet supported on `x86_64-linux` (`T651j`)
- `273` results: `@link` to Windows DLLs (static Linux executable imports none; proposed follow-up)
- `245` results: `--panic unwind` not yet supported on `x86_64-linux` (only `--panic abort`; proposed follow-up)
- `96` results: hosted `@at` items/bindings not yet supported on `x86_64-linux` (proposed follow-up)
- `35` results: non-executable artifacts (`--emit=obj` / `--kind`) without `--target x86_64-windows` (proposed follow-up: add flag to tests)
- `11` results: parses PE/MZ output without `--target x86_64-windows` (proposed follow-up)
- `11` results: `--stack-protector` / `--hardened` without `--stack-protector=none` (proposed follow-up)
- `9` results: `aio_*` intrinsics not yet supported on `x86_64-linux` (proposed follow-up)
- `8` results: needs `gcc`/`clang` as external oracle (not installed in WSL)
- `4` results: foreign object/archive/shared-library inputs not yet supported on `x86_64-linux` (proposed follow-up)
- `3` results: section pinned with `@at` / `@addr` not yet supported on `x86_64-linux` (proposed follow-up)
- `2` results: fibers not yet supported on `x86_64-linux` (`T651k`)
- `1` result: needs `axiom0` (Windows host only)
- Plus exact entries for `std/path/paths_windows.test`, `link/dll/pe_dll.test`, `link/dll/qa_dll_boundary.test`, `conformance/p18/e18_7_windows_artifacts/e18_7_gnu_ld_crosslink_conformance.test`, and the 9 `tools/build_axiomc_fallback/*.test` priming tests.

Live spot-check in WSL after updating `tests/windows-only.list`:
```
python3 /home/sp/t651i/tools/axtest.py --root /home/sp/t651i --compiler /home/sp/t651i/build/axiomc2 --build-dir /home/sp/t651i/build -j 2 --exclude-requires axiom0-internal conformance/p11/e11_3_threads_sync
WINDOWS-ONLY skipped 16 (patterns 1075)
TOTAL 26 PASS 10 FAIL 0 SKIP 16 XFAIL 0
```

**Kept visible (54 unlisted failures, NOT hidden in `tests/windows-only.list`):**
1. **`AX_IO_WRITE_FAILED` writing `/tmp/axtest-.../*_O0` (~22 tests):** `conformance/p12/e12_1_integers/{std_consistency,std_convert,std_endian}.test` and `std/num/{bits,bytes,checked,convert,convert128,into_xfail,misc,overflowing,panic_abs_min,panic_clamp_bounds,panic_next_power_of_two,panic_next_power_of_two_u128,panic_overflowing_rem_zero,panic_pow_overflow,panic_pow_overflow_u128,panic_saturating_div_zero,panic_wrapping_div_zero,qa_edges,qa_try_from_128_matrix,qa_try_from_128_source,wrapping_saturating}.test`. Proposed follow-up: investigate Linux output file creation path in compiler/test oracle.
2. **Linux driver/compiler bugs (4 tests):**
   - `ui/copy_generic/drop_glue_need_low_memory_err.test` (CRASH `-11` SIGSEGV)
   - `ui/instance_move_check/default_body_twice_low_memory_err.test` (exit `245` / `-11` SIGSEGV)
   - `ui/linux_target/linux_target.test` (`LINUX-TARGET FAIL run: exit 0, output b''`)
   - `run/mem_report/process_memory.ax` (native exit `3`; `working_set ok`)
   Proposed follow-up: dedicated compiler fix task(s) on Linux.
3. **Undefined symbol `__ax_unwind_report` (3 tests):** `run/panic_message/{empty_message_uncaught,non_literal_str_abort,qa_r1_abort_runtime_text}.ax` (`native`/`native-O1`). Proposed follow-up: Linux panic-report linkage task.
4. **Tests invoking internal compiler/COFF drivers without `@link`/`--target` or hitting stage-1 stub (12 tests):** `build/stage1_bundle/reduced_compiler.test` (`stage-1 stub reached #02448`), `link/fixed_addr/{fixed_addr_coff_link,pinned_zero_with_others,qa_coff_4gib_not_truncated,qa_pinned_vma_zero,qa_pinned_zero_v2_loader}.test`, `opt/optir_verify_bounds/{optir_verify_bounds,qa_verify_bounds_extra}.test`, `run/fmt_cli/fmt_cli.test`, `run/tls_clobber/opcode_semantics.test`, `mir/multiversion/multiversion_adversarial.test`, `ui/instance_move_check/qa_routes_err.test`.
5. **Windows path separator / `.exe` / scaling / misc (13 tests):** `modules/std_fs_import/qa_fs_readdir_sort.ax` (expects `\\`), `run/derive_bodies/derive_rebuild.test` (`PermissionError` on `.exe`), `std/long_paths/*.test`, `driver/build_stack_reserve.test`, `perf/build_scaling/{build_scaling,build_scaling_o1}.test`, `perf/typeck_scaling/typeck_scaling.test`.

### 3. Sample task cycle on Ubuntu (WSL scratch clone `~/t651i-cycle`)

Script `_workspaces/artifacts/T651i/cycle.sh` ran `T999`:
- `snapshot`: 47 generators, 163 files regenerated in 44.6 s.
- `taskgate.py`: 38 ids, 63 results, `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`, `smoke-check (tests/smoke.list): OK; est. worst-case draw 106 s` (the 5 smoke ids that failed on Linux in the pre-list trial — `ffi/win64_abi_oracle/win64_layout_offsetof.test`, `fmt/if_comptime/if_comptime.test`, `link/lib/coff_lib.test`, `obj/determinism/string_symbols.test`, `tools/build_axiomc_fallback/stage1_failure_is_not_a_seed_failure.test` — are now explicitly listed in `tests/windows-only.list`).
- `accept`: commit `0f42edba` in scratch clone (`_workspaces/artifacts/T651i/accept-sample.log`), snapshot cleaned up, `accept rc 0`.

### 4. Windows parity & harness checks

- `python tools/tests/axtest/run_selftests.py`: 176/177 passed on initial run (`OutputTests.test_windows_only_list` had a `\\n` fixture typo); fixed and re-ran `python -m unittest test_axtest.OutputTests.test_windows_only_list -v` -> `OK` in 2.642 s.
- Windows `run/basic` + `run/str` parity (prior run in `build-snap-T651i`): identical totals before and after (`106/88/18`, same failures).
- `python tools/archcheck.py`: `archcheck: 292 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; 1 pre-existing warning about optional `guard.py` hook).

## Files changed
- .claude/agents/axiom-qa.md
- tests/README.md
- tests/windows-only.list
- tools/axtest.py
- tools/taskgate.py
- tools/tests/axtest/test_axtest.py

STATUS: COMPLETE round=0
