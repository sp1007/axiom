---
id: T514a
title: E13.3 fix — freestanding link emits unreachable std.future trace_poll (AX_LINK_UNDEFINED_SYMBOL __ax_host_print) with ForeignBox + Drop T
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T513, T514]
priority: 20
status: done
attempts: 1
paths: [compiler/link/gc, compiler/driver/pipeline.ax, compiler/link/linker.ax, tests/link/freestanding_reachability]
locks: []
spec: [spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, tasks/0359, tasks/0455]
covers: [REQ-OWNER-011, REQ-LNK-231]
started: 2026-12-09 03:11:28
finished: 2026-12-09 10:42:27
---
# T514a — E13.3 fix: freestanding image emits unreachable `std.future.trace_poll`

## Goal
A `--profile freestanding` program that owns a type with its own `Drop` through a std generic owner
(`std.alloc.ForeignBox<T, A>`, `AllocBox<T, A>`, `VecIn<T>`) links with zero OS imports. Today it fails
deterministically with `AX_LINK_UNDEFINED_SYMBOL '__ax_host_print' ... (in function 'trace_poll')`:
`std.future.trace_poll` / `trace_suspend` are emitted although no root reaches them (SPEC-52 AXS-FRE-021
item 4, ADR-0058 D4). This breaks REQ-OWNER-011 kernel use (every kernel owns Drop types).

## Scope
- Reproduce with the 20-line program in `_workspaces/reports/T514-qa.md` §"Reproduction of the intermittent
  link failure" (`axiomc2 build --std-root std --profile freestanding -o q.exe qa_probe.ax`); the T514 report
  §Follow-ups 5 lists variants that reproduce only with some names/layouts.
- Find the root cause. Suspects, in order: the `<std>` helper emission pass in
  `compiler/driver/pipeline.ax` (~line 8118, "Emit non-generic `<std>` helper functions only when reachable")
  keys reachability by `symbol.v` in an open-addressing table (`pipe_std_sym_insert` / `std_sym_hit`) — a
  collision or a key of 0 would mark an unrelated std function reachable, which matches the name/layout
  dependence; drop glue of a generic owner instance not being walked as a call edge; link GC
  (`compiler/link/gc`) not running before the undefined-symbol check for freestanding images.
- Fix the root cause in the compiler (never by editing `std/future`): emission must follow call-graph
  reachability from the roots exactly and must not depend on symbol numbering, hashing or source layout.
- If the fix is the hash table, add a unit-style regression in the test directory that forces a collision
  (e.g. many std candidates) and checks only reachable helpers are emitted.

## Acceptance
- [ ] `tests/link/freestanding_reachability/` holds the QA repro (`ForeignBox<T, Del>`, `T: Drop`, plain
  `@entry _start`) plus at least three name/layout variants and an `AllocBox`/`VecIn` variant, each built with
  `--profile freestanding`, run natively with an observable `exit: 42`, and the PE import directory checked
  empty (reuse `tests/std/freestanding_core/zero_os_imports_oracle.py` logic or a sibling oracle).
- [ ] A test asserts `trace_poll` is absent from the image symbol/section dump of the repro (no unreachable
  std function emitted).
- [ ] `tests/std/freestanding_core` and `tests/link/freestanding` still pass; hosted programs that do call
  `std.future.trace_poll` still link and print.
- [ ] Report `_workspaces/reports/T514a-report.md` states the root cause with evidence and has an exact
  `## Files changed`.

## Out of scope
- `@global_allocator` dispatch (T514b), `PanicInfo` forwarding (T514c). Editing `std/` or `docs/`.

## Notes
- `compiler/driver/pipeline.ax` is shared (also T514b, T514c): edit only the emission-set code there.
  If the root cause is elsewhere in `compiler/` (e.g. `compiler/mir` mono/drop glue), report it as a blocker
  with the evidence instead of widening `paths:` yourself.
- Build/test inside the task snapshot: `python tools/build_axiomc.py --out build-snap-T514a/build`, then
  `python tools/axtest.py --compiler build-snap-T514a/build/axiomc2.exe --exclude-requires axiom0-internal`.
- Canonical syntax (`axiom-syntax`): `=` only, `.` paths.

## Log
- 2026-12-09 created by architect (triage of T514 follow-ups, ADR-0058 D4)
- 2026-12-09 03:11:28 started (attempt 1) 
- 2026-12-09 10:42:27 accepted by QA -> done
