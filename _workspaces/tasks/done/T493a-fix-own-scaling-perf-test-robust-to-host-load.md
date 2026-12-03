---
id: T493a
title: Fix — `perf/own_scaling` threshold check is robust to host load (no single wall-clock ratio)
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T493]
priority: 30
status: done
attempts: 1
paths: [tests/perf/own_scaling/own_scaling.py, tests/perf/own_scaling/own_scaling.test]
spec: [spec/SPEC-76-performance-contract.md, spec/decisions/ADR-0041-complete-suite-baseline-and-test-cache.md]
covers: [REQ-OPT-292]
started: 2026-12-03 06:09:28
finished: 2026-12-03 09:47:10
---
# T493a — `perf/own_scaling` robust to host load

## Goal
`perf/own_scaling/own_scaling.test` keeps detecting a superlinear `own` pass (the regression T485/T493 fixed) but no
longer fails because other agents load the shared 4-core machine. Found at the P11 gate (T311, Tier-2 run on
`450e97ca`): `own(200)=min 0.486s own(800)=min 3.953s ratio 8.13 limit 8.00` under 3 concurrent agents; alone 3/3 PASS
(ratio 5.77, median 5.54); the same 8.13 was seen in fullrun-2. The current check takes the minimum of three wall-clock
samples per size and compares one ratio with a hard limit of 8 (linear scaling would be 4).

## Scope
- Measure what the check means: the compiler's own `own`-pass time, not wall clock of a loaded machine. Preferred:
  process CPU time of the child (`GetProcessTimes` via `ctypes`, user+kernel) or the compiler's own pass timer output
  if one exists; keep wall clock only as diagnostic output.
- Add a load-aware confirmation: when the ratio exceeds the limit, re-measure (up to 2 more rounds, interleaving
  200/800 samples so load affects both sizes alike) and fail only if every round exceeds it.
- Keep the limit meaningful: a real quadratic `own` pass (ratio ≈ 16 for 4× input) must still fail. Prove it with a
  self-check mode or a documented manual mutation (e.g. temporarily a quadratic loop injected through an env var in
  the script's synthetic input generator, not in the compiler).
- The test stays in the full suite (no `nocache:` change needed unless the measurement method requires it; state it).

## Acceptance
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 perf/own_scaling` PASS 5/5 runs alone.
- [ ] PASS 3/3 while a second `axtest -j 2` run of an unrelated large group (`run`) executes concurrently; record ratios.
- [ ] Spot-proof that a superlinear input still FAILs (command and output in the report).
- [ ] No other test changed; `archcheck.py` clean.

## Out of scope
- Changing `compiler/own` (T493 already met the performance target).

## Notes
- Evidence: `_workspaces/artifacts/T311-r2/chunk-n01.json`, `_workspaces/reports/T311-qa.md`, `_workspaces/reports/phase-P11-review.md` §3.0.
- A wall-clock perf test that fails under load is a broken test, not a flaky admission (agents/axiom-qa.md cache hygiene).

## Log
- 2026-12-03 created by architect (T311 gate review, follow-up a)
- 2026-12-03 06:09:28 started (attempt 1) T493a-impl
- 2026-12-03 09:47:10 accepted by QA -> done
