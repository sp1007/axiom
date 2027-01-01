---
id: T599s
title: E14.6 — A `mut_view` parameter can be passed on more than once, and closure parameters take their type from the call
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T599r]
priority: 160
status: todo
attempts: 0
paths: [compiler/types/check, compiler/types/typeck.ax, compiler/own, compiler/mir/builder.ax, tests/run/view_pass_on, tests/ui/view_pass_on]
locks: [spec/SPEC-11-capability.md]
spec: [spec/SPEC-11-capability.md, spec/SPEC-10-ownership.md, spec/decisions/ADR-0071-gui-direction-freedom-to-customise.md]
covers: [REQ-OWNER-014]
---
# T599s — E14.6 — A `mut_view` parameter can be passed on more than once

## Goal
`fn twice(ui: mut_view<Ui>) { add(ui); add(ui); }` is refused with `AX_MOVE_USE_AFTER_MOVE`; the accepted spelling is `add(mut_view(*ui))`, which a user has to know.
Method receivers are already right (`ui.add(); ui.add();`). Every program that hands a context down (GUI, parser, writer) meets this. Reproduced on `main` `59554751`.

| Program | Today |
|---|---|
| `add(ui); add(ui)` with `ui: mut_view<Ui>` | `AX_MOVE_USE_AFTER_MOVE` |
| `f(ui); ui.depth = 0` with `f` a closure or `F: FnOnce/FnMut/Fn` | `AX_MOVE_USE_AFTER_MOVE` |
| `add(mut_view(ui))` on a parameter | `AX_TYPE_MISMATCH` |
| `f(mut_view(ui))` with `F: FnMut`, `ui` a parameter | `AX_VERIFY_CALL_SIGNATURE` or `AX_VERIFY_TYPE_MISMATCH`: an error of the MIR verifier reaches the user |
| `row(mut_view(ui), \|ui\| { ... })` with a generic `F` | write down what happens today; the type should come from the call in the callee or from the bound |

## Scope
- SPEC-11: an argument that is a place of type `mut_view<T>`, where `mut_view<T>` is expected, lends the view for the call (as the receiver of a method does). Functions, function pointers, closures, generic callables, struct fields, in loops and branches.
- It stays a move where the view must live longer than the call: stored in a struct or a capture, returned, given to a thread or a task. The existing lifetime rules decide; no call gets a longer view than today's `mut_view(*ui)`.
- `mut_view(ui)` on a parameter means the same as `mut_view(*ui)`.
- Lending an owned value stays visible: `add(ui)` with an owned `ui` is still an error, and the message says `mut_view(ui)` (or `view(ui)`).
- Closure parameter types: if they can be known without a new annotation in the signature, take them from there; if not, say so in the report and open a task for the architect. Do not invent syntax.

## Acceptance
- [ ] `tests/run/view_pass_on` (interp, native, native-O1, exact stdout): every row; `_workspaces/reports/ui-direction/nested_blocks_wanted.ax` prints `1 a|2 b|1 c|6`; `nested_blocks.ax` still does.
- [ ] `tests/ui/view_pass_on`: two live `mut_view` of one place in one call (`both(ui, ui)`), a view kept in a struct and used again, a view returned while the parameter is used, a view given to a thread: all still refused, each message says what to write.
- [ ] No verifier error (`AX_VERIFY_*`) for any program of these two groups.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `ui/`, `conformance/`; report `_workspaces/reports/T599s-report.md` with exact `## Files changed`.

## Out of scope
- `Vec` (T599t), `dyn Trait` (T058), any GUI code. `docs/`, `bootstrap/axiom0/`; sources that axiom0 compiles keep the old spelling.

## Log
- 2027-01-01 created from the GUI sketches (ADR-0071)
