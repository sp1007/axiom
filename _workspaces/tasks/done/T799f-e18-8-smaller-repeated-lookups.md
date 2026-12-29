---
id: T799f
title: E18.8 — Smaller repeated lookups in type checking and the driver (self-build 166 to 111 s of CPU)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T799e, T651e, T651b, T799o]
priority: 10
status: done
attempts: 1
paths: [compiler/types/check/items.ax, compiler/driver/pipeline.ax, compiler/typeck_traits/session.ax, tests/perf/typeck_scaling, compiler/driver/stages/frontend.ax, compiler/driver/stages/objemit.ax]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-29 00:30:11
finished: 2026-12-29 01:26:41
---
# T799f — E18.8 — Smaller repeated lookups in type checking and the driver (self-build 166 to 111 s of CPU)

## Goal
The next group of slow places that T799 found after T799e: `check_intrinsic_hir`, `pipe_check_spawn_send`, `pipe_pe_try_call`, `find_fn_item_by_sym`. T799 measured, one run each on a loaded machine at `-O1`: typeck 27.0 -> 12.5 s,
own 43.2 -> 33.3 s, build 81.0 -> 53.3 s, output byte-identical.

## Scope
- Starting point: `_workspaces/parked/T799/fix2.patch`, against HEAD of 2026-12-24 and independent of T799e's change. Review it as if its author were not trusted, and rebase it on the work of T651e (`items.ax`) and T651b (`pipeline.ax`).
- Every lookup finds the same item as before (same first match); same diagnostics in the same order.
- Trap: casts like `address_of(x.first_field) as *Struct` break when a field is added, because the compiler sorts struct fields. Check them for every struct that gets a new field.

## Acceptance
- [ ] The compiled bundle is byte-identical with the compilers before and after the change (`-O0` and `-O1`); `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- [ ] The crash of 2026-12-24 is explained: the compiler with fix2 ended once with 0xC0000005 while the machine was out of commit memory. Shown either as a pure memory failure (same exit code under a low commit limit, ten clean
      runs with enough memory) or fixed.
- [ ] CPU time per stage before and after, at least three alternating runs, in the report.
- [ ] Same diagnostics as before over `tests/ui`; a test per changed lookup in which two candidates exist and the first must win, where that can happen.
- [ ] memgate PASS; task gate passes; report `_workspaces/reports/T799f-report.md` with exact `## Files changed`.

## Log
- 2026-12-24 created by orchestrator (T799, second finding)
- 2026-12-25 architect (arch-findings-1225): depends += T799o (no pointer casts from a first field), so that new fields are safe
- 2026-12-29 00:30:11 started (attempt 1) T799f-impl
- 2026-12-29 architect unblock: the two remaining lookups (pipe_check_spawn_send, pipe_pe_try_call) moved to compiler/driver/stages/frontend.ax and objemit.ax after this task was written; paths extended with both, re-run impl round 1. In-paths part already measured: typeck 7.78 -> 5.72 s min.
- 2026-12-29 01:26:41 accepted by QA -> done
