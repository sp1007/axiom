# T504d report — hosted native limits of `@addr(<expr>) fn` (`ADR-0055`, `SPEC-50 AXS-UNS-026..027`, retiring task `T504g`)

## Tóm tắt
Đã ban hành `ADR-0055` (`spec/decisions/ADR-0055-hosted-addr-fn-limits.md`) và cập nhật `spec/SPEC-50-unsafe-ub-ffi.md`
(`AXS-UNS-023(c)`, `AXS-UNS-025` mục 2, bổ sung hai quy tắc mới `AXS-UNS-026` và `AXS-UNS-027`, không đánh số lại bất kỳ
mã quy tắc sẵn có nào):
- **D1 (`AXS-UNS-026`, người gọi ngoại lai):** Trên `--profile hosted`, hàm `@addr(<expr>) fn` đặt tại địa chỉ `[A, A + 11]`
  không thể chứa trampoline thực thi 12 byte (trong `.text`/`.rdata` chỉ đọc, trang dữ liệu `.data`/`.bss`/stack/heap
  không thực thi theo W^X/DEP, hoặc đuôi chưa commit của khối cấp phát 64 KiB của module) chỉ gọi được từ mã Axiom (nhờ
  chuyển hướng gián tiếp trước `CALL`); truyền địa chỉ đó cho hàm ngoại lai (C/DLL/OS callback) gọi là hành vi bất định
  (`UB-11`). Trên `--profile freestanding` / `kernel` / `system` (`E13.6`, `T528`), mã máy phát thẳng vào phân đoạn ghim
  VMA `.at.text.<sym>` nên giới hạn này không tồn tại.
- **D2 (`AXS-UNS-027`, hàm `@addr`/`@at` trong khởi tạo `static`/`const`):** Ghi nhận là giới hạn bootstrap tạm thời của
  `--profile hosted` (`BOOTSTRAP-SHORTCUT(T504g)`) và tạo task thu hồi **`T504g`** trong `P13` (gắn vào `depends` của
  cổng `T313`) để relocate các ô hàm `@addr`/`@at` trong `static` và `const` qua địa chỉ đã đặt `A` lúc khởi động module
  (kèm cài đặt trampoline/bảng chuyển hướng và đồng bộ `const` `TY_FN` trên `--interp`), khôi phục `INV-ORACLE-002` trước
  cổng `T313`.

## Summary
- Reserved `ADR-0055` atomically via `taskctl.py adr-next hosted-addr-fn-limits` and wrote
  `spec/decisions/ADR-0055-hosted-addr-fn-limits.md` (Type B, `Revisit: no`, with Vietnamese `## Tóm tắt`, `Context`,
  `Options`, `Decision`, `Consequences`, and `Sources`).
- Updated `spec/SPEC-50-unsafe-ub-ffi.md` without renumbering any existing `AXS-UNS-*` rule ID:
  - Added `AXS-UNS-026` (D1: hosted native foreign-caller restriction when `[A, A + 11]` cannot host a 12-byte executable
    trampoline; cross-referenced from `UB-11`, `AXS-UNS-023(c)`, and `AXS-UNS-025` rule 2; does not apply to freestanding
    pinned-VMA `.at.text.<sym>` sections in `T528`).
  - Added `AXS-UNS-027` (D2: hosted bootstrap limit `BOOTSTRAP-SHORTCUT(T504g)` on defined `@addr`/`@at` `fn` values in
    scalar/aggregate `static` and `const` initialisers; cross-referenced from `AXS-UNS-023(c)` and `AXS-UNS-025` rule 2).
  - Updated `Consolidates`, `## Tóm tắt`, section 3 heading (`AXS-UNS-020`..`027`), `AXS-UNS-053` (`REQ-OWNER-008` row),
    and `## Sources`. No new diagnostic code or `spec/invariants.md` block was needed.
- Filed retiring task `_workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md`
  (`owner: axiom-backend`, `model: opus`, `gate_model: sonnet`, `priority: 156`, `depends: [T504a, T504c, T504d, T504f]`,
  `covers: [REQ-OWNER-008]`, including ADR-0054 D3 companion sub-directory locks) and added `T504d, T504g` to `T313`'s
  `depends:`.
- Zero edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or `compiler/`.

## Files changed
- spec/decisions/ADR-0055-hosted-addr-fn-limits.md
- spec/SPEC-50-unsafe-ub-ffi.md
- _workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md
- _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md
- _workspaces/reports/T504d-report.md

## Tests
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md _workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md` -> `OK` (`exit 0`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` -> `OK (828 tasks)` (`exit 0`)
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict` -> `requirements: 32309 ... gaps: 0 / COVERAGE OK` (`exit 0`)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504d` -> `0 REFUSED` (`exit 0`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK` (`exit 0`)
- `python tools/archcheck.py` -> `archcheck: 252 files scanned, 0 violations` (`exit 0`)

## Spec deviations
none (`ADR-0055` resolves `T504a-QA` follow-up 2 and `T505-QA` F-2 directly in `SPEC-50`).

## Follow-ups
- `T504g` (already filed on the board in `_workspaces/tasks/todo/` and added to `T313`'s `depends:`): retires the hosted
  `static`/`const` initialiser bootstrap limit (`AXS-UNS-027`).

STATUS: COMPLETE round=0
