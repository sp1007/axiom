# T507 Report — E13.2 — Unions, `@repr(packed)`/`@align(N)`, unaligned field diagnostics & address-space type checking

STATUS: COMPLETE round=0

## Summary

Implemented all E13.2 frontend, layout, ownership, and MIR lowering requirements from `SPEC-51` (`AXS-MEM-010`..`024`, `AXS-MEM-050`) within the `SPEC-00 §9` self-host subset:

1. **Append-only diagnostics (`compiler/diag/code.ax`)**:
   - Added `AX_TYPE_UNION_NON_COPY_FIELD` (`307`), `AX_TYPE_UNION_INIT_FIELD_COUNT` (`308`), `AX_TYPE_INVALID_ALIGN` (`309`), `AX_TYPE_CONFLICTING_REPR` (`310`), `AX_TYPE_UNALIGNED_PACKED_REF` (`311`), and `AX_TYPE_ADDR_SPACE_MISMATCH` (`312`).
2. **Untagged `union` declarations & semantics (`compiler/syntax`, `compiler/resolve`, `compiler/hir`, `compiler/types`, `compiler/own`, `compiler/mir`)**:
   - Parsed `union Name<G> [where ...] { fields }` (`ITEM_UNION` in `ast.ax`/`parse.ax`), resolved in `resolver.ax`, lowered to `HIR_ITEM_STRUCT` with `is_union = true` (`hir.ax`/`lower.ax`), and tracked `is_union` on `AxType`.
   - Computed union layout in `layout.ax`: all fields at byte offset `0`, alignment = max field alignment (adjusted by `@align(N)` / `@repr(packed(N))`), size = `align_up(max_field_size, align)`.
   - Enforced `Copy` or `ManuallyDrop<T>` field constraints (`AX_TYPE_UNION_NON_COPY_FIELD`) and single-field union literal initialization (`AX_TYPE_UNION_INIT_FIELD_COUNT`).
   - Required `unsafe` (`AX_UNSAFE_REQUIRED`) in `compiler/own/unsafe.ax` for reading union fields, borrowing union fields (`view`/`mut_view`), and matching union struct patterns, while permitting safe union initialization and direct field writes (`u.f = val`).
   - Lowered union literals in `compiler/mir/builder.ax` via zero-filled temp storage + single-field assignment, suppressed per-field automatic drop glue in `compiler/mir/drop.ax`, and treated union locals as single-unit paths in `compiler/own/move.ax`.
3. **`@repr(packed)`, `@repr(packed(N))`, `@align(N)` & padding zero-initialization (`compiler/types`, `compiler/mir`, `compiler/own`)**:
   - Validated power-of-two alignments (`1 <= N <= 2^29`, `AX_TYPE_INVALID_ALIGN`) and rejected conflicting `@repr(packed)` + `@align(N)` / `@repr(transparent)` (`AX_TYPE_CONFLICTING_REPR`).
   - Applied packing caps and over-alignment in `layout.ax` (`type_align`, `type_size`, `type_field_offset`), preserving declaration field order for `@repr(packed)` / `@repr(packed(N))`.
   - Enforced deterministic zero-initialization of alignment padding bytes in runtime `@repr(C)` / `@repr(packed)` struct constructors with padding (`compiler/mir/builder.ax`, `compiler/own/init.ax`).
   - Rejected `view(s.f)`, `mut_view(s.f)`, `address_of(s.f)`, `address_of_mut(s.f)`, and auto-view method receivers on potentially unaligned packed fields (`AX_TYPE_UNALIGNED_PACKED_REF`), while allowing 1-byte aligned fields and by-value copy reads/writes.
4. **Explicit pointer address-space checking (`compiler/syntax`, `compiler/hir`, `compiler/types`)**:
   - Parsed `@addr_space(N) *const T` / `@addr_space(N) *mut T` (`N in 0..=255`), lowered `addr_space: u8` through HIR to `AxType` (`TY_PTR`), and preserved `addr_space` in type interning, equality, hashing, unification, and generic substitution.
   - Rejected implicit coercion, `*mut -> *const` cross-space coercion, `as` casts across distinct address spaces, and creating host `view`/`mut_view` from dereferencing non-host pointers with `AX_TYPE_ADDR_SPACE_MISMATCH`.
5. **Tests (`tests/ui/layout/`)**:
   - `union_packed_align_run.ax` (`// test: run`, `// exit: 0`, `// stdout:` verified on `--interp`, `[native]`, `[native-O1]`, `WEAK-NATIVE 0`).
   - `union_negative.ax`, `union_unsafe_negative.ax`, `packed_align_negative.ax`, `addr_space_negative.ax` (`// test: ui`).

## Verification

- Stage-3 fixed-point build (`python tools/build_axiomc.py --out build-T507 --stage 3`): `FIXED-POINT (O1) OK` (`sha256=cca1b284782ea3cb29f6566e7b9d122d09e89f565cef18d616bd4e46a849fb5e`, `STAGE0-GUARD OK`).
- Targeted `axtest.py`:
  - `ui/layout`: `7/7 PASS`, `0 FAIL`, `WEAK-NATIVE 0`.
  - `ui/layout run/unsafe`: `257/257 PASS`, `0 FAIL`.
  - `--smoke`: `59/59 PASS`, `0 FAIL`.
- `python tools/archcheck.py`: `256 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T507`: `0 REFUSED`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed

- compiler/diag/code.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/own/init.ax
- compiler/own/move.ax
- compiler/own/unsafe.ax
- compiler/resolve/resolver.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/types/layout.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- tests/ui/layout/addr_space_negative.ax
- tests/ui/layout/packed_align_negative.ax
- tests/ui/layout/union_negative.ax
- tests/ui/layout/union_packed_align_run.ax
- tests/ui/layout/union_unsafe_negative.ax
- _workspaces/reports/T507-report.md
