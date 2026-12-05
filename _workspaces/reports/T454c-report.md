# T454c Report

STATUS: COMPLETE round=0

## Summary
Registered `AX_DERIVE_UNSUPPORTED_ITEM` (`305u32`, append-only) in `compiler/diag/code.ax` and implemented the typeck check in `compiler/types/typeck.ax` (Pass 1c, after impl collection) rejecting `@derive(Copy)` on any struct or enum that also has a language `impl Drop` resolved per SPEC-12 AXS-DROP-008.

### Implementation details
- **`compiler/diag/code.ax`**:
  - Added `pub const AX_DERIVE_UNSUPPORTED_ITEM: u32 = 305u32;` (append-only after `AX_SIMD_BITCAST_SIZE_MISMATCH = 304u32`).
  - Added `305u32 => "AX_DERIVE_UNSUPPORTED_ITEM"` in `diag_code_name`.
  - Added `305u32 => "`@derive(Copy)` cannot be combined with `impl Drop`"` in `diag_code_default_message`.
- **`compiler/types/typeck.ax`**:
  - Added `tc_find_derive_copy_attr`, `tc_find_lang_drop_impl_for_def`, `tc_impl_header_span`, `tc_report_derive_copy_with_drop`, and `tc_check_derive_copy_with_drop` (using the existing `tc_impl_is_lang_drop` AXS-DROP-008 predicate so a user `trait Drop` in another module or shadowing `Drop` does not trigger the error).
  - Invoked `tc_check_derive_copy_with_drop` in Pass 1c of `typeck_pass1b_and_2`.
  - Emits `AX_DERIVE_UNSUPPORTED_ITEM` with primary span at `@derive(Copy)` and a secondary `DiagLabel` (`"impl Drop defined here"`) on the `impl Drop` header (`impl Drop for S` / `impl<T> Drop for S<T>`).
  - Handles empty structs, structs with fields, generic structs (`impl<T> Drop for Generic<T>`), and fieldless enums.

## Files changed
- compiler/diag/code.ax
- compiler/types/typeck.ax
- tests/ui/copy_drop/derive_copy_with_drop.ax
- tests/ui/copy_drop/derive_copy_user_drop_trait_ok.ax
- tests/ui/copy_drop/drop_without_copy_ok.ax

## Verification
- **Stage-3 fixed-point build** (`python tools/build_axiomc.py --out build-T454c --stage 3`, isolated from concurrent `t499o-qa` in `build/`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == e4d38eb8517ea17f25ef84e02007afa3ce42e44312b31a8fdaee9b8361c00993` (`10115584` bytes).
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`.
- **Diagnostic label inspection** (`build-T454c/axiomc2.exe check --std-root std tests/ui/copy_drop/derive_copy_with_drop.ax`):
  - Verified 4 `AX_DERIVE_UNSUPPORTED_ITEM` errors (`Empty`, `WithField`, `Generic<T>`, `Tag`), each with primary span on `@derive(Copy)` and secondary label underlining the `impl Drop` header.
- **Targeted `axtest`** (`python tools/axtest.py --compiler build-T454c/axiomc2.exe --build-dir build-T454c --exclude-requires axiom0-internal -j 2 ui/copy_drop run/drop ui/drop run/copy std/num`):
  - `TOTAL 295 PASS 295 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
  - Own tests (`ui/copy_drop`): `TOTAL 7 PASS 7 FAIL 0`, `WEAK-NATIVE 0` (interp, native, native-O1 for both run tests; ui error check for all 4 types).
- **`taskgate.py`** (`python tools/taskgate.py --task T454c --compiler build-T454c/axiomc2.exe --build-dir build-T454c --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T454c-impl.json`):
  - `own`: `3 ids / 7 results, PASS 7, FAIL 0`
  - `typeck`: `32/32 PASS`, `ui`: `73/73 PASS`, `conformance`: `6/6 PASS`, `smoke`: `36 ids / 55 results, PASS 55, FAIL 0`, `selfhost`: `107/108 PASS`.
  - `archcheck`: `252 files scanned, 0 violations`.
  - `smoke-check`: `OK; est. worst-case draw 32 s`.
  - `WEAK-NATIVE`: `0 in the task's own/changed tests`.
  - Only 2 non-passing IDs in the shared working-tree run were unrelated to T454c:
    1. `link/extern_method_name_clash/bind_shutdown_vs_methods.ax` (untracked file from another task in the shared working tree).
    2. `selfhost/fixedpoint/fixedpoint.test` (3600s timeout on `--check-both-opt` under `-j 2` contention; standalone Stage-3 fixed point in `build-T454c/` already passed with `FIXED-POINT (O1) OK`).
- **Hygiene**:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T454c`: 0 `REFUSED`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
