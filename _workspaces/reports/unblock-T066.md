# Unblock T066 (blocked after QA round 2)

## Tóm tắt

- Cả ba lỗi QA nêu đều đúng và đều thuộc T066 (nối với file object của C). Không tách task: sửa thêm một vòng (Round 3) trên phần code đang có.
- Struct `@repr(packed)`: chỉ đi qua bộ nhớ khi có trường nằm lệch căn chỉnh tự nhiên của nó, giống clang và GCC.
- `.bss` của file C: lấy đúng kích thước ghi trong file object. Căn chỉnh 128 đến 8192 byte: bổ sung vào bảng mã trong `compiler/obj/coff.ax`; lớn hơn 8192 thì báo lỗi.
  File do Axiom tự sinh chỉ dùng căn chỉnh tối đa 16 nên output Windows không đổi.
- Hàm khởi tạo (constructor) và ifunc của C: báo lỗi `AX_LINK_BAD_OBJECT` nêu tên file và cách sửa, không âm thầm bỏ qua.
- SPEC-80 đã sửa theo báo cáo và góp ý của QA. Test `qa_t442_obj_link_driver_bounds` (hỏng sẵn ở HEAD) đã vào baseline, giao cho T442a.

- Task mới T066e (sau): constructor của C trên đích Windows hiện cũng bị bỏ qua âm thầm; symbol weak/common; tên file `.o`/`.a` trên Linux. T652 chờ T066e.

## Decision

One more fix round on the same uncommitted code. No split: the three findings are all about C objects, which is what T066 delivers, and each fix is small.
The causes given by QA were checked in the code and are right.

| Finding | Options | Chosen |
|---|---|---|
| Packed struct | per-field check of the offset / keep `MEMORY` and amend the spec | Check at each leaf; the ABI is defined by C, not by us |
| `.bss` size | `ObjModel` field / local symbol with `sh_size` in the loader / change in `compiler/link` | Local symbol: no change of the model or the linker |
| Alignment 128+ | extend `coff_align_flag` / carry the value beside the flags | Extend the table. The linker and the ELF layout already read codes up to 16, and all sections that Axiom creates have alignment 16 or less, so Windows output stays equal |
| Constructors, ifuncs | support / refuse | Refuse by section type and symbol type. Any other unknown loaded section is refused too, so the next such feature is not lost silently |

`paths:` of T066 gains `compiler/obj/coff.ax` and `tests/selfhost/obj/qa_obj_model.ax.in` (it asserts today that 128 has no flag). No overlap with T588 or T559.

SPEC-80: AXS-ELFS-011, -013, -020, -055, -058 and the summary, from T066-report.md with QA's corrections. -058 also states that size and alignment of loaded sections are kept.

T066e is new because the same silent loss of constructors exists on the Windows target at HEAD, which needs `compiler/link` and is not a regression of T066.

## Checks

`taskctl.py lint` and `validate`: OK (1010 tasks). `reqcov.py --strict`: COVERAGE OK. `harness_check.py` not run (left to the orchestrator). Nothing was built or run; the causes come from reading the code.

## Files changed

- _workspaces/reports/unblock-T066.md
- _workspaces/baseline-failures.txt
- _workspaces/tasks/todo/T066-linux-x86-64-sysv-abi-elf64-writer-static-elf-link.md
- _workspaces/tasks/todo/T066e-e16-9-c-objects-constructors-weak-common.md
- _workspaces/tasks/todo/T442a-obj-link-driver-diff-native-exit-103.md
- _workspaces/tasks/todo/T652-e16-9-linux-x86-64-static-elf-conformance.md
- spec/SPEC-80-linux-x86-64-elf-static.md
