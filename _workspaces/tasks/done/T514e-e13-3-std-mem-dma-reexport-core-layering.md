---
id: T514e
title: E13.3 std — std.mem re-exports DmaBuffer/DmaTransfer, DmaBuffer.as_mut_view, std.core.atomic alias, host-heap modules out of std.core
phase: P13-low-level-systems-unsafe-frees
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T514, T514d]
priority: 163
status: done
attempts: 1
paths: [std/mem/mod.ax, std/core/dma.ax, std/core/atomic.ax, std/core/arena, std/core/iter/adapters/vec_iter.ax, std/collections/idtable, std/alloc/mod.ax, tests/std/project/arena_drop, tests/std/collections/qa_iter_adapters.ax, tests/std/freestanding_core]
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, tasks/0455]
covers: [REQ-OWNER-011, REQ-CAP-143]
started: 2026-12-13 17:05:59
finished: 2026-12-13 20:06:36
---
# T514e — std layering for freestanding: `std.mem` DMA paths, `as_mut_view`, `std.core` closure

## Goal
The spec paths of SPEC-52 resolve as written (`use std.mem.DmaBuffer`, `std.core.atomic`), `DmaBuffer` offers
`as_mut_view()` (SPEC-52 Example 2, possible after T514d), and nothing under `std/core` depends on
`std.core.host.heap_*` (AXS-FRE-003: `std.core` is OS- and heap-free), so the freestanding audit oracle's
`HOSTED_ONLY` list shrinks to `std/alloc/{box,vec,sort}.ax` + `host_heap.ax`.

## Scope
- `std/mem/mod.ax`: `pub use std.core.dma.DmaBuffer` and `pub use std.core.dma.DmaTransfer`.
- `std/core/dma.ax`: `pub fn as_mut_view(self: mut_view<DmaBuffer<T>>) -> mut_view<T>` and
  `as_view(self: view<DmaBuffer<T>>) -> view<T>` (AXS-CAP-010).
- `std.core.atomic`: a module re-exporting the lock-free atomics of `std.sync.atomic` (no OS dependency), or
  the reverse if cleaner; both paths keep working.
- Move `std/core/arena` and `std/core/iter/adapters/vec_iter.ax` (they call `host.heap_*`) to `std.alloc`
  (e.g. `std.alloc.arena`, keep `std.alloc.Arena` as SPEC-52 names it), update importers
  (`std/collections/idtable`, `tests/std/project/arena_drop`); keep a deprecated re-export only if a
  `compiler/` or `tests/selfhost` user needs the old path (grep first; `compiler/` is outside paths — if the
  self-host compiler imports `std.core.arena`, keep the old path as a re-export and say so).
- `tests/std/freestanding_core`: switch tests to `std.mem.DmaBuffer`, use `as_mut_view` in `foreign_dma.ax`,
  shrink `HOSTED_ONLY` in `zero_os_imports_oracle.py` (the `ui_dma_*` tests were re-pinned by T514d).

## Acceptance
- [ ] SPEC-52 Example 2, unchanged except for a simulated device completion word and a static-array-backed
  `StaticBumpAlloc` (as in `foreign_dma.ax`), compiles as a test under `tests/std/freestanding_core` with
  `--profile freestanding` and runs natively with an observable `exit: 42` and zero OS imports.
- [ ] `zero_os_imports.test` passes with `std/core` containing no `host.heap_*` user.
- [ ] `tests/std/freestanding_core`, `tests/std/project`, `tests/std/collections`, `tests/std/arena` pass;
  the self-host compiler still builds (`build_axiomc.py` FIXED-POINT OK).
- [ ] Report `_workspaces/reports/T514e-report.md` with exact `## Files changed`.

## Out of scope
- Compiler changes; `@global_allocator` dispatch (T514b).

## Notes
- Build/test in the snapshot (`python tools/build_axiomc.py --out build-snap-T514e/build`).
- Canonical syntax: `=` only, `.` paths, `pub use a.b.C`.

## Log
- 2026-12-09 created by architect (triage of T514 follow-ups, ADR-0058 D5 and T514 report §Follow-ups 7)
- 2026-12-13 17:05:59 started (attempt 1) T514e-impl
- 2026-12-13 20:06:36 accepted by QA -> done
