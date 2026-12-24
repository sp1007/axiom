---
id: T799e
title: E18.8 — Type checking walks all items for every path expression (about 500 of 745 s of a self-build)
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558b]
priority: 10
status: done
attempts: 1
paths: [compiler/types/check/unsafe_check.ax, tests/ui/static_mut_lookup, tests/perf/typeck_growth]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-014]
started: 2026-12-24 12:46:28
finished: 2026-12-24 15:38:46
---
# T799e — E18.8 — Type checking walks all items for every path expression (about 500 of 745 s of a self-build)

## Goal
A self-build, and every large program, no longer pays quadratic time in the unsafe check. Found by T799 (2026-12-24): `sec_find_mut_static_by_path` (`compiler/types/check/unsafe_check.ax`), called by `sec_walk_expr` for
every path expression, walks the whole item list for a `static mut`; a program without one walks to the end each time. About 90 % of the samples of `typeck` are in this function.

## Scope
- Collect the `static mut` items once, in declaration order, and look up in that list. Index `sec_os_find_node` the same way. The patch in T799's report is the starting point, once T799 has confirmed it.
- **Trap:** `sec_check_single_item` made `*const SecOsGraph` from `address_of(os_graph.nodes)`. The compiler sorts struct fields, so a new field can move in front of `nodes` and the pointer is wrong (the first patch
  crashed for this reason). Take the address of the whole value, and check every such cast of the structs that this task changes.
- The check decides exactly as before: same first match by symbol, else by name; `@tls` statics excluded; same diagnostics in the same order; nothing about safety is relaxed.

## Acceptance
- [ ] The compiled bundle is byte-identical to that of the compiler before the change (`-O0` and `-O1`); `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- [ ] CPU time of `typeck` on the compiler bundle before and after, alternating runs, in the report; at least four times less.
- [ ] `tests/ui/static_mut_lookup`: use of a `static mut` outside `unsafe` is rejected when it is the first, a middle and the last item, comes from another module, has the same name as another module's static, is shadowed by a
      local, is used in a sandbox and in `comptime`; the last item only is found if the list is complete. Same output as HEAD for each.
- [ ] `tests/perf/typeck_growth`: a guard against this kind of growth that does not depend on wall time (for example a counter or the ratio of two sizes with a wide margin).
- [ ] memgate PASS; task gate passes; report `_workspaces/reports/T799e-report.md` with exact `## Files changed`.

## Out of scope
- Other slow places of T799 (`check_intrinsic_hir`, `find_fn_item_by_sym`, `mono_find_instance`): they get their own task when T799 has ranked them.

## Log
- 2026-12-24 created by orchestrator (T799, first finding)
- 2026-12-24 12:46:28 started (attempt 1) T799e-impl
- 2026-12-24 15:38:46 accepted by QA -> done
