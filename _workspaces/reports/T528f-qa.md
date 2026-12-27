# T528f — QA Gate Report

## Round 0

### Environment & Scope
- Snapshot: `build-snap-T528f/` (HEAD `0508eb2b` + T528f's 11 changed/added source & test files + report).
- Compiler under test: `build-snap-T528f/build/axiomc2.exe`.
- Fixed-point check (SHA-256 independently verified via `Get-FileHash`):
  - `axiomc2.exe`, `axiomc3.exe`, `axiomc2_O1.exe`, `axiomc3_O1.exe` are all byte-identical:
    `4E222B10C5205972116656FBFF5523A911B2AFDE6928623B9F106DB5A3627361` (9771520 bytes).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T528f`: exit 0, 0 `REFUSED` lines. Lists exactly the 11 files in `T528f-report.md` plus `_workspaces/reports/T528f-report.md`.
- `python build-snap-T528f/.claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; only the standard optional `guard.py` hook WARN).
- `python build-snap-T528f/tools/archcheck.py`: `archcheck: 293 files scanned, 0 violations` (exit 0).

### Code & Memory-Safety Review
- `compiler/diag/json.ax`: `write_data` prints signed 64-bit integers with `diag_buf_push_u64(mag)`. Negative values compute `((0i64 - (val + 1i64)) as u64) + 1u64`, avoiding signed overflow on `i64::MIN` (`-9223372036854775808`).
- `compiler/types/check/items.ax`: `tc_hex_u64_sv` formats lowercase `"0x..."` hex strings; used for `data.address` in both `tc_report_misaligned_at` and `tc_report_at_overlap`.
- `compiler/link/linker.ax`:
  - `lnk_demangle_at_item_name` strips `.at.text.`, `.at.rdata.`, `.at.data.` and `__ax_static_<digits>_` prefixes.
  - `linker_report_at_unplaceable_reason` emits per-reason messages/remedies (PE below first address, PE past size limit, DLL, COFF >= 4 GiB, raw overflow), only mentioning `--format bin` for PE cases.
  - Verified in `compiler/diag/emitter.ax` that `diag_sink_report` deep-copies `message`, `key`, and `DiagDataKind.String` `str_val` into `sink.arena`, so freeing `msg_buf`, `base_buf`, and `addr_buf` immediately after `diag_sink_report` is safe and leak-free.
  - `linker_check_dll_objmodel_pins` rejects pins in DLL builds before COFF lowering so addresses >= 4 GiB report the DLL reason rather than the COFF 4 GiB reason.
- `compiler/driver/stages/build.ax` & `compiler/driver/pipeline.ax`:
  - `pipe_report_io_write_failed` emits `AX_IO_WRITE_FAILED` with `data.path` on every failed output write (`exe`, `obj`, `lib`, `dll`, `bin`, `rt_obj`, temp `.obj`, import lib, and `dep`).
  - `pipe_write_dep_file_checked` clears `err_buf.len = 0` before re-flushing JSON on `--dep-file` write failure so stderr contains one valid JSON document.
  - `driver_execute_build_into_ctx` calls `pipe_report_silent_diag_ice` when `rc == AX_EXIT_DIAG && !session_has_errors(view(ctx.sess))`.

### Acceptance Criteria Verification
1. **JSON 64-bit signed integers**: `link/at_diagnostics/at_diagnostics.test` PASS — `0x7FFFFFFF`, `0x80000000`, `0x100000000`, `-1`, `-9223372036854775808` verified exact.
2. **Hex `data.address` and `data.image_base`**: `link/at_diagnostics/at_diagnostics.test` PASS and `ui/fixed_addr_diag/fixed_addr_diag.test` PASS (`data.address == "0x40001002"`).
3. **`AX_LINK_AT_UNPLACEABLE` item/address/reason/remedy**: `link/at_diagnostics/at_diagnostics.test` PASS — PE below first address, PE past size limit, DLL (>= 4 GiB), and COFF `.obj` >= 4 GiB (static `MAGIC_HDR`); each remedy rebuilt with `rc=0`.
4. **`tests/driver/output_unwritable`**: PASS — `exe`, `obj`, `lib`, `dll`, `bin`, and `dep` all report `AX_IO_WRITE_FAILED` with exact `data.path` and `rc=1`.
5. **Independent unfixed HEAD check** (`_workspaces/artifacts/compiler-cache/axiomc2_O1_6596fd7a499b4fdc.exe`):
   - `at_diagnostics_oracle.py`: FAIL (`RC1=1`, `AssertionError: {'symbol': '.at.text.reset_stub', 'address': 1073741824, 'image_base': 1073741824}`).
   - `output_unwritable_oracle.py`: FAIL (`RC2=1`, `AssertionError: exe: no diagnostics: {'schema': 1, 'tool': 'axiom0', 'diagnostics': [], 'errors': 0, 'warnings': 0}`).
   - `fixed_addr_diag_oracle.py`: FAIL (`RC3=1`, `AssertionError: {'address': 1073745922, 'required_align': 4}`).

### Taskgate Run
Command (from inside `build-snap-T528f/`):
`python tools/taskgate.py --task T528f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir 'D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache' -j 2 --json-out _workspaces/artifacts/taskgate-T528f.json`

Result summary:
- Planned: 567 ids (own 3, affected 538, smoke 38; deduplicated), 36 under `selfhost/`.
- Smoke seed: `298152959`.
- `axtest`: `TOTAL 917 PASS 906 FAIL 1 SKIP 10 XFAIL 0` (exit 1).
- `WEAK-NATIVE`: 18 in the run; 0 in the task's own/changed tests.
- `Cache`: `CACHED 0, miss 268, uncacheable 299, stored 227, dep_source exact, mismatch none`.
- `archcheck`: clean (exit 0), `293 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 55 s.

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.0 (-4.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.5 (-2.5 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.0 (-15.4 %) | rss_mb<=192 | PASS |

`MEMGATE PASS (5 workload(s))` (exit 0, 7.8 s).

### Failing ID Triage
- `link/freestanding/freestanding_image.test`: **NEW PRE-EXISTING** (not caused by T528f).
  - Fails on T528f (`build-snap-T528f/build/axiomc2.exe`, `RC_T528f=1`): `FREESTANDING-IMAGE-ORACLE FAIL: function halt_forever not found in objdump -d output: ... 0000000000000000 <__ax_dll_entry_0_i32>:`
  - Fails identically on unfixed HEAD (`_workspaces/artifacts/compiler-cache/axiomc2_O1_6596fd7a499b4fdc.exe`, `RC_HEAD=1`): `FREESTANDING-IMAGE-ORACLE FAIL: function halt_forever not found in objdump -d output: ... 0000000000000000 <__ax_dll_entry_0_i32>:`
  - Per `axiom-qa.md`, a failing id outside `_workspaces/baseline-failures.txt` shown to fail identically at HEAD is reported as new pre-existing for the architect and does not fail the gate.

### Findings
- None against T528f.

### Follow-ups (for architect)
- New pre-existing failure outside `_workspaces/baseline-failures.txt`: `link/freestanding/freestanding_image.test` (`fs_hw.obj` emitted only `__ax_dll_entry_0_i32`, missing `halt_forever`). Confirmed to fail identically on HEAD cached compiler `axiomc2_O1_6596fd7a499b4fdc.exe`.

## Files changed
(none)

VERDICT: PASS round=0
