---
id: T599a
title: E14.6 — Enums with more than 256 variants: the variant index is not an intrinsic code (compiler stack overflow)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558a, T528b]
priority: 13
status: done
attempts: 1
paths: [compiler/types/types.ax, compiler/types/mod.ax, compiler/types/check, compiler/types/typeck.ax, compiler/mir/builder.ax, compiler/mir/lower/places.ax, compiler/mir/lower/rvalues.ax, compiler/mir/lower/control.ax, compiler/mir/lower/calls.ax, tests/run/enum_many_variants]
spec: [spec/SPEC-03-core-semantics.md, spec/SPEC-04-core-extensibility.md]
covers: []
started: 2026-12-30 06:17:41
finished: 2026-12-30 06:42:01
---
# T599a — E14.6 — Enums with more than 256 variants: the variant index is not an intrinsic code (compiler stack overflow)

## Goal
An enum may have more than 256 variants. Today the use of a variant with index 256 or higher ends the compiler with 0xC00000FD and no message:
```
enum Big { V0, V1, ..., V299 }
fn main() -> i32 { let b = Big.V256
 7 }
```
Reproduced 2026-12-23 (T528a and T794 snapshot compilers): V255 works; V256, V257, V299 and V2048 overflow in `check`, `run --interp` and `inspect --emit=thir`, while
`--emit=hir` and `--emit=resolved` work. With payloads (`Big.V299(7)`) `run --interp` panics with `unresolved function call`. The pattern `Big.V299 =>` alone works.

Cause (read, not proved by a fix): `thir_set_expr_variant` stores a variant index and an intrinsic code (`idx << 8 | width`, always 256 or more) in one table, and `compiler/mir/builder.ax`
separates them with `< 256u32` (about ten places).

## Scope
- Store the two in separate tables (or tag the intrinsic code), and remove every `256u32` test on this value.
- Check the discriminant of 256 and more variants in the interpreter, LIR layout, `match` lowering and derived impls.

## Acceptance
- [ ] `tests/run/enum_many_variants` (interp, native, native-O1; exact stdout): enums with 300 and 2100 variants; construct, `match`, `==` from a derive, `as` cast to an integer, for indices 255, 256, 257, the last one, and
      one whose index equals an intrinsic code (0x101); payload variants beyond 256 with a droppable payload dropped once; `Option<Big>`.
- [ ] `grep -n "256u32" compiler/mir/builder.ax` shows no test of a variant index.
- [ ] std intrinsics as functions and as methods keep working (existing intrinsic tests).
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T599a`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T599a-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T558b-qa follow-ups)
- 2026-12-30 06:17:41 started (attempt 1) T599a-impl

- 2026-12-30 architect unblock: paths extended with mir/lower readers + types/mod.ax per impl BLOCKED (builder split after task filed).
- 2026-12-30 06:42:01 accepted by QA -> done
