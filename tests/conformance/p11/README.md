# Phase P11 — Concurrency & Async Conformance Summary (`tests/conformance/p11`)

Phase gate: `T311` (`spec/ROADMAP.md` §3 P11, epics `E11.1`–`E11.6`). Phase review:
`_workspaces/reports/phase-P11-review.md`. Each epic directory has its own `README.md` with the per-test rules.

| Epic | Directory | Spec | Exit criterion (ROADMAP) | Test files | Results (T311 gate, `--no-cache`) |
|---|---|---|---|---|---|
| E11.1 Concurrency semantics | `e11_1_concurrency/` | SPEC-30 | race conformance suite green | 14 (9 `ui`, 4 `run`, 1 MIR golden) | 22/22 PASS |
| E11.2 Atomics & memory ordering | `e11_2_atomics/` | SPEC-31 | litmus tests pass under oracle and native stress | 14 (6 litmus, 3 QA litmus, 3 oracle-UB, 1 `ui`, 1 MIR golden) | 32/32 PASS |
| E11.3 Threads & synchronisation | `e11_3_threads_sync/` | SPEC-32 | native stress suite | 10 (9 stress/negative bundles, 1 bundle-freshness check) | 26/26 PASS |
| E11.4 Async/await | `e11_4_async/` | SPEC-33 | async conformance | 18 (9 `run`, 9 `ui`) | 36/36 PASS |
| E11.5 Executors, fibers, structured concurrency | `e11_5_executors/` + `tests/perf/p11_executor/` | SPEC-34 | executor benchmarks + structured-cancellation tests | 10 (9 bundles, 1 freshness check) + 4 benchmarks (+ `tests/perf/p11_executor_interp_tick`) | 28/28 + 13/13 (`perf/p11_executor`) + 6/6 (`perf/p11_executor_interp_tick`) PASS |
| E11.6 Async IO integration | `e11_6_async_io/` | SPEC-35 | async file/socket tests | 14 (all live std) | 42/42 PASS |

Every `run` test executes in `interp`, `native` and `native-O1` and compares an exact `stdout:` line (or a
`stdout-contains:` plus `stderr-contains: BENCH` for the benchmarks); the gate run reported `WEAK-NATIVE 0`. The only
single-mode `run` tests are the three `e11_2_atomics/oracle_*` files, which check a diagnostic that only the MIR
interpreter (the oracle's UB detector) can produce.

Gate notes (T311):
- `e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax` had a SPEC-50 `UB-06` capability-alias violation (a raw-pointer
  read of a region uniquely locked by an active `mut_view` of the enclosing struct) that the T542 oracle detector
  started reporting; the test now hands each thread function a capability for only the field it owns.
- `e11_6_async_io/direct_mt_taskgroup_io.ax` (new) exercises the direct forms of the T428 follow-ups F1, F2, F6 and
  F7 together on a two-worker `Executor`; the E11.6 README lists no remaining implementation limits.
