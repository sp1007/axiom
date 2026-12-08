---
id: T476a
title: Fix — abi/win64_simd/win64_vec_abi_lir fails with AX_TARGET_FEATURE_MISMATCH since T476 (caller of `@target_feature("avx2")` fn lacks the feature); CI red
phase: P12-numeric-floating-point-simd
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T476]
priority: 10
status: done
attempts: 1
paths: [tests/abi/win64_simd/win64_vec_abi_lir.ax, _workspaces/baseline-failures.txt]
locks: []
spec: [spec/SPEC-44-cpu-features-multiversioning.md, spec/SPEC-43-simd-backend.md]
covers: [REQ-SIMD-051]
started: 2026-12-09 01:28:43
finished: 2026-12-09 03:15:35
---
# T476a — Fix the T470 vector-ABI LIR test for the T476 call-site feature rule

## Goal
GitHub CI (`tools/ci_hosted.py`) has been red since afe88fb0 (T476) with exactly one failing id:
`abi/win64_simd/win64_vec_abi_lir.test` — `error[AX_TARGET_FEATURE_MISMATCH]` at line 34
(`pass_ret_v256(b, b)` called from `call_chain`, which has no `@target_feature("avx2")`). The
diagnostic is correct under SPEC-44 (T476); the T470 test predates the rule. It fails locally too;
the T476 gate's affected set missed it and no periodic full run has happened since.

## Scope
- Add `@target_feature("avx2")` to `fn call_chain` in `tests/abi/win64_simd/win64_vec_abi_lir.ax`
  (verified in scratch: `inspect --emit=lir` exits 0 and every `stdout-contains` line of the `.test`
  still matches). Do not weaken the `.test` expectations.

## Acceptance
- [ ] `python tools/axtest.py --compiler <snapshot>/axiomc2.exe abi/win64_simd` all PASS.
- [ ] Remove the `abi/win64_simd/win64_vec_abi_lir.test` baseline entry (admitted 2026-12-09).
- [ ] `python tools/ci_hosted.py --check` OK; smoke + archcheck clean.
- [ ] Report `_workspaces/reports/T476a-report.md` with exact `## Files changed`.

## Log
- 2026-12-08 23:40 created by orchestrator after the owner reported CI failures (CI logs of runs 2b0872ef..df8c364b inspected; earlier float_const/drop_symbols failures were already fixed).
- 2026-12-09 01:28:43 started (attempt 1) 
- 2026-12-09 03:15:35 accepted by QA -> done
