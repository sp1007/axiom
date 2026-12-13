# Unblock T514i

## Tóm tắt
T514i bị chặn trước khi sửa mã nguồn vì việc tăng `EXPLAIN_REGISTRY_COUNT` từ `39` lên `40` làm thay đổi stdout (`entries=40`) của hai probe và đòi hỏi cập nhật hai tệp oracle Python (`tests/run/diag_ux2/diag_ux2_oracle.py:34` và `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py:42`) cùng tài liệu `tests/conformance/p19/e19_4_diagnostics_ai/README.md:20`, cả ba đều nằm ngoài `paths:` của T514i.
Qua rà soát toàn bộ repo (`compiler/`, `tests/`, `tools/`, `spec/`), không còn tệp nào khác ghim giá trị `EXPLAIN_REGISTRY_COUNT` trực tiếp (`qa_t497_oracle.py` chỉ kiểm tra `count_ok=true`, còn `explain_registry_and_transactional_fix_convergence.ax` là fixture độc lập tự in `entries=37` và không import `compiler.diag.explain`), đồng thời không có task nào khác đang sở hữu 3 tệp này.
Đã mở rộng `paths:`, cập nhật `Scope`/`Acceptance`/`Notes` của T514i để bao phủ đủ cả hai tệp oracle Python và `README.md`, và chạy `taskctl.py unblock T514i`, `taskctl.py lint`, `taskctl.py validate`, `harness_check.py` đều đạt (`OK` / `HARNESS OK`).

## Decision & Rationale
- **Classification:** Board hygiene / missing `paths:` on T514i (no spec change, no ADR needed).
- **Options considered:**
  1. **Extend T514i `paths:` (chosen):** Add `tests/run/diag_ux2/diag_ux2_oracle.py`, `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py`, and `tests/conformance/p19/e19_4_diagnostics_ai/README.md` to T514i's `paths:` and update its `Scope`, `Acceptance`, and `Notes`. Zero overlap with any other active/todo/doing task; keeps the registry count bump atomic with all its test pins.
  2. **Split oracle updates into a follow-up task (rejected):** Impossible to keep T514i green because `diag_ux2.test` and `e19_4_diagnostics_ai_oracle.test` fail immediately when `EXPLAIN_REGISTRY_COUNT` changes from 39 to 40.
- **Repo-wide audit:**
  - Executable files pinning live `EXPLAIN_REGISTRY_COUNT == 39`:
    - `compiler/diag/explain/mod.ax:148` (already in `paths:`)
    - `tests/run/diag_ux2/diag_ux2_probe.ax.in:472` (already in `paths:`)
    - `tests/run/diag_ux2/qa_t497_probe.ax.in:86` (already in `paths:`)
    - `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in:382` (already in `paths:`)
    - `tests/run/diag_ux2/diag_ux2_oracle.py:34` (added to `paths:`)
    - `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py:42` (added to `paths:`)
  - Non-executable prose updated alongside:
    - `tests/conformance/p19/e19_4_diagnostics_ai/README.md:20` (added to `paths:`)
  - Verified NOT pinning live count:
    - `tests/run/diag_ux2/qa_t497_oracle.py` (checks `count_ok=true`, no numeric literal)
    - `tests/conformance/p19/e19_4_diagnostics_ai/explain_registry_and_transactional_fix_convergence.ax` + `.stdout` (standalone fixture, does not import `compiler.diag.explain`)
    - `tests/selfhost/diag/` & `tests/selfhost/bundles.py` (no count pin)

## Validation
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T514i` → `unblocked T514i`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T514i-e13-3-explain-entry-dma-active-conflict.md` → `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` → `OK (870 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK`

## Files changed
- _workspaces/tasks/todo/T514i-e13-3-explain-entry-dma-active-conflict.md
- _workspaces/reports/unblock-T514i.md
