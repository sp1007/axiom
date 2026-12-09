---
id: T514b
title: E13.3 — @global_allocator dispatch: lower heap_alloc/heap_realloc/heap_free to the registered GlobalAlloc static (interp + native)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T512, T513, T514, T514a]
priority: 161
status: done
attempts: 1
paths: [compiler/mir, compiler/interp, tests/run/global_allocator, tests/std/global_alloc_dispatch]
locks: [compiler/driver/pipeline.ax]
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, 0143, tasks/0359, tasks/0455, tasks/0471]
covers: [REQ-OWNER-011, REQ-FFI-005]
started: 2026-12-09 10:42:51
finished: 2026-12-09 17:00:06
---
# T514b — E13.3: `@global_allocator` dispatch

## Goal
In a binary that defines `@global_allocator static A: G` (`G: std.core.alloc.GlobalAlloc`), every heap
request of `Box`, `Vec`, `String` and any other user of `std.core.host.heap_alloc / heap_realloc / heap_free`
goes to `G.alloc` / `G.dealloc` of `A`, in `--interp` and native, in every profile (SPEC-52 AXS-FRE-012
item 3, ADR-0058 D2). A freestanding/kernel program can then use `Box`/`Vec` on its own heap with zero OS
imports (REQ-OWNER-011: "an OS-free core layer with `@global_allocator` ... hooks").

## Scope
- Lowering (before the runtime-capability closure, AXS-FRE-021): `heap_alloc(size, align)` →
  `G.alloc(view(A), Layout { size, align })`; `heap_free(p, size, align)` with non-null `p` →
  `G.dealloc(view(A), p, Layout { size, align })`; `heap_realloc(p, old, new, align)` → alloc new, copy
  `min(old, new)` bytes, dealloc old (null result: `p` untouched, return null). Choose the layer (MIR rewrite
  of the intrinsic call, or a synthesized shim function per binary) and justify it in the report; MIR and
  interp must see the same semantics (the interp is the oracle).
- The rewritten binary has no `HeapAlloc` host dependency: `--profile freestanding|kernel` accept `Box.new`
  with a `@global_allocator` and still reject it without one (`AX_DRIVER_PROFILE_FORBIDDEN_CAP`).
- Hosted binaries without `@global_allocator` are unchanged (byte-identical output for an existing test).
- Probe and, if true, fix the T514 observation "`std.alloc.box.box_new<T>(..)` with a Drop `T` did not run
  `Drop` under `--interp`" (T514 report §Follow-ups 6) — `Box<T: Drop>` must drop its value then free
  through the allocator, in both modes.

## Acceptance
- [ ] `tests/run/global_allocator/`: hosted program with a counting `@global_allocator` (static counters,
  backed by a static byte array) where `Box`, `Vec` growth and `String` push go through it; stdout reports
  alloc/dealloc counts and they match; interp, native, native-O1.
- [ ] `tests/std/global_alloc_dispatch/`: `--profile freestanding` `@entry` program using `Box.new` and
  `Vec.push` on a `std.alloc.StaticBumpAllocator` registered as `@global_allocator`; `exit: 42`; PE import
  directory empty (oracle as in `tests/std/freestanding_core/zero_os_imports.test`); interp + native.
- [ ] `Box<T>` with `T: Drop` runs `Drop` exactly once before the allocator's `dealloc`, interp and native
  (observable order in stdout or an exit code).
- [ ] UI test: freestanding `Box.new` without `@global_allocator` still fails with
  `AX_DRIVER_PROFILE_FORBIDDEN_CAP`.
- [ ] Every native test checks an observable result (no `assert()`-only test); report
  `_workspaces/reports/T514b-report.md` with exact `## Files changed`.

## Out of scope
- Making `Box`/`Vec`/`String` generic over an allocator; per-call allocator parameters; `std/` edits
  (if a std change is unavoidable, stop and report it as a blocker).

## Notes
- `compiler/driver/pipeline.ax` is shared (also T514a, T514c) — edit only what the lowering needs there.
- `@global_allocator` validation already exists (T512: `compiler/types/typeck.ax`, `compiler/hir`); the
  registered item is found the way `pipe_find_panic_handler` finds the panic handler.
- Build/test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T514b/build`).

## Log
- 2026-12-09 created by architect (triage of T514 follow-ups, ADR-0058 D2)
- 2026-12-09 10:42:51 started (attempt 1) 
- 2026-12-09 17:00:06 accepted by QA -> done
