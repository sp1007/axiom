---
id: T514g
title: E13.3 sema fix — closures returning views keep their argument and captured owners borrowed at the call site
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514f]
priority: 162
status: done
attempts: 1
paths: [compiler/own, compiler/own_mir_verify, tests/ui/cap_return_view_closure, tests/run/cap_return_view_closure]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, 0124, tasks/0486]
covers: [REQ-CAP-145, REQ-CAP-031, REQ-CAP-032]
started: 2026-12-10 08:02:17
finished: 2026-12-10 14:29:34
---
# T514g — Returned views through closure calls

## Goal
A closure call whose result contains a view is a reborrow of its view arguments (and of the closure's captured
views) for the result's live range, like a function-value call (SPEC-11 AXS-CAP-010 call-site root set rule 3,
ADR-0059 D2). Today closure calls are not `TY_FN` calls, so no root is marked (T514d QA Follow-up 2).

## Scope
- `compiler/own/init.ax` `own_mark_returned_view_calls` (and the root-set helper from T514f): recognise calls of
  closure values; root set = the only view-containing argument, else every view-containing argument; when the
  closure's captured environment contains a `view`/`mut_view` (or captures a place by view), the closure operand
  is one more root.
- `compiler/own/cap.ax`: closure-call destinations inherit the root capabilities (`CAP_VK_RETURNED` live range).
- Closure definitions are exempt from the definition-site single-root rule (`compiler/own_mir_verify/session.ax`):
  `|a: view<u32>, b: view<u32>| -> view<u32> { b }` is accepted; in the body every view parameter and captured view
  is ROOT; a view of a closure local stays `AX_CAP_OUTLIVES_OWNER` (`qa_closure_view_of_local` keeps passing).

## Acceptance
- [ ] `tests/ui/cap_return_view_closure/` — the QA probe of T514d Follow-up 2, now expected-diagnostic:
  ```
  // test: ui
  fn main() -> i32 {
      let f = |b: mut_view<u32>| -> mut_view<u32> { b }
      let mut x = 1u32
      let m = f(mut_view(x))
      let r = view(x) //~ ERROR AX_CAP_CONFLICT_READ
      *m = 2u32
      return *r as i32
  }
  ```
  plus: a two-parameter view closure whose result outlives the second argument's owner (`AX_CAP_OUTLIVES_OWNER`);
  a closure capturing `view(a)` and returning it, then `mut_view(a)` while the result is used
  (`AX_CAP_CONFLICT_MUT`); a positive case where the result is dead before the owner is borrowed again (no diagnostic).
- [ ] `tests/run/cap_return_view_closure/`: closures returning views/`mut_view`s into struct fields, the owner observes
  a write through the returned `mut_view`; interp, native and native-O1 with exact `stdout:` and non-zero `exit:`.
- [ ] `tests/ui/closure`, `tests/run/closure`, `tests/ui/cap_return_view*`, `tests/run/cap_return_view*`, `tests/ui/cap`
  and the selfhost groups `own`, `cap`, `own_mir_verify` pass; list any verdict change in the report.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514g-report.md` with exact `## Files changed`.

## Out of scope
- Generic instances and fn pointers (T514f), direct owner reads/writes (T514h), closure capture-mode changes.

## Notes
- The QA probe was not kept in the tree; the snippet above is the canonical repro (`_workspaces/reports/T514d-qa.md`
  §Follow-ups 2). If closure calls are lowered so that the closure body's signature is not reachable from the call
  (e.g. through an environment struct + thunk), derive the root set from the closure type's parameter types only.

## Log
- 2026-12-09 created by architect (triage of T514d QA follow-ups, ADR-0059 D2)
- 2026-12-10 08:02:17 started (attempt 1) 
- 2026-12-10 14:29:34 accepted by QA -> done
