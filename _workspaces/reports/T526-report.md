# T526 Report — E13.6 `@at` / `@addr` placement & overlay HIR/THIR/MIR lowering, fixed provenance, overlap & layout checks

## Summary
Implemented the T526 `typeck` updates and UI test suite for `@at(<expr>)` / `@addr(<expr>)` placements and overlays (`SPEC-55 AXS-ADR-001..014`, `ADR-0001 §1–4 & §7`, `REQ-OWNER-003`, `REQ-OWNER-008`) on top of the existing T501/T501a/T508 infrastructure in `compiler/hir`, `compiler/types`, and `compiler/mir`.

## Changes
1. **Removed bootstrap rejection for initialized `@at`/`@addr` static placements** ([items.ax](file:///d:/projects/compiler/new%20lang/compiler/types/check/items.ax)):
   - Removed the `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` error for `HIR_ITEM_STATIC` declarations with an initializer (`= init`).
   - Added `tc_check_addr_object_ex(..., is_placement)` (preserving `tc_check_addr_object`'s signature for `exprs.ax`): both overlays and placements verify defined layout (`AX_UNSAFE_INVALID_AT_LAYOUT`) and alignment (`AX_UNSAFE_MISALIGNED_AT`). Null addresses (`0x0`) remain rejected for overlays (`static` without `= init`, and bodyless `extern fn`) while being permitted for placements (e.g., freestanding vector tables `@at(0x0000_0000) unsafe static VECTORS: ... = ...`).
2. **Intra-module constant fixed-address overlap check** ([items.ax](file:///d:/projects/compiler/new%20lang/compiler/types/check/items.ax)):
   - Added `tc_addr_ranges_overlap`, `tc_addr_item_range`, `tc_report_at_overlap`, and `check_fixed_addr_overlaps` (called from `typeck_pass1b_and_2` after `check_freestanding_attrs_and_interrupts`).
   - Overflow-safe half-open interval check `[start, start + max(1, size_of<T>()))` for constant `@at`/`@addr` statics and `[start, start + 1)` for constant `@at`/`@addr` functions.
   - Enforces no overlap whenever at least one of the two declarations is a placement (`= init` or function body), preserving existing intentional shared-address overlay tests (`run/unsafe/addr_native/overlay_shared.ax`, `run/unsafe/oracle_ub/roundtrip_overlay_shared.ax`, `run/unsafe/oracle_ub/ub_fixed_addr_overlap.ax`).
   - Skips misaligned/null-overlay items so invalid declarations do not cascade into duplicate overlap errors.
   - Emits existing `AX_UNSAFE_MISALIGNED_AT` with a clear message (`"@addr / @at address range overlaps an earlier fixed-address declaration"`), a secondary label pointing to the earlier declaration, and `data.address` + `data.reason = "overlap"`, because `compiler/diag/code.ax` is outside T526's declared `paths`.
3. **Read-only `MmioRO<T>` field assignment rejection** ([exprs.ax](file:///d:/projects/compiler/new%20lang/compiler/types/check/exprs.ax)):
   - Added `tc_is_mmio_ro_ty` (checking both `(*t).name.v` and `(*(*t).def).name.v` since `intern_struct_ty` stores struct names on `def`).
   - In `check_stmt_assign`, rejects field assignments targeting `MmioRO<T>` (or a field of `MmioRO<T>`) with existing `AX_TYPE_ASSIGN_IMMUTABLE` instead of falling through to a generic `AX_TYPE_MISMATCH`.
4. **UI tests** ([fixed_addr_positive.ax](file:///d:/projects/compiler/new%20lang/tests/ui/fixed_addr/fixed_addr_positive.ax), [fixed_addr_negative.ax](file:///d:/projects/compiler/new%20lang/tests/ui/fixed_addr/fixed_addr_negative.ax)):
   - Positive coverage: `@at`/`@addr` MMIO struct overlay, vector-table placement at `0x0`, initialized non-zero static placement, `@at` function placement, `Mmio*<T>`/`Volatile<T>` fields, dynamic `@addr(base + 0x100)`, and `REQ-OWNER-008` address introspection (`fn_addr`, `static_addr`, `addr_of`, `fn as usize`).
   - Negative coverage: misaligned address (`AX_UNSAFE_MISALIGNED_AT`), null overlay (`AX_UNSAFE_MISALIGNED_AT`), layout-unspecified struct (`AX_UNSAFE_INVALID_AT_LAYOUT`), partial placement overlap, exact placement overlap, and `MmioRO<T>` write (`AX_TYPE_ASSIGN_IMMUTABLE`).

## Files changed
- compiler/types/check/exprs.ax
- compiler/types/check/items.ax
- tests/ui/fixed_addr/fixed_addr_negative.ax
- tests/ui/fixed_addr/fixed_addr_positive.ax
- tests/ui/unsafe/addr_attr_typeck_negative.ax

## Verification
- Snapshot build (`build-snap-T526/`, `python tools/build_axiomc.py --stage 3 --out build`):
  - `STAGE1 OK`, `SEED-A OK`, `STAGE2 OK`, `STAGE3 OK`
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == de0d2c48fb7ebf74a82413e2f30d9b7dab47d67860216e3f572ab907e9597342` (12,227,584 bytes)
  - `STAGE0-GUARD OK` (6/6 smoke programs byte-identical)
- Targeted `axtest.py` (`ui/unsafe mir/unsafe run/unsafe`): **294 / 295 PASS**, **1 expected FAIL** (`ui/unsafe/addr_attr_typeck_negative.ax` line 23 still asserts `//~ ERROR AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` on `@addr(BASE + 0x80) unsafe static mut PLACED: u32 = 5u32;`, which T526 intentionally removed; that file is outside T526's declared `paths`).
- `ui/fixed_addr`: **TOTAL 2 PASS 2 FAIL 0**.
- `--smoke`: **TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0** (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `279 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T526`: exit 0 (4 changed files + report).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Open items / Follow-ups (outside T526 `paths`)
1. Dedicated diagnostic codes `AX_UNSAFE_AT_OVERLAP`, `AX_UNSAFE_AT_HOSTED`, `AX_TYPE_MMIO_WRITE_READONLY`, and `AX_TYPE_MMIO_READ_WRITEONLY` are not yet registered in `compiler/diag/code.ax` (outside T526 `paths`).
2. `extern "C" { @at(0xFFFF_0400) unsafe fn rom_crc32(...); }` currently reports `AX_ADDR_BAD_ARGS` because the parser (`compiler/parse/`, outside T526 `paths`) does not hoist `const __ax_addr_<n>` inside `extern` blocks.
3. Taking `view(UART0)` on a fixed-address overlay currently hits `AX_CAP_OUTLIVES_OWNER` because the overlay lowers to `*(addr as *mut T)` (a temporary deref) rather than a dedicated static `FixedStatic` root in `compiler/own/` (outside T526 `paths`).

STATUS: COMPLETE round=0
