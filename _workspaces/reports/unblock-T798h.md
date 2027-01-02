# Unblock T798h

## Tóm tắt
T798h bị chặn do thiếu quyền sửa (`locks:`) cho 4 tệp dùng chung phát sinh khi tách phụ thuộc `compiler/opt/sroa/mod.ax` khỏi `passmgr`/`effects`/`escape` (theo ADR-0072 Wave 1a) và nối cờ `--opt-remarks` / `--emit=opt-stats` vào `axiomc build -O2`:
- `compiler/driver/opts.ax` và `compiler/driver/pipeline.ax` (để thêm và truyền cờ `--opt-remarks` / `--emit=opt-stats` vào `compiler/driver/stages/objemit.ax`).
- `tests/opt2/opt2_sroa_inline_probe.ax.in` và `tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_probe.ax.in` (để cập nhật 3 dòng `use` của các wrapper `PassManager`/`Escape` sau khi chuyển chúng từ `compiler/opt/sroa/mod.ax` sang `compiler/opt/inline/mod.ax`).

Đã kiểm tra xung đột với hai task đang chạy song song (`T461d` trên `std/math` và `T558h` trên `compiler/traits`, `compiler/types/check`) — không có tệp nào trùng lắp. Đã thêm cả 4 tệp vào `locks:` của `T798h`, chạy `taskctl.py unblock T798h`, và xác nhận `taskctl.py lint`, `taskctl.py validate` (`OK (1108 tasks)`) đạt; `harness_check.py` không có lỗi nào liên quan đến `T798h` (chỉ có 2 lỗi tồn tại sẵn không liên quan ở `T559y`/`T559z`: thiếu mục `Acceptance`).

## Decision
**Type:** TYPE A/board scope adjustment (no semantic or spec change; ADR-0072 Wave 1a already assigns `sroa` connection + `--opt-remarks`/`--emit=opt-stats` to T798h).

**Options considered:**
1. **Add the 4 shared files to `locks:` of `T798h` and unblock (chosen):** Keeps `compiler/opt/sroa/mod.ax` decoupled from `passmgr`/`effects`/`escape` (satisfying `tools/reachcheck.py` and the `900 MB` `T799w` self-build memory cap), preserves both P15 probe tests by updating their 3 wrapper imports, and lets `T798h` wire `--opt-remarks` / `--emit=opt-stats` cleanly through `DriverOpts` and `PipeCtx`. Zero conflict with active `doing/` tasks (`T461d`, `T558h`).
2. **Split CLI flag wiring or probe updates into a separate prerequisite task:** Unnecessary churn for 4 minimal shared-file edits that directly serve T798h's existing ADR-0072 acceptance criteria.

## Files changed
- _workspaces/tasks/todo/T798h-e18-8-small-float-structs-in-registers.md
