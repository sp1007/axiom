---
id: T514f
title: E13.3 sema fix — returned-view call-site roots for generic instances and fn values (every view argument is a root; drop the receiver heuristic)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514d]
priority: 162
status: done
attempts: 1
paths: [compiler/own, compiler/own_mir_verify, tests/ui/cap_return_view_generic, tests/run/cap_return_view_generic]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, 0124, tasks/0486]
covers: [REQ-CAP-145, REQ-CAP-026, REQ-CAP-019]
started: 2026-12-09 19:08:11
finished: 2026-12-10 04:22:24
---
# T514f — Call-site roots of returned views for generic instances and function values

## Goal
A generic function instantiated with views can no longer launder a view past its owner: at the call site the
returned value borrows every view-containing argument (SPEC-11 AXS-CAP-010 "Call-site root set" rules 2 and 3,
ADR-0059 D1). Today `pick<T>(a: T, b: T) -> T { b }` called as `keep = pick(view(x), view(y))` with `y` dying is
accepted and dangles (T514d QA Follow-up 1).

## Scope
- `compiler/own/init.ax` `own_fn_returned_view_root` (and its callers `own_mark_returned_view_calls`, the
  callee-side provenance pass): replace the single-index result by a root *set*:
  1. resolved fn item whose declared return type contains a view → the declared single root (unchanged);
  2. resolved fn item whose declared return type has no view but the instantiated one does → every argument whose
     instantiated type contains a view;
  3. call through a function value (`fn(..)` pointer, `dyn`) → the only view-containing argument, else every
     view-containing argument. Remove the "first direct view parameter is a receiver" heuristic.
- `compiler/own/cap.ax`: the call destination inherits the capability of **each** root argument (read for a
  `view` root, exclusive for a `mut_view` root) with `CAP_VK_RETURNED` live-range semantics; outlives is checked
  against every root owner.
- Callee side: in a generic body every parameter whose type contains a view or a type parameter counts as ROOT
  (no FOREIGN), so generic definitions keep compiling.
- If the MIR call does not tell whether the callee is a generic instance (declared vs instantiated return type),
  read it from the callee's declaration through the existing THIR/type interfaces; if that is impossible without
  editing `compiler/mir` or `compiler/types`, stop and report the exact site as a blocker.

## Acceptance
- [ ] `tests/ui/cap_return_view_generic/` — the QA probe of T514d Follow-up 1, now expected-diagnostic:
  ```
  // test: ui
  fn pick<T>(a: T, b: T) -> T { b }
  fn main() -> i32 {
      let x = 1u32
      let mut keep: view<u32> = view(x)
      {
          let y = 2u32
          keep = pick(view(x), view(y)) //~ ERROR AX_CAP_OUTLIVES_OWNER
      }
      return *keep as i32
  }
  ```
  plus: the same through a `fn(view<u32>, view<u32>) -> view<u32>` value holding `pick` (`AX_CAP_OUTLIVES_OWNER`);
  `let r = pick(mut_view(a), mut_view(b)); let s = view(b); *r = 1u32` (`AX_CAP_CONFLICT_READ`, second root);
  a non-generic method `fn get(self: view<Buf>, k: view<u32>) -> view<u32>` called with `k` dying stays accepted
  (declared single root `self`, rule 1).
- [ ] `tests/run/cap_return_view_generic/`: `pick`/`id` generic calls with views whose owners all outlive the result,
  and a generic `impl<T> Vec2<T>` accessor instantiated with `T = view<u32>`; interp, native and native-O1 with exact
  `stdout:` and non-zero `exit:`.
- [ ] All of `tests/ui/cap_return_view/`, `tests/run/cap_return_view/`, `tests/ui/cap`, `tests/run/cap`,
  `tests/ui/own`, `tests/ui/closure` and the selfhost groups `own`, `cap`, `own_mir_verify` pass unchanged; list in
  the report any existing test whose verdict changed and why.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514f-report.md` with exact `## Files changed`.

## Out of scope
- Closures (T514g), direct owner reads/writes (T514h), lifetime syntax, the ADR-0059 "Revisit" refinement.

## Notes
- The QA probe was not kept in the tree; the snippet above is the canonical repro (`_workspaces/reports/T514d-qa.md`
  §Follow-ups 1).
- T514g and T514h edit the same files (`compiler/own/*`); the scheduler serialises them.

## Log
- 2026-12-09 created by architect (triage of T514d QA follow-ups, ADR-0059 D1)
- 2026-12-09 19:08:11 started (attempt 1) 
- 2026-12-10 04:22:24 accepted by QA -> done
