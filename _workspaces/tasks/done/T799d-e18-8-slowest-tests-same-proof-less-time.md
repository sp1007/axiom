---
id: T799d
title: E18.8 — The slowest tests prove the same in much less time (22 tests take half of the suite)
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T798, T799c]
priority: 11
status: done
attempts: 1
paths: [tests/opt/optir_verify_bounds, tests/run/opt_alias, tests/run/opt_loops, tests/run/opt_bce, tests/build/stage1_bundle, tests/std/float_fmt, tests/selfhost/obj_link_driver, tests/selfhost/driver, tests/selfhost/stage1, tests/selfhost/drop, tests/selfhost/backend, tests/selfhost/opt, tests/selfhost/interp_opt, tests/selfhost/own_mir_verify]
locks: [tests/ci-hosted.list, tests/ci-hosted-linux.list]
spec: [spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-26 14:06:59
finished: 2026-12-27 05:11:22
---
# T799d — E18.8 — The slowest tests prove the same in much less time (22 tests take half of the suite)

## Goal
A task that touches `std/core` or a central compiler module gets its gate result within the 240 minutes of `axiom-qa.md`. T651e (2026-12-24, 11 source files, `std/core/host.ax` among them): 1795 affected ids,
planned 5 h 34 min at `-j 2`. Recorded seconds (`durations.json`, all modes): `opt/optir_verify_bounds/strict_probe_bce` 3308, `selfhost/obj_link_driver/qa_obj_link_driver_smoke` 2358,
`run/opt_alias/qa_t545_strict_interp` 2305, `selfhost/driver/qa_driver_full_interp` 2299, `build/stage1_bundle/reduced_compiler` 2075, `opt/optir_verify_bounds/strict_probes` 1907,
`build/stage1_bundle/full_stage1_parity` 1475, `qa_obj_link_driver_diff` 1120, `qa_driver_full_native` 1119, `selfhost/stage1/stage1_bootstrap` 1080, and so on. The whole suite takes 16.8 h, the first 22 ids about half.

## Scope
- For each of the 22 slowest ids: what does it prove, where does its time go (compiling a bundle, the interpreter, repeated builds of the same compiler, the number of programs)?
- Save time without losing proof: share one build between the ids of a group, build a bundle once for its native modes, compile only what the test needs, stop building the same compiler twice in one run,
  split a test so that a small change selects only the part that can observe it.
- No assertion, program, mode or optimisation level is removed without naming the test that still proves the same, with a mutation that this test catches.

## Acceptance
- [ ] Table in the report: seconds before and after per id, measured one after the other on the same machine; sum of the 22 ids at most 50 %.
- [ ] For every changed test at least one mutation of the compiler (or of a golden) that it caught before and catches now.
- [ ] Every id that disappears is listed with its replacement; coverage of modes (interp, native, native-O1) is the same.
- [ ] Task gate passes; report `_workspaces/reports/T799d-report.md` with exact `## Files changed`.

## Out of scope
- The speed of the compiler itself (T799), the result cache (T799c), rules of the gate.

## Log
- 2026-12-24 created by orchestrator (gate plan of T651e; `durations.json`)
- 2026-12-26 14:06:59 started (attempt 1) T799d-impl
- 2026-12-27 05:11:22 accepted by QA -> done
