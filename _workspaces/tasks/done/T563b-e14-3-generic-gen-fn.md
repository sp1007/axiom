---
id: T563b
title: E14.3 — A `gen fn` with generic parameters works
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T563a]
priority: 14
status: done
attempts: 1
paths: [compiler/mir, compiler/types/check, compiler/own_mir_verify, tests/run/generators, tests/ui/generators]
spec: [spec/SPEC-62-generators.md]
covers: []
started: 2026-12-31 03:43:41
finished: 2026-12-31 06:49:19
---
# T563b — E14.3 — A `gen fn` with generic parameters works

## Goal
SPEC-62 AXS-GEN-002 (1): generic parameters and `where` bounds of a `gen fn` obey the ordinary generic rules. T563 left them out: `for v in cnt<i32>(9, 3)` of
`gen fn cnt<T>(a: T, n: i32) -> Yield<i32>` ends in `AX_VERIFY_CALL_SIGNATURE: call destination type mismatch`, an internal message for a correct program (`check`, interp, native).
Program: `_workspaces/reports/review-muse-2026-12-31/gen_generic.ax`.

Read, not proved by a fix: `session_lower_async_item` and `session_own_mir_verify_fn` return early when the function has generic parameters, so no state machine exists for an instance.

## Scope
- Build the state layout, `next`, drop glue and ownership verification for each instance (monomorphized), not once per declaration.
- The ownership checks of a generic body run too; skipping them would let a double drop through.

## Acceptance
- [ ] `gen_generic.ax` and, in `tests/run/generators` (interp, native, native-O1, exact stdout): `T` = `i32` and a type with `Drop` in one program; the generator dropped after 0, 1, all yields drops each value once; `Yield<T>`; a bound `T: Trait` called in the body.
- [ ] `tests/ui/generators`: use after move and a view of a local across `yield` are rejected in a generic `gen fn`.
- [ ] `FIXED-POINT (O1) OK`; the task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T563b-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-31 created by the review of branch `muse` (`_workspaces/reports/review-muse-2026-12-31.md`)
- 2026-12-31 03:43:41 started (attempt 1) T563b-impl
- 2026-12-31 06:49:19 accepted by QA -> done
