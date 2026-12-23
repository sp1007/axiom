# unblock-T528a — overlays of 4 GiB or more in COFF containers, no silent object-writer failure

## Tóm tắt
T528a bị chặn vì hai lỗi với địa chỉ từ 4 GiB trở lên: `--kind lib` lỗi mà không báo gì (F4), và `--kind dll` từ chối một DLL chỉ dùng overlay (F5).
- **T528a giữ nguyên, không tách.** Chỉ còn một vòng sửa ngắn trong `pipeline.ax` và `writer.ax`; nội dung sửa đã viết sẵn trong file task, kèm bảng mọi nơi gọi.
- **Quyết định chính (ADR-0065 D8):** overlay từ 4 GiB trở lên dùng được trong `.obj`, `.lib`, `.dll`. Mã máy dùng thẳng địa chỉ, không nơi nào tham chiếu symbol,
  nên bỏ symbol đó khỏi file COFF. Báo lỗi thay vì cho phép sẽ chặn chương trình đang chạy được ở HEAD.
- **Tìm thêm một lỗi cùng loại:** `coff_write_path_bytes` tạo file rỗng và báo thành công khi bộ ghi COFF từ chối. Sửa luôn trong vòng này.
- ADR-0065 ghi thêm giới hạn thật của Windows loader, quy tắc cho DLL, và địa chỉ trong JSON là chuỗi hex.
- **Task mới:** T528e (ưu tiên 13: file exe từ 95 section trở lên link được nhưng không chạy), T528f (thông báo lỗi nêu tên, địa chỉ và cách sửa),
  T558h (kiểm tra ràng buộc của impl generic khi dùng), T559c (trait cho mảng). T528b và T598 được bổ sung.
- Không yêu cầu nào bị bỏ. Chưa build compiler; vòng sửa cần build và chạy lại gate.

## Decision
TYPE B (clarifies ADR-0065 and SPEC-55; language semantics unchanged).

| Point | Options | Chosen |
|---|---|---|
| F5 and the overlay half of F4 | report 347 for such overlays; link DLLs from the `ObjModel`; leave out the symbol | Leave out the symbol when the container is COFF and nobody names it. 347 would refuse programs that HEAD builds and that work; the `ObjModel` route solves the DLL only and changes a second link path |
| F4 for placed items | add the check at two more call sites; one conversion function | One function `pipe_model_to_coff`, the only caller of `coff_write_to_buf` in the driver. It always reports a diagnostic when it returns false |
| Finish or split T528a | split F4/F5 into a new task; finish | Finish: two files, all callers listed, the rest is gated with 0 failures, and seven tasks wait for it |
| Pins in a DLL | drop `DYNAMIC_BASE` when there are pins; reject | Reject (D7) |
| Images without pins | extend T528a; new task | T528e, priority 13. It changes the layout of every image, so it needs its own identity test |
| Addresses in JSON | signed 64-bit numbers; unsigned kind; hex string | Hex string (D10); other integers become full 64-bit |
| Bounds of generic impls, arrays | one task; two | T558h (missing check, also for ordinary types; opus because it changes trait solving) and T559c (array impls, needs the const parameters of T598) |

## Checked for this decision
Programs run with `build-snap-T528a` and `build-snap-T558b` `axiomc2.exe`:
- The object of an overlay read and of `address_of(REG)` has no relocation (`objdump -t -r`). Its symbol is `__ax_static_<n>_REG`, so other languages do not use it either. A static initialiser with
  `address_of(REG)` is refused by comptime (`AX_CTM_RESOURCE_ESCAPE`), so data cannot name it.
- `--kind obj` and `--emit obj` report 347; `--kind lib` is silent (F4); `--kind dll` reports 347 for an overlay (F5).
- `inspect --emit=obj` ignores `@at` placement (not build mode), so it cannot fail in this way today; it still goes through the new function.
- Model-to-COFF conversions in `pipeline.ax`: six calls of `coff_write_to_buf` and two of `coff_write_path_bytes`, all in the table of the task file. Outside it: `import.ax` (the compiler's own runtime
  object) and the wrappers in `writer.ax`.
- `build -o nodir/x.{exe,obj,lib,dll}` ends with rc=1 and no output: T528f.
- `W<N>` with a derived `PartialEq` and an `N` without it passes `check` and fails to link: the defect is not limited to arrays, therefore T558h.
- `impl<T: PartialEq, const N: usize> PartialEq for [N]T` is accepted and never selected: T559c.

## Not verified
- The change for T528a is described, not built or tested. That the overlay symbol is never named rests on the programs above and on reading the emission order; if it is named, the result is 347, not a wrong image.
- T528e: whether every caller of `linker_assign_rvas` has the final section count was checked by reading for the two DLL writers only.
- The loader limits were measured by the engineer and QA on this Windows 11 only.

## Board
T528a unblocked (cycle 1). T528d depends += T528e, T528f. T313 += T528e, T528f. T314 += T558h, T559c. REQ-OWNER-014 maps to T589, T528f, T558h, T559c.
`taskctl lint` and `validate` OK (939 tasks), `harness_check.py` HARNESS OK, `reqcov.py --strict` COVERAGE OK.

## Files changed
- spec/decisions/ADR-0065-fixed-address-image-emission.md
- spec/SPEC-55-fixed-address-declarations.md
- spec/SPEC-27-separate-compilation-linker-v2.md
- spec/diagnostics.md
- spec/ROADMAP.md
- spec/requirements/OWNER.md
- spec/requirements/CATALOG.md
- _workspaces/tasks/todo/T528a-e13-6-freestanding-fixed-address-emission-format-bin.md
- _workspaces/tasks/todo/T528b-e13-6-attribute-integer-not-intrinsic-marker.md
- _workspaces/tasks/todo/T528d-e13-6-fixed-address-link-hygiene.md
- _workspaces/tasks/todo/T528e-e13-6-pe-loader-limits-without-pins.md
- _workspaces/tasks/todo/T528f-e13-6-failing-builds-name-item-address-remedy.md
- _workspaces/tasks/todo/T558h-e14-2-impl-bounds-checked-at-use.md
- _workspaces/tasks/todo/T559c-e14-2-array-trait-impls.md
- _workspaces/tasks/todo/T598-e14-6-const-generic-array-members.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/reports/unblock-T528a.md
