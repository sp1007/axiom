---
id: T442a
title: Fix `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`: the native leg exits 103
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T442]
priority: 13
status: done
attempts: 1
paths: [tests/selfhost/obj_link_driver, compiler/obj_link_driver, compiler/link, compiler/obj, tests/selfhost/goldens/obj_link_driver, _workspaces/baseline-failures.txt]
locks: [_workspaces/baseline-failures.txt]
spec: [spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md, spec/SPEC-20-selfhost.md]
covers: [REQ-TST-095, REQ-TST-046]
started: 2026-12-29 08:21:08
finished: 2026-12-29 08:57:03
---
# T442a — Fix `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`: the native leg exits 103

## Goal
The bundle fails on its native leg at HEAD df6737fc with exit 103 (`-O1` at HEAD not yet confirmed). Gates list it as
known or deferred, so nothing checks the differential obj/link/driver corpus.

## Scope
- Reproduce at HEAD, native `-O0` and `-O1`; state both. Find what exits with 103 (the failing case) and the first commit
  that fails, using the cached compilers of accepted snapshots.
- Fix the compiler defect or the generator case, whichever is wrong. A corpus case is not removed or added to
  `known_divergent.txt` to get green. A defect outside `paths` is reported with a minimal repro for a split.
- The bundle is generated (`gen_obj_link_driver_tests.py`) and never edited or committed.

- Also `selfhost/obj_link_driver/qa_t442_obj_link_driver_bounds.test`, which fails at HEAD df6737fc: `main_42.ax --emit=obj -O1` gives 292 bytes,
  expected 302 (T066-qa.md, Round 2). Find the commit that changed the object. If the shorter code is right, regenerate the expected blob from its
  oracle and say why; otherwise fix the compiler.

## Acceptance
- [ ] The id passes in `build-snap-T442a`, native `-O0` and `-O1`, with its `// stdout: OK` line;
      `qa_obj_link_driver_smoke.ax` passes.
- [ ] A compiler defect gets a small regression test under `tests/selfhost/obj_link_driver`.
- [ ] `qa_t442_obj_link_driver_bounds.test` passes and still fails for a changed object.
- [ ] Both lines are removed from `_workspaces/baseline-failures.txt`; `FIXED-POINT (O1) OK` if `compiler/` changed; report
      `_workspaces/reports/T442a-report.md`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-28 created by axiom-architect (full sweep 18, HEAD df6737fc; `_workspaces/reports/fullrun-18.md`)
- 2026-12-28 architect (unblock-T066): added `qa_t442_obj_link_driver_bounds.test`
- 2026-12-29 08:21:08 started (attempt 1) T442a-impl
- 2026-12-29 architect: impl BLOCKED on golden fixtures outside paths; extended with goldens dir + baseline file.
- 2026-12-29 08:57:03 accepted by QA -> done
