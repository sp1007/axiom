# arch-T575 — P0 fix task for the T552 regression (Drop-typed static initializers)

## Tóm tắt
- Commit 76e63d69 (T552) làm hỏng `main`: hai test `run/static_items/*` không build được vì rào cản nâng giá trị
  comptime báo `AX_CTM_RESOURCE_ESCAPE` cho `static` có kiểu cài `Drop` nhưng giá trị chỉ là dữ liệu thuần;
  `link/dll/gnu_ld_run.test` hỏng theo.
- Nguyên nhân: `lift_check_at` (compiler/interp/interp.ax) từ chối mọi struct/enum/tuple/mảng có drop glue theo
  **kiểu**, trước khi duyệt giá trị. SPEC-60 AXS-CTM-011 không coi "có `Drop`" là rò rỉ tài nguyên; chỉ cấm heap còn sống,
  `mut_view`, view tới local comptime đã chết, con trỏ comptime, token quyền/handle tài nguyên.
- Quyết định: tính nâng được là thuộc tính của **giá trị** (duyệt cấu trúc, enum chỉ duyệt biến thể đang hoạt động);
  static không bao giờ bị drop; const mỗi lần dùng là một giá trị mới, drop theo luật thường. Rò rỉ thật vẫn báo lỗi.
- Tạo task T575 (P14, axiom-semantics, opus, ưu tiên 0) kèm test dương/âm; ghi 3 id vào baseline với nhãn
  `regression:T552 T575`; T575 xoá các dòng này khi sửa xong. Không cần ADR mới (spec đã đúng, code lệch spec).

## Classification
TYPE A implementation bug against an existing canonical rule (SPEC-60 AXS-CTM-011). No ADR: the spec text already
lists liftable aggregates as "recursively liftable" and does not include "type has drop glue" among forbidden escapes.

## Decision and options
- Option 1 (chosen): remove the type-level `mir_type_needs_drop_in` rejection; rely on the recursive value walk
  (non-null comptime pointer, `mut_view`, dead-local view already rejected); add explicit type-identity rejection for
  capability tokens / resource handles if the walk would otherwise accept them; walk only the active enum variant
  (also fixes T552-qa N1).
- Option 2 (rejected): special-case `static` only and keep the type-level check for `const`/`comptime` blocks — two
  rules for one barrier, and still over-conservative for owning enum variants.
- Option 3 (rejected): change the tests or SPEC-60 to forbid Drop-typed statics — semantic regression of tests that
  passed before T552 and contrary to the frozen model (statics are process-lifetime, never dropped).

## Board / baseline
- New task T575 (`new-id --phase P14`), priority 0, depends [], paths `compiler/interp`,
  `compiler/interp_opt/session.ax`, `tests/run/comptime`, `tests/ui/comptime`, `_workspaces/baseline-failures.txt`.
  The two static_items tests are deliberately not in `paths:` so they cannot be weakened. No overlap with the only
  doing task (T523: lir/target/obj/link/panic tests).
- Baseline: ids use the `axtest.py --list` spelling without mode suffix (the baseline compares by test id; all modes
  share a line): `run/static_items/basic_repros_and_counters.ax`, `run/static_items/qa_nested_atomic_drop_opt.ax`,
  `link/dll/gnu_ld_run.test`.
- fullrun-12 may find more T552 ids; they are admitted separately with their own evidence.
- `taskctl.py lint` OK, `validate` OK (873 tasks), `harness_check.py` HARNESS OK.

## Files changed
- _workspaces/tasks/todo/T575-fix-t552-drop-typed-static-init-resource-escape.md
- _workspaces/baseline-failures.txt
- _workspaces/reports/arch-T575.md
