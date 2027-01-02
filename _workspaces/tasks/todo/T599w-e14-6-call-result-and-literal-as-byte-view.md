---
id: T599w
title: E14.6 — A call result and a literal are accepted as `view<[u8]>` wherever they live long enough
phase: P14-comptime-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T599b]
priority: 160
status: todo
attempts: 0
paths: [compiler/types, compiler/mir, compiler/own, compiler/cap, tests/run/str_bytes, tests/ui/str_index]
spec: [spec/SPEC-04-core-extensibility.md]
covers: [REQ-OWNER-014]
---
# T599w — E14.6 — A call result and a literal are accepted as `view<[u8]>` wherever they live long enough

## Goal
Two obvious forms of the `Str` to `view<[u8]>` coercion are refused (REQ-OWNER-014):
```
fn id(s: Str) -> Str { s }
n(id("q"))                                // AX_CAP_OUTLIVES_OWNER; `let t = id("q"); n(t)` works
fn lit() -> view<[u8]> { "xin" }          // AX_TYPE_STORED_VIEW_ESCAPE, though a literal lives as long as the program
```

## Scope
- The temporary of a call argument lives until the call returns; the same for `view(make())` of any type.
- A byte view of a literal (or of a `Str` that is known to be a literal) has no owner and may be returned and stored.
- A view into a local `String` stays refused when it leaves the function.

## Acceptance
- [ ] Run tests (interp, `-O0`, `-O1`): both programs, a call in a call, a method result, a generic function, `if`/`match` values, a literal stored in a struct and returned.
- [ ] `ui` tests: a byte view of a local `String` or array that is returned or stored in an outer variable is still an error.
- [ ] Task gate passes; report `_workspaces/reports/T599w-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T798a, T798b and T599b
