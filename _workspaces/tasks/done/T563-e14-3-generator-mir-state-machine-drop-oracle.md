---
id: T563
title: E14.3 — Generator MIR state-machine lowering, per-state Drop cleanup & oracle (--interp) execution
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
effort: high
gate_model: opus
depends: [T562, T558, T558a, T558b]
priority: 13
timeout_min: 300
status: done
attempts: 1
paths: [compiler/mir, compiler/types, compiler/traits, compiler/hir, compiler/driver/pipeline.ax, compiler/own_mir_verify/session.ax, compiler/own, compiler/verify, compiler/interp, tests/mir/generators, tests/run/generators, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/drop/gen_drop_tests.py, tests/selfhost/interp/gen_interp_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/selfhost/lir/gen_lir_tests.py, tests/selfhost/mir/gen_mir_tests.py, tests/selfhost/opt/gen_opt_tests.py, tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py, tests/selfhost/verify/gen_verify_tests.py]
spec: [spec/SPEC-62-generators.md, tasks/0512, tasks/0539]
covers: [REQ-CORE-3008, REQ-CORE-3009, REQ-CORE-3010, REQ-CORE-3011, REQ-CORE-3012, REQ-CORE-3013, REQ-CORE-3014, REQ-CORE-3015, REQ-CORE-3016, REQ-CORE-3017, REQ-CORE-3018]
started: 2026-12-30 05:25:15
unblocks: 0
unblock_failures: 0
finished: 2026-12-30 06:17:30
---
# T563 — E14.3 — Generator MIR state-machine lowering, per-state Drop cleanup & oracle (--interp) execution

## Goal
Implement `compiler/mir/gen_lower.ax` to lower `gen fn` MIR bodies (`MirTerminator.Yield`) into zero-heap stack-allocatable state-machine structs implementing `Iterator<Item = T>` with per-state `Drop` glue, MIR verification (`compiler/verify`), and oracle (`--interp`) execution.

## Scope
- Wire `MIR_TERM_YIELD` (`compiler/mir/mir.ax`), `HIR_EXPR_YIELD` / `is_gen` MIR building (`compiler/mir/builder.ax`), `compiler.mir.gen_lower` module export (`compiler/mir/mod.ax`), `session.ax` generator lowering hook (`compiler/own_mir_verify/session.ax`), and `MIR_TERM_YIELD` handling / T562 unlowered-`gen` bypass cleanup (`compiler/own/init.ax`, and `compiler/own/cap.ax` / `compiler/mir/drop.ax` as needed).
- Lower each generator body in `compiler/mir/gen_lower.ax` into a state-machine ADT (`state_tag: u32`, parameters, and only locals live across `YieldPointId`s) and generate its `next(self: mut_view<Self>) -> Option<T>` MIR body using a `SwitchInt` dispatch table (`0` = unstarted, `1..K` = suspended at yield `k`, `u32.MAX` = completed/poisoned; `AGEN-21..44`, `AMIR-38..48`).
- Generate per-state `Drop` glue so dropping an in-progress generator at state `k` drops only the owned locals live in state `k` in reverse declaration order, and dropping an unstarted or completed generator drops only remaining live captures without double-drop (`AGEN-45..49`).
- Extend `compiler/verify` and `compiler/interp` to validate generator state transitions and execute generator state machines in `--interp` and native codegen.
- Register `compiler.mir.gen_lower` right after `compiler.mir.async_lower` in all 10 selfhost bundle generators that include `compiler.mir` (`tests/selfhost/{backend,driver,drop,interp,interp_opt,lir,mir,opt,own_mir_verify,verify}/gen_*_tests.py`).

## Acceptance
- [ ] MIR golden tests in `tests/mir/generators` verify state-machine struct synthesis, `SwitchInt` dispatch, minimal captured locals, and per-state `Drop` cleanup blocks.
- [ ] Differential (`--interp` and native) tests in `tests/run/generators` verify lazy start, multi-`yield` loops, early break/drop of a suspended generator with `Drop`-tracking locals, and terminal `None` after completion.
- [ ] Full test suite passes in the snapshot (`axiomc2.exe`) with `0 WEAK-NATIVE`.
- [ ] Report `_workspaces/reports/T563-report.md` with exact `## Files changed`.

## Out of scope
- Standard library `std.iter` generator combinators (`T564`).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14 (`P14-comptime-2-0-reflection-genera`). `bootstrap/axiom0` is frozen at tag `axiom0-frozen` (ROADMAP R3); all compiler and library changes live in `compiler/` and `std/`.
- Build and test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T563/build` and `python tools/axtest.py --compiler build-snap-T563/build/axiomc2.exe --exclude-requires axiom0-internal`).
- All Axiom source code and examples use canonical syntax (`axiom-syntax`): `=` for binding/assignment (no `:=`, no `var`), `.` for module/type paths (no `::`).

- **Restart (2026-12-22).** Work so far is in `_workspaces/parked/T563-wip/` (`gen_lower.ax`, tests, `t563-tracked.patch`, base
  `46a15557`). The patch no longer applies cleanly (`compiler/mir/mir.ax`, two generator scripts): merge it by hand; treat it as a
  draft, redesign what is wrong. Two problems are open:
  1. `g.next()` and `for x in g` on a `gen fn` result (`TY_COROUTINE`) fail type checking with `AX_TYPE_UNKNOWN_FIELD`. The files are
     now in `paths:`.
  2. Generator lowering computes live locals before `mir_drop_elaborate` inserts drops, so a local that is only dropped after a
     resume is not reloaded from the state struct (`r` in `gen_caller_drop_glue.ax`). Fix the cause (pass order, or liveness that
     counts scope-end drops), not this one case. Test: two `Drop` locals live across two yields, dropped at every state.

## Log
- 2026-11-03 02:22:30 created by T214 (P14 phase planning)
- 2026-12-20 11:16:53 started (attempt 1) T563-impl
- 2026-12-20 11:18:30 block: missing required paths: compiler/mir/builder.ax, compiler/mir/mir.ax, compiler/mir/mod.ax, compiler/own_mir_verify/session.ax, compiler/own/init.ax
- 2026-12-20 11:19:58 unblocked (cycle 1) 
- 2026-12-20 11:21:14 started (attempt 1) T563-impl
- 2026-12-20 11:29:13 block: missing paths tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py; stale untracked T557 file compiler/interp/exec/reflect.ax
- 2026-12-20 11:31:44 unblocked (cycle 2) 
- 2026-12-20 11:32:54 started (attempt 1) T563-impl
- 2026-12-20 13:16:53 block: compiler/types/* missing Iterator.next / for-loop resolution on TY_COROUTINE (AX_TYPE_UNKNOWN_FIELD) outside T563 paths; T783 currently locks compiler/types
- 2026-12-20 13:16:57 parked: unblock cap reached (unblocks=2, failed unblock agents=0); needs the owner
- 2026-12-22 architect (unblock-T558 cycle 2, ADR-0066): depends += T558, whose uncommitted edits are in files this task also owns or locks
- 2026-12-22 14:05:05 unblocked (owner-approved cycle 0) owner 2026-12-22: retry on opus, effort high; paths widened
- 2026-12-30 commit e490493d ("arch: open T588y") had committed 12 files of this task's unfinished work without
  `compiler/mir/gen_lower.ax`, which broke both CI bootstraps (KeyError compiler.mir.gen_lower). They were taken out
  again; that version stays readable with `git show e490493d -- compiler tests/selfhost`.
- 2026-12-30 05:25:15 started (attempt 1) T563-impl
- 2026-12-30 06:17:30 accepted by QA -> done
