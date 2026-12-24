---
id: T558k
title: E14.2 — `build` repeats the move check on each concrete instance, as `run` does
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T528a, T558b]
priority: 10
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, tests/ui/instance_move_check, tests/run/instance_move_check]
spec: [spec/SPEC-10-ownership.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CORE-2177]
timeout_min: 180
started: 2026-12-24 07:46:56
finished: 2026-12-24 12:25:24
---
# T558k — E14.2 — `build` repeats the move check on each concrete instance, as `run` does

## Goal
`build` accepts programs that move a value twice in the default body of a trait method, and drops it twice; `run` rejects them (T591, third row). The 12 lines that close this are written and tested as part
of T558a. They stand on their own: `run` has made the same call on the same bodies all along. Committed alone they give safety now, and `compiler/driver/pipeline.ax` is free for T651b (Linux milestone M1).

## Scope
- **The code is already in the main tree**, uncommitted: one hunk in `pipe_build_item_body`, a comment and an `if` that calls `session_mark_body_copy_locals` and `own_check_init_only` before
  `backend_promote_const_aggregates`. Check that `git diff compiler/driver/pipeline.ax` shows this hunk and nothing else. Change only the task id in its comment (T558k).
- All other changes in `compiler/own`, `compiler/types`, `compiler/traits`, `compiler/mir` belong to T558a. Do not touch or list them. Build and test only in the snapshot, which holds HEAD plus this task's files.
- Write the tests. They must not depend on the `Copy` rules of T558a.

## Acceptance
- [ ] `tests/ui/instance_move_check` (`.test` with `build`, one also with `--low-memory`): a default body with `eat(u.v); eat(u.v);`, `u: H<R>`, called through an impl, is rejected with
  `AX_MOVE_USE_AFTER_MOVE`, exit 1 and no output file. With the compiler of HEAD the same program builds.
- [ ] `tests/run/instance_move_check` (interp, native, native-O1; exact stdout): valid default bodies and generic functions, one `drop` per value; `T = i32` used twice in a default body builds.
- [ ] A program that `build` accepted and now refuses is refused by `run` at HEAD too; the report lists the ones found. Known: a closure in a default body that passes a bare `T: Copy` by value and is called twice
  (`_workspaces/parked/T558a-round2/probes/limit_default_body_closure.ax`; ADR-0067 D6, solved by T599).
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS (exception for `b2_json_fmt_O1`: see T799b); self-build CPU time at most 2 % worse.
- [ ] The task gate passes; report `_workspaces/reports/T558k-report.md` with exact `## Files changed`.

## Out of scope
- `check` for default bodies and the capability checks (T591), the `Copy` rules (T558a), `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-24 created by architect (unblock-T558a cycle 2; ADR-0067 D1)
- 2026-12-24 07:46:56 started (attempt 1) T558k-impl
- 2026-12-24 12:25:24 accepted by QA -> done
