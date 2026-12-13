---
id: T514o
title: E13.3 sema fix — a mut_view-capturing closure declared in a loop body no longer conflicts with itself across the back edge
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514g]
priority: 163
status: done
attempts: 1
paths: [compiler/own, tests/ui/cap_loop_closure, tests/run/cap_loop_closure]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, 0124, tasks/0615]
covers: [REQ-CAP-040, REQ-CAP-025, REQ-OPT-386]
started: 2026-12-13 22:28:37
finished: 2026-12-14 00:12:52
---
# T514o — Loop-body closure capability liveness

## Goal
A closure that captures by `mut_view` and is declared inside a loop body holds its capability only until its last
use in each iteration (AXS-CAP-009, REQ-CAP-040). Today this program is rejected with a false
`AX_CAP_CONFLICT_MUT` at `let mut g` and an `AX_CAP_CONFLICT_READ` at `view(x)`, at HEAD and at the base before
T514g (T514g QA Follow-up 6):
```
let mut x = 1u32
let mut acc = 0u32
let mut i = 0u32
while i < 3u32 { let mut g = || { x = x + 10u32 }; g(); let r = view(x); acc = acc + *r; i = i + 1u32 }
```

## Scope
- `compiler/own` capability liveness: the capability held by a loop-body local (the closure value, and any local
  holding a view) must die at its last use and at the end of its scope. It must not be live around the back edge
  into the next iteration's declaration, where the same local is re-initialised. Suspected cause, from QA: the
  closure local's capability is not killed at end of scope or on re-initialisation across the back edge. Confirm
  the cause and fix it in the dataflow, not with a closure-specific special case.
- The fix must stay sound: a capability that really is used in a later iteration, such as a closure declared
  before the loop and called inside it, or a view stored in an outer local, still conflicts.

## Acceptance
- [ ] `tests/run/cap_loop_closure/`: the repro above with `return acc as i32` → exact `exit:` (the sum it
  computes, `acc = 11 + 21 + 31 = 63`), plus a `for`-loop variant and a nested-closure-in-loop variant; interp,
  native, native-O1, WEAK-NATIVE 0.
- [ ] `tests/ui/cap_loop_closure/` negative cases, each with exactly the listed diagnostic and no other:
  `view(x)` taken while `g` is still live in the same iteration (`g` called after the view's use) →
  `AX_CAP_CONFLICT_READ` only, with no extra `AX_CAP_CONFLICT_MUT` at the declaration; closure declared before the
  loop and called in the loop while `view(x)` is live across iterations → conflict kept; a view stored into an outer
  local in iteration n and read in n+1 while a `mut_view` closure is live → conflict kept.
- [ ] `tests/ui/cap*`, `tests/run/cap*`, `tests/ui/own`, `tests/run/own`, `tests/ui/closure`, `tests/run/closure`,
  `tests/ui/cap_return_view_closure` (including all `qagate_*`), `perf/own_scaling`, the selfhost groups `own`,
  `cap`, `own_mir_verify` pass. List any verdict change in the report.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514o-report.md` with an exact `## Files changed`.

## Out of scope
- Nested re-capture lowering (T514m); owner accesses (T514h); new diagnostic codes.

## Notes
- Source: `_workspaces/reports/T514g-qa.md` §"Escape attempts against the mutable-re-capture rule" (loop note)
  and Follow-up 6. QA did not keep the probes in the tree, so that the false positive would not be pinned.
- `compiler/own` is shared with T514h, T514l and T514n; the scheduler serialises them.

## Log
- 2026-12-10 created by architect (triage of T514g QA Follow-up 6)

## Note (2026-12-10, from T514m report)
Also covers: in one function, a closure that reads an owner followed by a closure that writes the same owner is wrongly rejected with AX_CAP_CONFLICT_MUT (pre-existing; repro in `_workspaces/reports/T514m-report.md`).

## Note (2026-12-10, from T514m QA)
- Also cover the straight-line case: a closure taking `mut_view(s)` followed by another `mut_view(s)` after the closure's last call is wrongly rejected with AX_CAP_CONFLICT_MUT (repro `_workspaces/reports/repros-T514m/vp7.ax`).
- Also cover a *writing* closure nested inside a loop body.
- 2026-12-13 22:28:37 started (attempt 1) T514o-impl
- 2026-12-14 00:12:52 accepted by QA -> done
