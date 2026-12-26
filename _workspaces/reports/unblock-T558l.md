# Unblock T558l

## Tóm tắt
- **Vấn đề:** `T558l` bị chặn bởi hai thiếu hụt nằm ngoài `paths:` của task:
  1. Mã chẩn đoán `AX_MOVE_OUT_OF_PLACE` chưa được định nghĩa trong `compiler/diag/code.ax` (vốn dự kiến thêm ở `T589`, nhưng `T589` chưa chạy và bị chặn sau `T588`).
  2. Mẫu phân rã mảng (`let [x, y] = a`) chưa có ở bất kỳ giai đoạn nào của compiler (`syntax`, `hir`, `resolve`, `types`, `mir/builder.ax`) và thậm chí chưa có trong `SPEC-02-grammar.md`, nhưng Scope và Acceptance của `T558l` lại yêu cầu gợi ý `let [x, y] = a` và kiểm tra số lần `Drop` qua mẫu mảng.
- **Quyết định:**
  1. Thêm `compiler/diag` vào `paths:` của `T558l` để `T558l` định nghĩa luôn `AX_MOVE_OUT_OF_PLACE` trong `compiler/diag/code.ax` (không cần đợi `T588` → `T589`); ghi chú ở `T589` và `spec/diagnostics.md` để dùng lại mã này.
  2. Tách phần mẫu phân rã mảng (`let [x, y] = a`, `AXS-GRM-097a`) và toàn bộ ma trận kiểm tra `Drop` cho mẫu mảng sang task nối tiếp **`T558s`** (gắn vào `T314`), đồng thời chuẩn hoá ngữ pháp `ArrayPat` trong `spec/SPEC-02-grammar.md`.
  3. Giữ `T558l` mở khoá ngay ở ưu tiên 10 để vá dứt điểm lỗ hổng an toàn bộ nhớ (double-drop sau `.await` và rò rỉ phần tử còn lại khi move theo chỉ số) bằng `AX_MOVE_OUT_OF_PLACE`, với thông báo gợi ý chỉ gồm các dạng hợp lệ hôm nay (`view(a[0])`, `a[0].clone()`, đúng REQ-OWNER-014).

## Decision & Rationale

### Blocker 1 — `AX_MOVE_OUT_OF_PLACE` missing in `compiler/diag/code.ax`
- **Option 1A (chosen):** Add `compiler/diag` to `T558l`'s `paths:` and have `T558l` introduce `AX_MOVE_OUT_OF_PLACE` in `compiler/diag/code.ax` (next free id after `350u32`, with `diag_code_name` and `diag_code_default_message`). `T589` already overlaps `T558l` on `compiler/own` and `compiler/mir/drop.ax`, so there is no loss of parallelism; `T589` and `spec/diagnostics.md` are updated to note that `T558l` defines the code first.
- **Option 1B (rejected):** Make `T558l` depend on `T589` (which depends on `T588`). Delays fixing an active safe-code double-drop/leak soundness bug behind two large `opus` tasks unnecessarily.

### Blocker 2 — Array destructuring patterns (`let [x, y] = a`) not implemented
- **Option 2A (chosen):** Rescope `T558l` to enforce `AX_MOVE_OUT_OF_PLACE` on indexed moves of droppable array elements, unify init/drop tracking across `compiler/own`, `compiler/mir/drop.ax`, and `compiler/mir/async_lower.ax`, and test drop counts on all valid array forms that exist today (whole-array moves, conditional moves, loops, nested arrays/structs/tuples, `Box` elements, `view(a[i])`, `a[i].clone()`, `Copy` fields, iteration by value, non-consuming closure calls, `.await`, cancelled futures, `--panic unwind`), with diagnostic help suggesting only currently valid spellings (`view(...)`, `.clone()`). Split array destructuring patterns (`let [x, y] = a`, `[a, ..]`, etc.) into follow-up task **`T558s`** (`depends: [T558l]`, wired into `T314`), which adds `PAT_ARRAY`/`HIR_PAT_ARRAY` across syntax/HIR/resolve/types/MIR/drop/async_lower, updates the `AX_MOVE_OUT_OF_PLACE` help text to also suggest `let [x, y] = a`, and runs the full per-element array-pattern drop-count matrix. Document `ArrayPat` (`AXS-GRM-097a`) in `spec/SPEC-02-grammar.md`.
- **Option 2B (rejected):** Create an array-pattern prerequisite task and block `T558l` on it. Leaves the safe-code double-drop/leak soundness bug open until a large cross-compiler syntax/typeck/MIR feature lands, even though the soundness fix does not depend on array patterns.

## Board & Validation Checks
- `taskctl.py lint` on `T558l`, `T558s`, `T314`, `T589`, `T593`
- `taskctl.py unblock T558l`
- `taskctl.py validate`
- `harness_check.py`
- `reqcov.py --strict`

## Files changed
- _workspaces/tasks/todo/T558l-e14-2-move-out-of-array-element-drops.md
- _workspaces/tasks/todo/T558s-e14-2-array-destructuring-patterns-and-element-drops.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T589-e14-6-reject-move-out-of-view.md
- _workspaces/tasks/todo/T593-e14-6-array-repeat-and-element-moves.md
- spec/SPEC-02-grammar.md
- spec/diagnostics.md
- _workspaces/reports/unblock-T558l.md
