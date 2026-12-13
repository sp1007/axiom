# T514i report

## Summary
Added the canonical `axiomc explain` encyclopedia entry for `AX_CAP_DMA_ACTIVE_CONFLICT` (code 324, area `CAP`, severity `error`, citing `SPEC-52 AXS-FRE-005`, `SPEC-52 AXS-FRE-050`, and `INV-FRE-003`), raised `EXPLAIN_REGISTRY_COUNT` from `39` to `40`, updated all three pinned probe counts and both Python oracle stdout pins (`entries=39` → `entries=40`) plus the E19.4 README entry count prose, and added a lookup + CLI render assertion for `AX_CAP_DMA_ACTIVE_CONFLICT` in `tests/run/diag_ux2/diag_ux2_probe.ax.in`.

### Prior blocked attempt (resolved by commit `8a56ab78`)
The initial attempt blocked before modifying any source files because `tests/run/diag_ux2/diag_ux2_oracle.py`, `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py`, and `tests/conformance/p19/e19_4_diagnostics_ai/README.md` were outside `paths:`. Commit `8a56ab78` (`_workspaces/reports/unblock-T514i.md`) extended `paths:` to include all three files.

## Round 0 (implementation after unblock)
- `compiler/diag/explain/mod.ax`:
  - Raised `EXPLAIN_REGISTRY_COUNT` from `39u32` to `40u32`.
  - Added entry `39u32` in `explain_get_entry_part4` for `AX_CAP_DMA_ACTIVE_CONFLICT` (`CAP` / `error`), explaining CPU `view<T>` / `mut_view<T>` access to a `DmaBuffer<T>` owned by an active `DmaTransfer<T>`, why `start_transfer` moves the buffer until `transfer.wait_complete()` returns it, with `//~` erroneous and canonical Axiom (`=` / `.` paths) corrected examples, citing `SPEC-52 AXS-FRE-005`, `SPEC-52 AXS-FRE-050`, `INV-FRE-003`, and related code `AX_MOVE_USE_AFTER_MOVE`.
- `tests/run/diag_ux2/diag_ux2_probe.ax.in`:
  - Raised pinned `total_entries == 39u32` → `40u32`.
  - Added `dma_entry_ok` verifying `explain_lookup_code("AX_CAP_DMA_ACTIVE_CONFLICT", ...)` (code, area `CAP`, severity `error`, `AXS-FRE-005`, `wait_complete`) and `explain_cmd_execute` human render (`rc == 0`, header `AX_CAP_DMA_ACTIVE_CONFLICT [CAP / error]`, `wait_complete`).
- `tests/run/diag_ux2/diag_ux2_oracle.py`:
  - Updated `EXPECTED_PROBE_STDOUT` `entries=39` → `entries=40`.
- `tests/run/diag_ux2/qa_t497_probe.ax.in`:
  - Raised pinned `total == 39u32` → `40u32`.
- `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in`:
  - Raised pinned `entries == 39u32` → `40u32`.
- `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py`:
  - Updated `EXPECTED_PROBE_STDOUT` `entries=39` → `entries=40`.
- `tests/conformance/p19/e19_4_diagnostics_ai/README.md`:
  - Updated prose `` `39` entries `` → `` `40` entries ``.

## Files changed
- compiler/diag/explain/mod.ax
- tests/run/diag_ux2/diag_ux2_probe.ax.in
- tests/run/diag_ux2/diag_ux2_oracle.py
- tests/run/diag_ux2/qa_t497_probe.ax.in
- tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in
- tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py
- tests/conformance/p19/e19_4_diagnostics_ai/README.md
- _workspaces/reports/T514i-report.md

## Tests
All builds and tests ran in the clean snapshot `build-snap-T514i/` (HEAD `8a56ab7` + T514i changes only, with fresh Release `axiom0.exe` built in `build-snap-T514i/build`):
- `python build-snap-T514i/tools/build_axiomc.py --root build-snap-T514i --out build-snap-T514i/build --stage0 build-snap-T514i/build/axiom0.exe --stage 3`:
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 851b5b3ed68c2337717ec6bd1a260c427d26357eced29aad4319837644046696` (11210240 bytes)
  - `STAGE0-GUARD OK`: byte-identical `.exe` on 6 smoke programs
- `python tools/axtest.py --compiler build/axiomc2.exe --verbose run/diag_ux2 conformance/p19/e19_4_diagnostics_ai run/diag_code_names selfhost/diag`:
  - `TOTAL 36 PASS 36 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke`:
  - `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/archcheck.py` (in `build-snap-T514i`): `271 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514i`: verified clean against `## Files changed`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
