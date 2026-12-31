---
id: T563a
title: E14.3 — Generators: moved values drop twice across a yield; a panic during resume leaks and does not complete the state
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T563]
priority: 0
status: done
attempts: 1
paths: [compiler/mir/gen_lower.ax, compiler/mir/async_lower.ax, compiler/mir/drop.ax, compiler/own_mir_verify, compiler/verify/verifier.ax, tests/run/generators, tests/mir/generators, tests/windows-only.list]
spec: [spec/SPEC-62-generators.md, spec/SPEC-12-drop.md, spec/SPEC-54-panic-unwinding.md]
covers: []
started: 2026-12-30 10:19:03
finished: 2026-12-30 10:57:58
---
# T563a — E14.3 — Generator drop flags and panic state

## Goal
Found by the review of the first batch (`_workspaces/reports/review-muse-2026-12-30.md`). Safe code drops a value twice (use after free with a `Box`):
```
gen fn g(p: R) -> Yield<R> { yield p
 yield mk(2) }
{ let mut x = g(mk(1)); let v = x.next(); }   // R 1 drops twice
```
Interpreter, `-O0` and `-O1` agree on the wrong result; the same code outside a generator is right.

## Cause (read in the code)
- `gen_lower.ax` saves every live local with `flag = true`, whether or not it was moved, and always writes a leaf count of 0. `async_lower.ax` instead gives each such local
  flag fields and emits `al_emit_flag_marker`, from which `mir_drop_elaborate` keeps the drop flags in the state (T428h). Generators need the same for: conditional moves,
  parameters moved out, partial moves (struct fields, enum payloads, array-pattern elements).
- Resume does not change `state_tag`. SPEC-62 AXS-GEN-004 (2) wants `STATE_COMPLETE` when `next` panics, with all live locals of the active state cleaned up.

## Scope
- Share the mechanism of `async_lower.ax`; do not write a second one.

## Acceptance
- [ ] The five programs in `_workspaces/reports/review-muse-2026-12-30/` moved to `tests/run/generators/` with their expected output unchanged; pass in interp, native and native-O1
      (`gen_unwind.ax` native legs only on Windows: entries in `tests/windows-only.list`, result read from the Windows CI).
- [ ] New tests: `Box` payloads; a value moved in one loop iteration and live in the next; array-pattern element moved before a yield; `next()` after a caught panic returns `Option.None`.
- [ ] Existing generator and async tests unchanged and green. `FIXED-POINT (O1) OK`; task gate passes; `0 WEAK-NATIVE`.
- [ ] Report `_workspaces/reports/T563a-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-30 created by the review of the first Muse batch
- 2026-12-30 10:19:03 started (attempt 1) T563a-impl
- 2026-12-30 10:57:58 accepted by QA -> done
