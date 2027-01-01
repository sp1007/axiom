---
id: T408a
title: E11.2 — `axiomc run` takes functions called `writer...`, `reader...`, `worker...`, `thread...`, `t1` for threads and mixes their steps
phase: P11-concurrency-async
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 11
status: done
attempts: 1
paths: [compiler/interp, compiler/interp_opt, compiler/driver/opts.ax, tools/axtest.py, tests/conformance/p11/e11_2_atomics, tests/run/interp_call_order, tests/run/concurrency/atomics_oracle, tests/run/unsafe/oracle_ub]
locks: [spec/SPEC-32-threads-sync.md]
spec: [spec/SPEC-32-threads-sync.md, spec/SPEC-03-core-semantics.md]
covers: [REQ-ATM-006]
started: 2027-01-01 18:10:19
finished: 2027-01-01 20:46:19
---
# T408a — E11.2 — The interpreter takes functions for threads, by name

## Goal
`interp_classify_thread_fn` (`compiler/interp`, since T408) looks at the **name** of a called function. Names that begin with one of its six prefixes, or are `t0` to `t7` (also `t1_...`), run as simulated threads: two calls in a row are mixed step by step, and ordinary memory between them counts as a data race.
No program asked for this, and native code runs the calls in order. Since the interpreter is the oracle of the tests, a right program looks wrong, and a wrong one may look right. Programs in `_workspaces/reports/T408a/`:
- `names.ax`: native `head body tail sum 3`, interpreter `bodyhead  tail sum 3`.
- `race.ax`: native `3`, interpreter `AX_UNSAFE_INTERP_UB` (data race).

## Scope
- The name of a function never changes how it runs. Remove the rule from `axiomc run`, comptime and the tests.
- The litmus tests of T408 need simulated threads: write them with `std.thread` (the scheduler runs it since T428s), or start the simulation with a hidden flag given by the test file, never by a name. They must still find the same races and the same allowed results.
- Look for other behaviour that hangs on names in `compiler/interp`, `compiler/interp_opt`, `compiler/types`, `compiler/mir` and `compiler/own` (the two 15-character names in the same function too). Names of std items found by their path are fine; names of user functions are not. List all in the report.

## Acceptance
- [ ] `names.ax` and `race.ax` give the native output in interp, `-O0`, `-O1`; also a test in `tests/run/interp_call_order` with every prefix of the old rule, one argument, results, recursion, calls in a loop and in closures.
- [ ] All tests of `e11_2_atomics` and `concurrency` pass without a weaker expectation; a planted race is still reported.
- [ ] Renaming test: 200 programs of `fuzz_native.py` with function names from the old rule give the same interpreter output as with neutral names.
- [ ] Full `run/`, `ui/`, `conformance/`; `FIXED-POINT (O1) OK`; report `_workspaces/reports/T408a-report.md` with exact `## Files changed`.

## Out of scope
- New features of the schedule explorer. `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T599r (found by a fuzzer whose functions were called `t0`, `t1`)
- 2027-01-01 18:10:19 started (attempt 1) T408a-impl

- 2027-01-02 architect: paths extended per BLOCKED round 0.

- 2027-01-02 architect: paths extended per QA FAIL round 1.
- 2027-01-01 20:46:19 accepted by QA -> done
