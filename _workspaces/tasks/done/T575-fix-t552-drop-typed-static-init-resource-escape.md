---
id: T575
title: Fix — T552 regression: Drop-typed static initializers rejected with AX_CTM_RESOURCE_ESCAPE
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: []
priority: 0
status: done
attempts: 1
paths: [compiler/interp, compiler/interp_opt/session.ax, tests/run/comptime, tests/ui/comptime, _workspaces/baseline-failures.txt]
locks: []
spec: [spec/SPEC-60-comptime-2-0.md, spec/SPEC-12-drop.md, _workspaces/reports/T552-report.md, _workspaces/reports/T552-qa.md]
covers: []
started: 2026-12-16 19:15:54
finished: 2026-12-16 23:20:34
---
# T575 — Fix T552 regression: plain-data static/const initializers of a `Drop` type must lift

## Why
Commit `76e63d69` (T552, E14.1 comptime MIR evaluator + resource no-escape barrier) broke `main`. Verified by the
orchestrator on HEAD `76e63d69` with `build-snap-fullrun-12/build/axiomc2.exe`:

```
axiomc2 build --std-root std tests/run/static_items/basic_repros_and_counters.ax
error[AX_CTM_RESOURCE_ESCAPE]  line 29: static IMM_GUARD: Guard = Guard { id: 77i64 };
axiomc2 build --std-root std tests/run/static_items/qa_nested_atomic_drop_opt.ax
error[AX_CTM_RESOURCE_ESCAPE]  line 72: static IMM_HOLDER: DropHolder = DropHolder { ... }
```

Both tests passed at `c2829c14` (before T552). `link/dll/gnu_ld_run.test` fails as a consequence (it cross-links every
native run test). The three ids are admitted to `_workspaces/baseline-failures.txt` as `regression:T552 T575`.

Root cause (architect reading of `compiler/interp/interp.ax` `lift_check_at`, ~line 10527): for every struct / enum /
tuple / array the barrier calls `mir_type_needs_drop_in` on the **type** and rejects the value if the type has drop
glue, before the per-field / per-variant walk. That is stricter than the canonical rule: SPEC-60 AXS-CTM-011 lists
the liftable values as "structs, tuples, arrays and payload enums whose active fields/elements are recursively
liftable" and the forbidden escapes as heap owners with a live allocation, `mut_view`, views of dead comptime locals,
raw pointers with comptime provenance, and OS/compiler resource handles and capability tokens. "Type has a `Drop`
impl" is **not** a forbidden criterion. T552-qa.md N1 noted the same over-conservatism for owning enum variants
(`enum B { Owned(Box<u32>), Nothing }` rejected even for `Nothing`).

## Decision (TYPE A/B clarification, no ADR needed — the spec already says this)
Liftability is a property of the **value**, decided by the structural walk; the type's drop glue alone never rejects.
- A `static` / `static mut` whose initializer value is plain data (no non-null pointer with comptime provenance, no
  `mut_view`, no view of a dead comptime local, no capability token / resource handle) lifts even when its type (or a
  field's type) has a user `impl Drop`. The runtime image owns it; statics are never dropped (process-lifetime storage,
  ADR-0001 and SPEC-55 for fixed-address statics; same model for all statics — no static destructor runs at exit).
- A `const` of such a type lifts the same way; each use materialises a fresh value that is dropped by the ordinary
  drop rules at its use site (SPEC-12) — keep whatever runtime behaviour `c2829c14` had for Drop-typed consts.
- Genuine escapes still error with `AX_CTM_RESOURCE_ESCAPE`: a `Box`/`Vec`/`String`/`HashMap` value holding a live
  comptime allocation (non-null comptime pointer reached by the walk), `mut_view`, a view of a dead comptime local, a
  raw comptime pointer, and capability tokens / resource handles (`FsCap`, `NetCap`, `EnvCap`, `ProcessCap`,
  `ClockCap`, file handles, sockets, locks). If capability tokens are zero-sized or pointer-free and the walk alone
  would accept them, reject them by type identity (explicit list / marker), not by `needs_drop`.
- Payload enums: only the **active** variant is walked (fixes T552-qa N1; an owning enum holding a pointer-free
  variant lifts).

## Scope
1. Change `lift_check_at` in `compiler/interp/interp.ax` (shared by `compiler/interp_opt/session.ax`) per the
   decision above: drop the type-level `mir_type_needs_drop_in` rejection, rely on the recursive structural walk,
   add an explicit capability-token/resource-handle check if needed so no T552 negative test regresses.
2. Do not edit `tests/run/static_items/basic_repros_and_counters.ax` or `tests/run/static_items/qa_nested_atomic_drop_opt.ax`
   (they are not in `paths:` on purpose — they must pass unchanged).
3. Regression tests:
   - positive `tests/run/comptime/t575_drop_typed_static_lift.ax`: `static` and `static mut` of a user `impl Drop` struct,
     a nested struct containing one, an array of them, a `const` of a Drop type used twice (drop count observed via
     stdout), and an owning enum `enum B { Owned(Box<u32>), Nothing }` lifted as `Nothing`; observable stdout + exit code
     checked in `[interp]`, `[native]`, `[native-O1]`; the static's `Drop` must never run (observable).
   - negative `tests/ui/comptime/t575_drop_typed_escape_err.ax`: a Drop-typed struct holding a live comptime `Box`, a
     `Vec` with elements, `B.Owned(Box.new(1))`, and a capability token in a static — each `AX_CTM_RESOURCE_ESCAPE` at the
     exact line.
4. Remove the three `regression:T552 T575` lines (and the comment block, if it becomes empty) from
   `_workspaces/baseline-failures.txt` in the same change.

## Acceptance
- [ ] `run/static_items/basic_repros_and_counters.ax` and `run/static_items/qa_nested_atomic_drop_opt.ax` pass in all
      modes (`[interp]`, `[native]`, `[native-O1]`) unchanged; `link/dll/gnu_ld_run.test` passes.
- [ ] All T552 tests (`tests/ui/comptime/qa_t552_*`, `tests/run/comptime/qa_t552_*`, the T552 task tests) still pass —
      every genuine escape stays `AX_CTM_RESOURCE_ESCAPE` at the same lines.
- [ ] New positive and negative regression tests above pass, with observable stdout/exit-code checks in native modes.
- [ ] The three T575 baseline lines are removed from `_workspaces/baseline-failures.txt`.
- [ ] Stage-2 == Stage-3 fixed point holds; `taskgate.py --task T575` passes (`BASELINE OK`, `archcheck` 0 violations).
- [ ] Report `_workspaces/reports/T575-report.md` with the root cause and exact `## Files changed`.

## Log
- 2026-12-16 created by the architect (main broken by T552 at 76e63d69; evidence from fullrun-12 snapshot compiler)
- 2026-12-16 19:15:54 started (attempt 1) T575-impl
- 2026-12-16 23:20:34 accepted by QA -> done
