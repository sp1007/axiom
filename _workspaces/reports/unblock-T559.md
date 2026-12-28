# Unblock T559 (after QA round 2)

## Tóm tắt
- T559 làm tiếp một vòng sửa trên code hiện có, không tách task: hai lỗi G và H đều nhỏ và đều thuộc file của T559.
- G: `i128`/`u128` (và `never`) mang cờ 128 trong AST. Ngoài việc che cờ khi so sánh, biểu thức sinh ra cũng phải mang cờ đó; nếu không sẽ gặp `AX_NAME_UNRESOLVED`. Đã đọc các chỗ so sánh kind khác trong hai file derive: không còn chỗ nào sai.
- H: QA đoán đúng nguyên nhân. Ký hiệu của item trait khác ký hiệu mà đường dẫn trait trong impl mang theo, nên impl viết tay không bao giờ khớp. Cách sửa: nhận diện `Default` theo module định nghĩa, không theo tên; nhờ đó trait `Default` của người dùng cũng không bị nhận nhầm.
- SPEC-61 và bảng mã lỗi được bổ sung định dạng văn bản của Serialize/Deserialize và các điều kiện với thành viên, theo báo cáo T559.
- Bốn task mới cho lỗi đã có từ trước: T588a (ghi qua `view`, biến không `mut`, guard) và T588b (`Drop` của enum không được gọi) là lỗi an toàn bộ nhớ, ưu tiên 11; T588c (chương trình đúng bị từ chối) và T559d (`@derive` không cần import kiểu phụ trợ).
- `qa_obj_link_driver_diff.ax` đã có trong baseline và có task T442a; ghi chú của QA về điểm này là nhầm.
- Chưa build hay chạy test; các nhận định trên dựa vào đọc code.

## Decision
| Option | Judgement |
|---|---|
| Fix round on the same code | chosen: two local causes, everything else verified |
| Split G and H into a new task | rejected: G compiles to an endless loop, H refuses valid programs; both belong to T559's own code |
| H: match by trait name only | rejected: a user trait named `Default` would satisfy the bound |

Evidence for H: `compiler/traits/solver.ax`, comment of `find_trait_item`: "A trait path never carries the HIR trait item's own symbol".
Evidence for G: the resolver handles only unflagged `TYPE_PATH` / `EXPR_PATH`; `lower_path_into` maps the names `i128`, `u128` and `never` itself.

## Not filed
- Derived `Debug` / `Serialize` / `Deserialize` for floats, arrays and tuples: a clean `AX_DERIVE_FIELD_BOUND` today; a feature, not a defect.
- `Str` values of `DeriveReader` are not tied to the buffer by the borrow checker, as with other raw-pointer APIs.
- Stage-1 stub list out of date: T588 changes `tests/perf/memory/stage1_stubs.txt`.

## Files changed
- _workspaces/reports/unblock-T559.md
- _workspaces/tasks/todo/T559-e14-2-std-reflect-and-derive-debug-eq-hash-serialize.md
- _workspaces/tasks/todo/T559d-e14-2-derive-needs-no-helper-imports.md
- _workspaces/tasks/todo/T588a-e14-6-writes-through-read-only-places-and-guards.md
- _workspaces/tasks/todo/T588b-e14-6-drop-of-an-enum-is-called.md
- _workspaces/tasks/todo/T588c-e14-6-views-of-temporaries-and-subslices.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- spec/ROADMAP.md
- spec/SPEC-61-reflection-derive.md
- spec/diagnostics.md
