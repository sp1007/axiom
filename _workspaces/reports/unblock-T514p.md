# Unblock T514p — `SourceDatabase` plumbing for sub-MIR `PanicInfo` sites

## Tóm tắt

T514p bị chặn vì `compiler/lir/builder.ax` và `compiler/mir/async_lower.ax` không có quyền truy cập `SourceDatabase` để đổi `Span` sang `file:line:col` (1-based) cho `PanicInfo`, trong khi mọi file giữ hoặc truyền `SourceDatabase` đều nằm ngoài `paths:`/`locks:` của task. Sau khi kiểm tra quy tắc phân tầng trong `tools/archcheck_rules.txt` và các bộ sinh selfhost bundle (`tests/selfhost/**/gen*.py`), phương án sạch nhất và ít tác động nhất là thêm trường `pub source_db: *const u8` (con trỏ mờ tới `SourceDatabase`, khởi tạo null) vào `TypeInterner` trong `compiler/types/types.ax` ngay cạnh `pub fixed_unhosted: bool` (T504), và gán giá trị tại `pipe_sync_fixed_unhosted` trong `compiler/driver/pipeline.ax`. Cách dùng `*const u8` không thêm bất kỳ `use` mới nào vào `compiler/types/types.ax`, tuân thủ hoàn toàn `INV-LAYER-001..005`, không làm vỡ `gen_isel_tests.py` / `gen_types_tests.py` (hai bundle không nhúng `compiler.source.manager`), và không đổi chữ ký hàm trên toàn bộ `own_mir_verify`/`backend`/`lir`. Đã bổ sung hai file vào `locks:` của T514p, cập nhật `Scope`, mở khóa `T514p`, và kiểm định `taskctl.py lint`, `taskctl.py validate`, `harness_check.py` đều đạt.

## Blocker analysis & layering audit

1. **Layer order (`tools/archcheck_rules.txt`):**
   - `order kernel source diag lex syntax resolve hir types traits mir own verify interp|opt lir abi target/x64 obj link driver`
   - `source` (rank 1) sits strictly below `types` (rank 7), `mir` (rank 9), and `lir` (rank 13). `INV-LAYER-005` denies `lex syntax resolve hir` to backend layers, not `source`.
   - `compiler/types/types.ax` already imports `compiler.source.span.Span`; `compiler/lir/builder.ax` already imports `compiler.source.manager.SourceDatabase`; every selfhost bundle that includes `compiler.mir` / `compiler.mir.async_lower` already includes `compiler.source.manager`.
2. **Selfhost bundle check (`tests/selfhost/**/gen*.py`):**
   - `tests/selfhost/isel/gen_isel_tests.py` and `tests/selfhost/types/gen_types_tests.py` bundle `compiler.types.types` **without** `compiler.source.manager`.
   - Importing `compiler.source.manager.SourceDatabase` directly into `compiler/types/types.ax` would break those two bundle generators unless they were also modified. Storing `pub source_db: *const u8` avoids adding any import to `compiler/types/types.ax` while keeping all selfhost bundle generators untouched.
3. **Backend session check (`compiler/backend/session.ax`):**
   - `backend_lower_fn_to_lir_opt`, `backend_lower_fn_to_mc_checked_opt`, and `backend_lower_fn_to_mc_checked_timed` all receive `interner: *mut TypeInterner` from `compiler/driver/pipeline.ax` (after `pipe_sync_fixed_unhosted` runs at `STAGE_SOURCE`, `STAGE_TYPECK`, and before async/backend lowering). No edits to `compiler/backend/session.ax` or `compiler/own_mir_verify/session.ax` are needed.

## Options considered

- **Option A (chosen): `pub source_db: *const u8` on `TypeInterner` + sync in `pipe_sync_fixed_unhosted`.**
  - Files added to `locks:`: `compiler/types/types.ax`, `compiler/driver/pipeline.ax`.
  - Pros: Zero signature changes across `mir_lower_async_body`, `lir_lower_ext_opt`, `backend_lower_fn_to_*`, `own_mir_verify/session.ax`, `backend/session.ax`, or any selfhost test; zero new imports in `compiler/types/types.ax`; matches the existing T504 `fixed_unhosted` pattern.
  - Cons: `compiler/types/types.ax` overlaps with `T562`'s `locks: [..., compiler/types, ...]`, so T514p and T562 serialize while `T562` is in `doing/` (standard lock behavior).
- **Option B (rejected): Thread `db: *const SourceDatabase` explicitly through `mir_lower_async_body` and `lir_lower_ext_opt`.**
  - Requires editing `compiler/own_mir_verify/session.ax`, `compiler/backend/session.ax`, and `compiler/driver/pipeline.ax`, plus widening multiple public backend/LIR entrypoints and wrappers.
- **Option C (rejected): Import `SourceDatabase` directly into `compiler/types/types.ax`.**
  - Layer-legal, but forces edits to `tests/selfhost/isel/gen_isel_tests.py` and `tests/selfhost/types/gen_types_tests.py` for no functional gain over `*const u8`.

## Changes made

- Updated `_workspaces/tasks/todo/T514p-e13-3-panic-info-location-sub-mir-panics.md`:
  - Added `compiler/types/types.ax` and `compiler/driver/pipeline.ax` to `locks:`.
  - Documented the `TypeInterner.source_db: *const u8` + `pipe_sync_fixed_unhosted` plumbing and null-guard requirement in `## Scope`.
- Ran `taskctl.py unblock T514p` (status `blocked` -> `todo`).

## Validation

- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T514p` — `unblocked T514p`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T514p-e13-3-panic-info-location-sub-mir-panics.md` — `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` — `OK (871 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` — `OK`

## Files changed

- _workspaces/tasks/todo/T514p-e13-3-panic-info-location-sub-mir-panics.md
- _workspaces/reports/unblock-T514p.md
