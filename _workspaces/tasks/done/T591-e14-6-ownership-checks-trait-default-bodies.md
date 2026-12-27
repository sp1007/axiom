---
id: T591
title: E14.6 — `check` and `build` run the ownership and capability checks on default bodies of trait methods
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a, T558k]
priority: 11
status: done
attempts: 1
paths: [compiler/driver/pipeline.ax, compiler/driver/stages/frontend.ax, compiler/own, compiler/own_mir_verify, tests/run/trait_default_own, tests/ui/trait_default_own]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-11-capability.md, spec/SPEC-04-core-extensibility.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: []
timeout_min: 300
started: 2026-12-28 04:14:21
finished: 2026-12-28 06:02:16
---
# T591 — E14.6 — `check` and `build` run the ownership and capability checks on default bodies of trait methods

## Goal
`pipeline_stage_own` (`compiler/driver/pipeline.ax`) visits only function items of `hir.items`, so the default body of a trait method is never checked for
moves, initialisation or capabilities. `build` accepts programs that `run` rejects, among them dangling views. Rule: ADR-0067 D5.

Reproduced at HEAD `ca4bba63` with `trait Tr { fn n(self: view<Self>) -> i32; fn go(...) ... { <body> } }`, one impl and one call:
| Default body | `check` | `build` | `run` |
|---|---|---|---|
| `fn go(self: view<Self>) -> view<i32> { let a = 1; view(a) }` | accepted | accepted | `AX_CAP_OUTLIVES_OWNER` |
| `let mut a = 1; let p = view(a); let q = mut_view(a); *q = 5; *p` | accepted | accepted, prints the aliased value | `AX_CAP_CONFLICT_MUT` |
| `fn go(self: view<Self>, u: H<R>) { eat(u.v); eat(u.v); }` | accepted | accepted, drops twice | `AX_MOVE_USE_AFTER_MOVE` |
| `fn go(self: view<Self>, u: R) { eat(u); eat(u); }` | accepted | `AX_VERIFY_USE_AFTER_MOVE` (internal check) | `AX_MOVE_USE_AFTER_MOVE` |
| `let q: i32; q` | accepted | `AX_VERIFY_UNINIT_USE` (internal check) | `AX_INIT_USE_UNINIT` |

## Scope
- `check` and `build` build the MIR of every default body once, with `Self` as a type parameter bounded by the trait and its supertraits, and run the same passes
  as for a generic function: MIR verifier, capability, move/init, ownership verifier. This holds for unused traits, generic traits and `async` default methods.
- Keep the module filter (`own_in_scope`) and the per-function scratch arena of ADR-0064.
- T558k already repeats the move check on each instance in `build` (third and fourth row). `check` and the capability rows stay open.
- Errors of the unsafe pass inside impl members are printed twice (`AX_UNSAFE_REQUIRED`, `AX_TRAIT_UNSATISFIED_BOUND`), because members are visited as items and as
  impl members. Report each once.
- Check the other bodies that are no item: closures inside default bodies and associated `const` initialisers. Record the result.

## Acceptance
- [ ] `tests/ui/trait_default_own`: the five rows above and an unused trait with a wrong default body give the source-level code of the `run` column from `check`
  and `build`, once each.
- [ ] `tests/run/trait_default_own` (interp, native, native-O1): valid default bodies with `Self: Copy` supertrait, `Self` by value used once, `mut_view<Self>`, a call to
  another trait method, a closure; exact stdout.
- [ ] `--low-memory` and `--jobs 4` give the same diagnostics.
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T591-report.md` with exact `## Files changed`.

## Out of scope
- New ownership rules (T589, T590). Default bodies of std that break a rule: fix through a path extension by the orchestrator and list them.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-24 architect (unblock-T558a cycle 2): third and fourth row: `build` rejects them since T558k (check of the instance); `check` and the capability rows stay open here
- 2026-12-28 04:14:21 started (attempt 1) T591-impl
- 2026-12-28 06:02:16 accepted by QA -> done
