---
id: T798b
title: E18.8 — One-line functions and small structs of floats cost nothing at `-O2` (inline, fields in registers)
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798a]
priority: 17
status: done
attempts: 1
paths: [compiler/opt, compiler/mir, compiler/lir, compiler/target/x64, tools/bench/vs_c, tests/run/small_structs, tests/perf/small_structs]
spec: [spec/SPEC-73-inlining-specialization-devirt.md, spec/SPEC-74-auto-vectorization.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OPT-292]
started: 2027-01-01 23:36:13
finished: 2027-01-02 01:17:26
---
# T798b — E18.8 — One-line functions and small structs of floats cost nothing at `-O2`

## Goal
Drawing code consists of functions such as `mix(a: Color, b: Color, t: f32) -> Color` with `struct Color { r: f32, g: f32, b: f32 }`. T799t inlines small functions and returns structs of 8 bytes in a register. For a colour of 12 or 16 bytes the
fields go through memory. Blur is not faster at `-O2` than at `-O1` (494 and 454 ms; clang 79 ms).

## Scope
- First a profile after T798a: which calls are left in the loops of blur and glass, and why (`OptRemarks` or the inliner's own reasons); how many loads and stores a pixel needs compared with clang `-O2`. Then the changes in the order of their gain.
- Expected: inline a call in a loop whose body is a few instructions, also through two or three levels; split a struct into its fields when its address is not taken; pass and return structs of up to 16 bytes of floats in registers between Axiom functions
  (`extern "C"` keeps its ABI).
- Say why the vectoriser (T616–T619) does nothing for these loops; a fix only if it is small, otherwise a draft of a task.

## Acceptance
- [ ] Blur and glass at `-O2` at most 2.5 times clang `-O2` (`-ffp-contract=off`, one thread, minimum of 7 runs, alternating). If that is not reached, the report shows the remaining causes with numbers and the next task.
- [ ] `tests/run/small_structs` (interp, `-O0`, `-O1`, `-O2`): structs of 1 to 5 floats, mixed with integers, nested, with a `Drop`, as `mut_view`, across unwinding, recursion, function pointers; exact stdout.
- [ ] No pair of `tools/bench/vs_c` gets slower by more than 5 %; build time and memory of the self-build within their limits (T799v, T799w); size of `axiomc` in the report.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; task gate passes; report `_workspaces/reports/T798b-report.md` with exact `## Files changed`.

## Out of scope
- Any change of float results: no contraction, no reordering (SPEC-41). `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-01 created from the measurement for the GUI direction (ADR-0071)
- 2027-01-01 23:36:13 started (attempt 1) T798b-impl
- 2027-01-02 01:17:26 accepted by QA -> done
- 2027-01-02 review: T798c is no dependency of the part done here (inlining of branchy functions); the struct part moved to T798h, which waits for T798c
