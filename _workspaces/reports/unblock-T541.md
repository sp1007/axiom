# Unblock T541 — extern import name vs Axiom method symbol

## Tóm tắt
T541 bị chặn vì nguyên nhân gốc nằm ở `compiler/mir/builder.ax` (`mb_dedup_mono_names` không đếm các hàm `extern`
nhập từ DLL, nên một method Axiom duy nhất tên `bind`/`shutdown` giữ nguyên ký hiệu trần và trùng với import của
ws2_32). File này không thuộc `paths`/`locks` của T541 và đang được T464 (đang chạy, sở hữu `compiler/mir`) sửa dở.
Quyết định: thêm `compiler/mir/builder.ax` vào `locks:` của T541 và cho T541 phụ thuộc T464 (`depends: [T464]`),
để T541 chỉ chạy lại sau khi T464 đã được accept và commit — tránh việc commit của T541 cuốn theo phần sửa dở của
T464. Thêm ghi chú tiếp tục trỏ tới bản vá đã kiểm chứng trong báo cáo T541. Việc gỡ workaround `GetProcAddress`
trong `std/sys/windows/iocp.ax` vẫn trong phạm vi. Đây là thay đổi sắp xếp thứ tự (TYPE A), không có quyết định
thiết kế mới nên không cần ADR: quy tắc "chỉ `extern`/`@no_mangle` sở hữu tên nguyên văn" đã ghi trong task.

## Classification
TYPE A (implementation / scheduling). The symbol rule was already decided in the task (architect triage 2026-11-25);
the engineer's root-cause analysis and patch conform to it. No ADR.

## Options considered
1. **Add `compiler/mir/builder.ax` to locks only.** The scheduler keeps paths/locks disjoint, so T541 waits while
   T464 is `doing`. Risk: if T464 is blocked/requeued while its edits to `builder.ax` stay uncommitted in the tree,
   T541 could start, edit the same dirty file, and `taskctl accept T541` would commit T464's half-done work.
2. **Locks + `depends: [T464]`** (chosen). Same serialisation, plus T541 starts only after T464's work is committed;
   the patch is then applied to a clean, committed `builder.ax`. Cost: T541 (priority 160, not on a critical path)
   waits for T464 to finish — acceptable.
3. Fix elsewhere (rename after MIR build, linker-side rewrite) — rejected by the engineer with evidence (no effect /
   cannot distinguish the two bare symbols); it would be a hack against the Rule.
4. Hand the 6-line patch to T464 — rejected: unrelated scope (SIMD), would muddle T464's gate and acceptance.

## Decision
Option 2. T541 front-matter: `depends: [T464]`, `locks:` gains `compiler/mir/builder.ax`. Added a "Resume note"
section: re-read `mb_dedup_mono_names` on HEAD, apply the verified patch from `_workspaces/reports/T541-report.md`,
keep the existing test, remove the iocp.ax workaround in the same change, gate includes `compiler/mir` selfhost
groups. Owner/model unchanged (axiom-backend, sonnet): the patch is small and test-verifiable.

## Board checks
- `taskctl.py unblock T541` → `unblocked T541` (status todo, cycle 1)
- `taskctl.py lint` OK; `taskctl.py validate` OK (798 tasks); `harness_check.py` HARNESS OK (existing optional-hook
  warning only); `reqcov.py --strict` COVERAGE OK, gaps 0.

## Risk
Low. If T464 stalls for long, T541 stalls with it; the iocp.ax workaround keeps std working meanwhile.

## Files changed
- _workspaces/tasks/doing/T541-fix-extern-import-name-collides-with-axiom-method-symbol.md
- _workspaces/tasks/todo/T541-fix-extern-import-name-collides-with-axiom-method-symbol.md
- _workspaces/reports/unblock-T541.md
