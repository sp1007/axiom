---
id: T599e
title: E14.6 — Method lookup: inherent methods, then traits the module can name, then all others
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T559a, T799g, T558i, T558e, T559e]
priority: 14
status: done
attempts: 1
paths: [compiler/traits, compiler/types/check, compiler/types/typeck.ax, compiler/resolve, compiler/hir/hir.ax, tests/ui/method_lookup, tests/run/method_lookup, tests/ui/derive_trait_method, tests/perf/typeck_scaling, tests/ui/trait]
spec: [spec/SPEC-03-core-semantics.md, spec/decisions/ADR-0069-method-lookup-visible-traits.md, spec/SPEC-61-reflection-derive.md]
covers: [REQ-OWNER-014, REQ-RES-045, REQ-RES-046, REQ-RES-054]
started: 2026-12-30 07:26:13
finished: 2026-12-30 08:12:19
---
# T599e — E14.6 — Method lookup: inherent methods, then traits the module can name, then all others

## Goal
SPEC-03 AXS-SEM-048 (ADR-0069). Correct programs refused with `AX_TRAIT_AMBIGUOUS_METHOD` today:
```
use std.core.float.FpCategory                       // loads std.core.cmp indirectly
trait Mine { fn clone(self: view<Self>) -> i32 }
impl Mine for i32 { fn clone(self: view<i32>) -> i32 { 7 } }
fn main() -> i32 { let a: i32 = 3; a.clone() }      // exit code 7 until T559a added `Clone for i32`
```
```
trait Go { fn go(self: view<Self>) -> i32 { 4 } }
impl Go for W<i32> {}
impl Go for W<R> {}
fn main() -> i32 { let w = W<i32> { v: 1 }; w.go() }        // the receiver type is known completely
```

## Scope
- Three tiers as in ADR-0069 D1, computed in `find_method_in_scope` and its callers. The names a module can see come from name resolution; keep them as a small set per module, not as a walk over the `use` items for each call (T799g made this lookup fast).
- A candidate must match the receiver with its type arguments (D2); generic impls that match through a bound included. A receiver with unknown parts is decided later or asks for the type.
- Message with the traits and the qualified call; the help of D6 for a trait that is not loaded.
- Where a default method, a closure or an instance is checked, the tier is that of the module in which the code is written (D4).

## Acceptance
- [ ] `tests/run/method_lookup` (interp, native, native-O1; exact stdout): both programs; inherent next to trait method; alias import; re-export; bound and supertrait of a bound; two modules with a trait of the same name; the only trait not imported; in a closure, a default
      method and a generic function called from another module; the two `use` lines exchanged.
- [ ] `tests/ui/method_lookup`: two visible traits, two invisible traits, an unknown receiver part, `clone` without `std.core.cmp`: code, place and the text that says what to write. The written replacement compiles.
- [ ] Every program of `tests/`, `std/`, `examples/` and `compiler/` that compiles today selects the same method (compare the MIR dumps of `tests/run` with both compilers, or a debug list of the selected items).
- [ ] The growth guard `tests/perf/typeck_scaling` passes; CPU time of type checking in the self-build at most 2 % higher.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; the task gate passes; report `_workspaces/reports/T599e-report.md` with exact `## Files changed`.

## Out of scope
- Extension methods, new syntax, `bootstrap/axiom0/`, `docs/`. Operators and derived bodies (T558e, before this task).

## Log
- 2026-12-25 created by architect (arch-findings-1225, ADR-0069; found by the check of T559a and by the orchestrator)
- 2026-12-28 architect: depends += T559e (derived `Debug`/`Default`/`Serialize`/`Deserialize` still use ordinary lookup; inherent-first would silently change what they call)
- 2026-12-30 07:26:13 started (attempt 1) T599e-impl
- 2026-12-30 08:12:19 accepted by QA -> done
