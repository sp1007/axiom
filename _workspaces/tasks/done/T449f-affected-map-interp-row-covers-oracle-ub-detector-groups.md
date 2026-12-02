---
id: T449f
title: Gate tooling — affected_map `compiler/interp` row selects every P11 conformance group and the unsafe oracle-UB groups
phase: P11-concurrency-async
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T449d]
priority: 40
status: done
attempts: 1
paths: [tools/affected_map.txt]
spec: [spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-TST-056]
started: 2026-12-02 21:51:29
finished: 2026-12-02 22:15:38
---
# T449f — Interpreter changes must select the groups whose interp leg they can change

## Why
The P11 gate (T311, `_workspaces/reports/phase-P11-review.md` §4.1) found
`tests/conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax` failing in `interp` after T542 added the
SPEC-50 UB-06 oracle detector to `compiler/interp`. T542's gate did not run it: the `compiler/interp` row of
`tools/affected_map.txt` lists only `tests/run/basic`, `tests/run/intrinsics`, `tests/run/async`, `tests/ui/async`,
`tests/std/async`, `e11_4_async`, `e11_5_executors` and `tests/selfhost/interp`. The oracle's UB detectors and
scheduler affect the interp leg of the concurrency and unsafe groups most directly; those must be in the row (the
rest of the suite stays with the smoke set and the periodic full run).

## Scope
1. `compiler/interp` row: replace the two `e11_4_async` / `e11_5_executors` targets with `tests/conformance/p11`
   (all six P11 epics, 78 files) and add `tests/run/unsafe` (oracle-UB, alias and compiler-site detector tests).
   Add `tests/conformance/p13` only if it is tracked at HEAD when you run (T505 may still have it untracked; the
   rule for untracked targets is in the file header).
2. Measure the row's wall time with `python tools/axtest.py --affected ... -j 2` (or run the row's targets directly)
   and record it in the report; if it exceeds ~30 min at `-j 2`, keep `tests/conformance/p11` and drop to
   `tests/run/unsafe/oracle_ub*` subdirectories, recording the choice.
3. `python tools/axtest_affected.py --check-map` passes.

## Acceptance
- [ ] Row updated; `axtest_affected.py --check-map` exit 0; an `--affected` dry run for a change to
      `compiler/interp/` lists `conformance/p11/e11_2_atomics` and `run/unsafe/oracle_ub` ids.
- [ ] Report `_workspaces/reports/T449f-report.md` with the measured wall time and an exact `## Files changed`.

## Out of scope
- Other rows; `tools/axtest.py`, `tools/taskgate.py`; `docs/`.

## Log
- 2026-12-02 created by architect (unblock-T311, gate finding §4.1)
- 2026-12-02 21:51:29 started (attempt 1) T449f-impl
- 2026-12-02 22:15:38 accepted by QA -> done
