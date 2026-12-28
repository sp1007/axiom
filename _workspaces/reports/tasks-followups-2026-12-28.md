# Follow-ups of T559, T066 and T588 filed on the board (2026-12-28)

## Tóm tắt
- T559e (mới): phương thức sinh bởi `@derive` (Debug, Default, Serialize, Deserialize) phải gọi qua trait; sửa hai thông báo lỗi derive. T599e phụ thuộc task này.
- T066e nhận thêm hai thông báo lỗi liên kết. SPEC-80 ghi thêm: từ chối `SHT_REL`/`SHT_CREL`; `_Alignas` trong struct packed theo GCC (truyền qua thanh ghi).
- T799v nhận thêm `build_scaling.test` (-O0) từng trượt khi máy bận.
- T799w (mới, ưu tiên 9, chạy một mình): giảm bộ nhớ tự dựng `-O1` từ khoảng 1007 MB xuống tối đa 900 MB (trần 1024 MB).
- Không build, không chạy test, không commit. Phép phân loại struct `_Alignas` trong packed chưa được thử trong Axiom (chỉ đọc code `compiler/abi/sysv64.ax`).

## Decisions
| Item | Result |
|---|---|
| 1-3 | T559e; T599e depends on it. T559d does not cover item 3 (it is about helper type names written by the generator). |
| 4, 6 | SPEC-80 AXS-ELFS-058 and AXS-ELFS-013 amended (clarification of what the code does; no ADR). |
| 5 | T066e scope and acceptance extended. |
| 7 | T799v scope and acceptance extended. |
| 8 | No existing task lowers the B5 peak (T799b is `b2`, T799f/T799i are CPU time): T799w, depends on T588 and T790. |

## Checks
`taskctl.py lint` on the five task files OK; `taskctl.py validate` OK (1012 tasks); `reqcov.py --strict` COVERAGE OK, gaps 0. `harness_check.py` left to the orchestrator.

## Files changed
- _workspaces/tasks/todo/T559e-e14-2-derived-members-call-the-trait.md
- _workspaces/tasks/todo/T799w-e18-8-self-build-o1-memory-headroom.md
- _workspaces/tasks/todo/T599e-e14-6-method-lookup-tiers.md
- _workspaces/tasks/todo/T066e-e16-9-c-objects-constructors-weak-common.md
- _workspaces/tasks/todo/T799v-e18-8-build-scaling-o1-ratio.md
- spec/SPEC-80-linux-x86-64-elf-static.md
- _workspaces/reports/tasks-followups-2026-12-28.md
