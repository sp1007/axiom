# unblock-T563 — expand T563 paths for MIR Yield & generator lowering wiring

## Tóm tắt
T563 bị chặn vì `paths:` ban đầu chỉ liệt kê `[compiler/mir/gen_lower.ax, compiler/verify, compiler/interp, tests/mir/generators, tests/run/generators]`, thiếu các file MIR/session/own cần thiết để nối `HIR_EXPR_YIELD` (`gen fn`) vào pipeline MIR và gọi pass hạ bậc generator:
- `compiler/mir/mir.ax` (chưa có terminator `MIR_TERM_YIELD` / `yield_id` và `mir_print`/`mir_parse`),
- `compiler/mir/builder.ax` (chưa xử lý `HIR_EXPR_YIELD` và chưa unwrap `TY_COROUTINE` khi `(*func).is_gen`),
- `compiler/mir/mod.ax` (cần re-export `compiler.mir.gen_lower`),
- `compiler/own_mir_verify/session.ax` (cần gọi `mir_lower_gen_body` cho `(*it).is_gen`, tương tự `mir_lower_async_body`),
- `compiler/own/init.ax`, `compiler/own/cap.ax`, `compiler/mir/drop.ax` (xử lý `MIR_TERM_YIELD` trong các pass chạy trước hạ bậc và gỡ bỏ bypass tạm thời `body.async_lowered = true` từ T562 trong `compiler/own/init.ax`).

Quyết định: mở rộng `paths:` của T563 để bao gồm đúng các file trên và mở khóa T563 về `todo`. Đây là thiếu sót về phạm vi file (TYPE A), không đổi đặc tả hay yêu cầu, không cần ADR, và không xung đột với task `T783` đang chạy (`compiler/driver/pipeline.ax`, `compiler/README.md`, locks `compiler/driver/stages`, `compiler/syntax`, `compiler/hir`, `compiler/resolve`, `compiler/types`, `compiler/kernel`, `tests/perf/memory`).

## Decision
Classification: TYPE A (task path-declaration gap; no spec ambiguity, no ADR needed). `spec/SPEC-62-generators.md` (`AGEN-21..49`, `AMIR-38..48`) already specifies `MirTerminator.Yield` lowering, per-state `Drop` glue, and `Iterator<Item = T>` execution.

Options considered:
1. **Split a prerequisite task for `MIR_TERM_YIELD` + `builder.ax` + `session.ax` wiring.** Rejected: adding `MIR_TERM_YIELD` without `gen_lower.ax` produces unlowered MIR that cannot be verified/executed end-to-end (and would still require temporary bypasses). All of these files are small, cohesive MIR-layer wiring pieces directly belonging to T563's Goal ("lower `gen fn` MIR bodies (`MirTerminator.Yield`) into state-machine structs").
2. **Reuse `MIR_TERM_SUSPEND` instead of adding `MIR_TERM_YIELD`.** Rejected: `compiler/mir/async_lower.ax` scans specifically for `MIR_TERM_SUSPEND`, and `builder.ax` / `mod.ax` / `session.ax` would still be required outside T563's original `paths:`.
3. **Chosen: expand T563's `paths:` and unblock T563.** Added `compiler/mir/mir.ax`, `compiler/mir/builder.ax`, `compiler/mir/mod.ax`, `compiler/mir/drop.ax`, `compiler/own_mir_verify/session.ax`, `compiler/own/init.ax`, and `compiler/own/cap.ax` to T563's `paths:` (the latter two plus `drop.ax` are included proactively because `session.ax` runs `own/init.ax` and `own/cap.ax` before lowering, and `drop.ax` handles `MIR_TERM_SUSPEND` analogously, avoiding a second unblock cycle). Updated T563's `## Scope` to document the wiring explicitly.

Conflict check:
- Concurrent `doing` task `T783` owns `paths: [compiler/driver/pipeline.ax, compiler/README.md]` and `locks: [compiler/driver/stages, compiler/syntax, compiler/hir, compiler/resolve, compiler/types, compiler/kernel, tests/perf/memory]`. Zero overlap with T563's expanded `paths:`.
- No requirements changed (`covers:` preserved); `docs/` untouched; T224 stays deferred.

Checks:
- `python .claude/skills/axiom-tasks/scripts/taskctl.py lint _workspaces/tasks/todo/T563-e14-3-generator-mir-state-machine-drop-oracle.md` -> `OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py unblock T563` -> `unblocked T563`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` -> `OK (900 tasks)`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`

## Files changed
- _workspaces/tasks/todo/T563-e14-3-generator-mir-state-machine-drop-oracle.md
- _workspaces/reports/unblock-T563.md
