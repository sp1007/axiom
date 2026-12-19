---
id: T536a
title: Fix — native async fn that panics after .await drops none of its state-resident locals (async lowering cleanup under unwind)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T536]
priority: 30
status: done
attempts: 1
paths: [compiler/mir/async_lower.ax, compiler/mir/drop.ax, tests/std/async/panic_after_await]
locks: [compiler/interp/interp.ax]
spec: [spec/decisions/ADR-0063-async-task-panic-payload-accessor.md, spec/SPEC-34-executors-fibers.md, spec/SPEC-33-async.md, spec/SPEC-54-panic-unwinding.md, spec/SPEC-12-drop.md, _workspaces/reports/T536-report.md]
covers: [REQ-ASY-019]
started: 2026-12-20 02:02:57
finished: 2026-12-20 04:46:46
---
# T536a — Drop the state-resident locals of an `async fn` when its `poll` unwinds

## Goal
When the generated `poll` of an `async fn` panics under `--panic unwind` after at least one `.await`, every
initialized local stored in the state machine (live across an await, or created after it) is dropped exactly once,
in reverse declaration order, and the future ends in `STATE_PANICKED` so that dropping it afterwards drops nothing
again (SPEC-34 AXS-EXEC-007 item 2 "drops initialized task-local resources", SPEC-54 drop-on-unwind). Today native
O0/O1 drops only the callee frame's locals (`drop inner`); `drop after-await` and `drop across-await` never print.
Found by T536 (report Follow-up 2).

Repro (spawned with `LocalExecutor.spawn_local(worker(2147483647i32))`, `Noisy` prints its name in `drop`; expected
`... drop inner\ndrop after-await\ndrop across-await\nsurvivor done\n...`):

```
pub async fn worker(start: i32) -> i64 {
    let held = Noisy { name: "across-await" };
    yield_now().await;
    let later = Noisy { name: "after-await" };
    let _ = later.name;
    let _ = held.name;
    let one: i32 = 1i32;
    (start + one) as i64
}
```

## Scope
- Find the root cause in async lowering (`compiler/mir/async_lower.ax`): the unwind (cleanup) edges of the resumed
  `poll` body must drop the state-resident locals that are initialized at the panic point, and set the state to
  `STATE_PANICKED` (`0xFFFF_FFFE`); the future's drop glue for `STATE_PANICKED` drops nothing. A change in
  `compiler/mir/drop.ax` is allowed (locked). The interpreter must agree (lock on `compiler/interp/interp.ax` only if
  the oracle shows the same defect; native is the known-broken leg).
- Tests `tests/std/async/panic_after_await/` (interp, native, native-O1, `--panic unwind`, exact `// stdout:` and
  `exit:`): the repro above (`async_fn_panic_after_await.ax`); panic before any await; panic after two awaits with a
  local created between them; a local moved out before the await (not dropped twice); a `Box` local across the await;
  nested `async fn` awaited inside the panicking one (both state machines' locals dropped, inner first).

## Acceptance
- [ ] The repro prints the expected drop order in all three legs; every neighbour above passes with exact stdout,
  `WEAK-NATIVE 0`; mutation proof in the QA file (one expectation broken -> interp and native FAIL).
- [ ] `tests/std/async/**`, `tests/run/async*`, `tests/conformance/p13/e13_5_panic_unwinding` and the selfhost groups
  that bundle `compiler/mir` pass.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline; `tools/build_axiomc.py` reaches
  `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T536a-report.md` with the root cause and an exact `## Files changed`.

## Out of scope
- `std/async` capture logic (T536), the abort-mode worker exit (T536b), `docs/`, `bootstrap/axiom0/`.

## Notes
- Depends on T536 because the repro spawns through `LocalExecutor` and relies on the task-boundary `catch_unwind`.
- All Axiom source uses canonical syntax (`axiom-syntax`).

## Log
- 2026-12-17 created by architect (T536 unblock, ADR-0063 §3; T536 report Follow-up 2)
- 2026-12-20 02:02:57 started (attempt 1) T536a-impl
- 2026-12-20 04:46:46 accepted by QA -> done
