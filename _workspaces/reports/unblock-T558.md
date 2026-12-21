# unblock-T558 — Missing paths for @derive diagnostics, HIR/typeck wiring, and selfhost bundle generators

## Tóm tắt
T558 bị chặn trước khi sửa mã vì trường `paths:` ban đầu chỉ liệt kê hai mô-đun mới (`compiler/hir/derive.ax`,
`compiler/types/derive_check.ax`), `compiler/mir`, và hai thư mục test (`tests/ui/derive`, `tests/mir/derive`), nên
không thể khai báo 3 mã chẩn đoán bắt buộc theo `SPEC-61 AXS-RFL-050` (`AX_DERIVE_FIELD_BOUND`,
`AX_DERIVE_CONFLICT`, `AX_DERIVE_CYCLE`), không thể gắn `GenProvenanceId` vào cấu trúc HIR/types, và không thể nối
hai mô-đun mới vào `compiler/hir`, `compiler/types` cũng như các script sinh bundle selfhost.

Đây là lỗ hổng khai báo `paths:` thuần túy (TYPE A — không thay đổi đặc tả, không cần ADR). Architect đã rà soát toàn
bộ các tệp liên quan để tránh tái chặn vòng 2, xác nhận không trùng bất kỳ tệp nào thuộc `paths:`/`locks:` của T789
đang chạy (`compiler/driver/*`, `compiler/build`, `compiler/incremental`, `compiler/link`, `tools/build_axiomc.py`,
`tools/bootstrap.py`, `tests/build/low_memory`, `tests/perf/memory`), cập nhật `paths:` cho T558 và mở khóa T558 về
trạng thái `todo`.

## Decision
Classification: TYPE A (path-declaration gap). `SPEC-61` (`AXS-RFL-020..023`, `AXS-RFL-050`) already defines the exact
contract; no spec change or ADR is required.

Options considered:
1. Add only the minimal paths requested in `T558-report.md` (omitting `compiler/hir/hir.ax`, `compiler/types/types.ax`,
   and `tests/selfhost/bundle_common.py`). Rejected: attaching `GenProvenanceId` to HIR items/files, replacing the
   bootstrap `sv_is_derive` hook in `compiler/types/types.ax`, and updating the full-pipeline module list /
   `SPLIT_SUBMODULES` in `tests/selfhost/bundle_common.py` would risk a second path-gap block.
2. **Chosen: complete, audited `paths:` expansion for T558.** Added all files T558 needs to edit with zero overlap with
   running task T789:
   - Diagnostics: `compiler/diag/code.ax` (`compiler/diag/format.ax` delegates to `diag_code_name` and `compiler/diag/mod.ax` does not enumerate codes, so neither needs edits).
   - HIR & provenance: `compiler/hir/hir.ax`, `compiler/hir/mod.ax`, `compiler/hir/lower.ax`, `compiler/hir/derive.ax`.
   - Types & derive checking: `compiler/types/types.ax`, `compiler/types/mod.ax`, `compiler/types/typeck.ax`, `compiler/types/check/items.ax`, `compiler/types/derive_check.ax` (`compiler/traits/solver.ax` already scans `HIR_ITEM_IMPL` items from `hir.items`, so no traits edit is required).
   - MIR & tests (retained): `compiler/mir`, `tests/ui/derive`, `tests/mir/derive`.
   - Selfhost bundle generators: `tests/selfhost/bundle_common.py` plus all 14 `tests/selfhost/<area>/gen_*_tests.py` files that include `compiler.hir.lower` or `compiler.types.typeck` (`backend`, `driver`, `drop`, `hir`, `interp`, `interp_opt`, `lir`, `mir`, `opt`, `own_mir_verify`, `resolve_hir`, `typeck`, `typeck_traits`, `verify`). The remaining 3 generators referencing `compiler.hir`/`compiler.types` (`abi`, `isel`, `types`) only include `compiler.hir.hir` / `compiler.types.{types,layout,exhaust}` and do not require edits.

Checks:
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T558-e14-2-typed-derive-expansion-provenance-reverify.md` — OK
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T558` — unblocked T558 (`status: todo`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — OK (902 tasks)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — HARNESS OK

## Files changed
- _workspaces/tasks/todo/T558-e14-2-typed-derive-expansion-provenance-reverify.md
- _workspaces/reports/unblock-T558.md
