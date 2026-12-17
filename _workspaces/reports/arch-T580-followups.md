# Architect: T580 QA follow-ups

## Tóm tắt
- QA của T580 phát hiện formatter (`compiler/fmt`) bỏ mất dấu `comptime` của `if comptime`, và verifier AST không so sánh cờ này; chưa task nào mở sở hữu phần đó.
- Quyết định (TYPE A/B nhỏ): tạo T582 (axiom-frontend, sonnet) sửa printer + verify + test vàng; T314 (gate P14) và T555 (bộ conformance E14.1) phụ thuộc T582. T581 không phụ thuộc T582 vì không cần.
- Dấu xuống dòng sau `comptime`: không có quy tắc riêng, xử lý như header của `if` thường (ghi ở ADR-0062 D1a và SPEC-02 AXS-GRM-063a); ghi chú cũ "chỉ cho phép trong ngoặc" bị bỏ vì không thực thi được và không cần.
- Revisit: no.

## Decision
- Classification: TYPE B (clarification) for the newline rule, TYPE A task creation for the formatter gap.
- Options for the newline rule: (a) enforce "break only inside parentheses" (needs a parser special case, inconsistent with plain `if`, no spec source requires it); (b) record that no special rule exists (chosen: simplest, matches QA probe).
- Options for the formatter gap: (a) attach to a SPEC-101 formatter task (none open); (b) new task T582 (chosen), gate-wired to T314/T555 so no released formatter can rewrite `if comptime` into plain `if` before the P14 exit.

## Files changed
- _workspaces/tasks/todo/T582-e14-1-formatter-if-comptime-marker-and-verify.md
- _workspaces/tasks/todo/T314-phase-p14-gate-comptime-2-0-reflection-generators.md
- _workspaces/tasks/todo/T555-e14-1-comptime-partial-eval-conformance-suite.md
- spec/decisions/ADR-0062-if-comptime-surface.md
- spec/SPEC-02-grammar.md
- _workspaces/reports/arch-T580-followups.md
