# T504d QA report (`round=0`)

VERDICT: PASS round=0

## Tóm tắt
Kiểm tra độc lập cho `T504d` (`ADR-0055`, `SPEC-50 AXS-UNS-026..027`, task thu hồi `T504g`, cập nhật `depends:` của `T313`) trên snapshot cô lập `build-snap-T504d/` (HEAD `7908380`):
- `spec/decisions/ADR-0055-hosted-addr-fn-limits.md` có đầy đủ `## Tóm tắt` tiếng Việt chính xác, `Context`, `Options`, `Decision`, `Consequences`, và `Sources`.
- `spec/SPEC-50-unsafe-ub-ffi.md` bổ sung chuẩn hóa hai quy tắc mới `AXS-UNS-026` (giới hạn người gọi ngoại lai với hàm đặt địa chỉ không chứa trampoline trên `--profile hosted`, dẫn chiếu từ `UB-11`, `AXS-UNS-023(c)`, `AXS-UNS-025` mục 2) và `AXS-UNS-027` (giới hạn bootstrap tạm thời `BOOTSTRAP-SHORTCUT(T504g)` đối với giá trị `fn` đặt địa chỉ trong khởi tạo `static`/`const`); **không** đánh số lại bất kỳ quy tắc sẵn có nào.
- `_workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md` hợp lệ (`taskctl.py lint` OK), có `paths`/`locks`/`depends` đầy đủ (kèm các khóa thư mục con theo ADR-0054 D3), và `T313` đã thêm `T504d, T504g` vào `depends:`.
- Không có chỉnh sửa nào tới `compiler/`, `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, hay bundle sinh tự động.
- Toàn bộ kiểm tra bảng task, độ phủ yêu cầu, kiến trúc và harness đều đạt.

## Audit findings
1. **ADR-0055 (`build-snap-T504d/spec/decisions/ADR-0055-hosted-addr-fn-limits.md`):**
   - Structure verified: `## Tóm tắt` (Vietnamese), `## Context`, `## Options` (D1 & D2 with rejected alternatives and chosen options), `## Decision`, `## Consequences`, `## Sources`.
   - Accurately captures both `T504a-qa.md` follow-up 2 / `T505-qa.md` F-2 items and aligns with `compiler/lir/builder.ax`, `compiler/backend/session.ax`, and `compiler/mir/builder.ax`.
2. **`SPEC-50` (`build-snap-T504d/spec/SPEC-50-unsafe-ub-ffi.md`):**
   - `AXS-UNS-026` and `AXS-UNS-027` added cleanly under Section 3 (`AXS-UNS-020`..`027`).
   - Zero existing `AXS-UNS-*` rule IDs renumbered.
   - Cross-references in `Consolidates`, `## Tóm tắt`, `UB-11` (`AXS-UNS-015`), `AXS-UNS-023(c)`, `AXS-UNS-025` rule 2, `AXS-UNS-053` (`REQ-OWNER-008` row), and `## Sources` verified accurate.
3. **Retiring task `T504g` & `T313`:**
   - `_workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md`: valid frontmatter (`owner: axiom-backend`, `model: opus`, `gate_model: sonnet`, `priority: 156`, `depends: [T504a, T504c, T504d, T504f]`, `covers: [REQ-OWNER-008]`), valid `paths`/`locks` (including ADR-0054 D3 companion locks), clear acceptance criteria.
   - `_workspaces/tasks/todo/T313-phase-p13-gate-low-level-systems-unsafe-freestanding-securit.md`: `depends:` updated with `T504d, T504g`.
4. **Scope hygiene:**
   - Zero edits to `compiler/`, `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated bundles in `T504d` (`taskctl.py changes T504d` stages only the 5 T504d files).

## Checks run
- In `build-snap-T504d/`:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T504g-retire-hosted-placed-fn-static-const-initialiser-limit.md` -> `OK` (`exit 0`)
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` -> `OK (828 tasks)` (`exit 0`)
  - `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict` -> `requirements: 32309 ... gaps: 0 / COVERAGE OK` (`exit 0`)
  - `python tools/archcheck.py` -> `archcheck: 252 files scanned, 0 violations` (`exit 0`)
- In main repo root:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504d` -> `0 REFUSED` (`exit 0`, 5 staged files)
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK` (`exit 0`)

## Files changed
(none)
