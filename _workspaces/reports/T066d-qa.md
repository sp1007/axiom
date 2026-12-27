# T066d QA Gate Report (Round 0)

## Verdict
**PASS** — All 4 changed files meet the acceptance criteria, no silent deletions or Windows assertion regressions were found, all 3 fixed tests pass on both Linux (WSL ext4) and Windows, and both `ci_hosted.py --check` lists pass.

## Diff & Acceptance Audit
1. **`taskctl.py changes T066d`** (4 product files + report):
   - `tests/run/derive_bodies/check_derive_rebuild.py`
   - `tests/run/mem_report/process_memory.ax`
   - `tests/modules/std_fs_import/qa_fs_readdir_sort.ax`
   - `tests/windows-only.list`
   - `_workspaces/reports/T066d-report.md`
   No files outside `paths:` modified, no silent deletions.

2. **Audit of the 3 fixed portable tests**:
   - `tests/run/derive_bodies/check_derive_rebuild.py`: Uses `EXE_EXT = ".exe" if os.name == "nt" else ""` for both build and run temp binaries and `path.chmod(0o755)` on non-Windows. No assertions weakened.
   - `tests/run/mem_report/process_memory.ax`: Verified against `std/process/memory.ax` (lines 47–54), where `process_memory_peak_bytes()` returns `peak_working_set` on Linux (`os_kind() == 1u32`) and `max(peak_working_set, peak_private_bytes)` on Windows. The `hwm_slack` of `1 MiB` applies only on Linux (`0` on Windows) while still enforcing the 48 MiB peak growth (`grown`) and strict `c.peak_private_bytes < b.peak_private_bytes`. Windows assertions are completely unchanged.
   - `tests/modules/std_fs_import/qa_fs_readdir_sort.ax`: Uses `print_bytes_portable` to normalize the expected OS separator (`\` on Windows, `/` on Linux) against `// stdout:`. Preserves sort-order and entry-name/path checks on both platforms. Minor non-blocking note: on Windows, `b == 47u8` also prints `"/"`, so it does not strictly distinguish `/` from `\` in the appended separator on Windows.

3. **Audit of `tests/windows-only.list`** (48 new entries, matching all remaining 48 of 54 baseline Linux CI failures):
   - **34 Windows-only feature entries**: `link/at_diagnostics/at_diagnostics.test` (1), `link/fixed_addr/qa_*` (3), `link/freestanding_panic_info_glue/*` (6), `link/pe_loader_limits/pe_loader_limits.test` (1), `opt/optir_verify_bounds/*` (2), `run/fmt_cli/fmt_cli.test` (1), and `--panic unwind` tests (20). Every entry has a concrete justification after `|`.
   - **14 `TODO(T066e)` entries**: `conformance/p12/e12_1_integers/std_{consistency,convert,endian}.test` (3), `driver/output_unwritable/output_unwritable.test` (1), `run/panic_message/*` (6), `ui/copy_generic/drop_glue_need_low_memory_err.test` (1), `ui/instance_move_check/{default_body_twice_low_memory_err,qa_routes_err}.test` (2), `ui/linux_target/linux_target.test` (1). Every entry is tagged `TODO(T066e)` and documented with concrete repro/root-cause details in `_workspaces/reports/T066d-report.md` `## Follow-ups`.

## Verification Results
- **Snapshot refresh**: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T066d` — `HEAD 766b6cc + 5 changed, 0 deleted file(s) of T066d`, 47 generators, 163 files regenerated cleanly.
- **`tools/archcheck.py`**: `archcheck: 293 files scanned, 0 violations` (exit 0).
- **`ci_hosted.py --check --list-file tests/ci-hosted.list`**: `CI-HOSTED CHECK OK` (exit 0, 4347 ids).
- **`ci_hosted.py --check --list-file tests/ci-hosted-linux.list`**: `CI-HOSTED CHECK OK` (exit 0, 4319 ids).
- **WSL ext4 Linux run of the 3 fixed tests** (`~/snap-t066d`, `build-linux/axiomc --no-cache`):
  - `PASS run/mem_report/process_memory.ax (1.4s)`
  - `PASS run/derive_bodies/derive_rebuild.test (1.9s)`
  - `PASS modules/std_fs_import/qa_fs_readdir_sort.ax (4.0s)`
  - `TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0` (exit 0).
- **`tools/taskgate.py --task T066d` (Windows, inside `build-snap-T066d/`)**:
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 144 s`
  - `archcheck: clean (exit 0)`
  - `WEAK-NATIVE: 0`
  - `memgate: not run (the change set touches neither compiler/ nor std/)`
  - Run with older `../build-snap-ci-10717/build-ci/build/axiomc2.exe` (Dec 26): `TOTAL 630 PASS 629 FAIL 1 SKIP 0 XFAIL 0` — the sole failure was `driver/output_unwritable/output_unwritable.test` (`no diagnostics: {'schema': 1, 'tool': 'axiom0', 'diagnostics': [], 'errors': 0, 'warnings': 0}`).
  - Re-check of `driver/output_unwritable/output_unwritable.test` with current `../build-snap-T599/build/axiomc2.exe` (Dec 27): `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (exit 0), confirming the single failure was due to the stale `ci-10717` compiler binary, not T066d.

VERDICT: PASS round=0
