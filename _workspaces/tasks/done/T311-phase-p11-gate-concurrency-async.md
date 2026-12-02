---
id: T311
title: Phase P11 gate — Concurrency & async
phase: P11-concurrency-async
owner: axiom-qa
reviewer: axiom-architect
model: opus
gate_model: opus
depends: [T211, T088, T089, T090, T400, T401, T402, T403, T404, T405, T406, T407, T408, T409, T410, T411, T412, T413, T414, T415, T416, T417, T418, T419, T420, T421, T422, T423, T424, T425, T426, T427, T428, T429, T434, T435, T436, T430, T431, T432, T433, T438, T439, T440, T441, T442, T443, T444, T445, T446, T447, T448, T449, T421a, T422a, T422b, T422c, T444a, T444b, T444c, T164, T423a, T423b, T423c, T423d, T423e, T423f, T445a, T428a, T428b, T428c, T428d, T428e, T428f, T428r, T428s, T428t, T428u, T428v, T428w, T504b]
priority: 311
status: done
attempts: 1
paths: [tests/conformance/p11, _workspaces/reports/phase-P11-review.md]
spec: [spec/ROADMAP.md, spec/SPEC-30-concurrency.md, spec/SPEC-31-atomics.md, spec/SPEC-32-threads-sync.md, spec/SPEC-33-async.md, spec/SPEC-34-executors-fibers.md, spec/SPEC-35-async-io.md]
covers: [REQ-ASY-167, REQ-ASY-168]
started: 2026-12-02 21:51:25
unblocks: 1
finished: 2026-12-03 06:08:26
---
# T311 — Phase P11 gate: Concurrency & async

## Goal
Certify that phase P11 meets the exit criteria of every epic (`E11.1`–`E11.6`) in `spec/ROADMAP.md` §3 and that all 421 requirements mapped to the phase (`T088`–`T090`, `T400`–`T428`) are implemented and verified under both the MIR interpreter oracle and native Windows x86-64 execution.

## Scope
- Run the full suite on `axiomc2.exe` (`--exclude-requires axiom0-internal`) and run each P11 epic's exit-criterion conformance suite (`tests/conformance/p11/e11_1_concurrency` through `tests/conformance/p11/e11_6_async_io` and `tests/perf/p11_executor`).
- Verify `python .claude/skills/axiom-tasks/scripts/reqcov.py --phase P11-concurrency-async` and `reqcov.py --strict`: every requirement mapped to P11 is implemented (`done`) with 0 gaps and 0 problems.
- E11.6 direct forms: confirm that T428a–T428f replaced the T428 workarounds (F1–F8) with direct-form tests, and rewrite the "Implementation limits the tests are written around" section of `tests/conformance/p11/e11_6_async_io/README.md` to list only limits that remain (none expected).
- Collect the phase conformance summary into `tests/conformance/p11/` and write the phase review `_workspaces/reports/phase-P11-review.md` (starting with a Vietnamese `## Tóm tắt` section).

## Acceptance
- [ ] Every epic exit criterion (`E11.1` race conformance, `E11.2` atomic litmus under oracle + native stress, `E11.3` native thread/sync stress, `E11.4` async conformance, `E11.5` executor benchmarks + structured cancellation, `E11.6` async file/socket tests) is demonstrated with commands and results in the QA report.
- [ ] Full suite green under `axiomc2.exe` (`0 FAIL`, `WEAK-NATIVE 0` on all P11 tests; gate rule R9: PASS or BLOCKED); `reqcov.py --strict`, `harness_check.py`, and `archcheck.py` exit 0.
- [ ] `_workspaces/reports/phase-P11-review.md` and `_workspaces/reports/T311-report.md` written with exact `## Files changed`.

## Out of scope
- Implementing new features; any defect discovered by the gate is filed as a follow-up task by the architect.

## Notes
- Depends on planning task `T211`, original P11 tasks `T088`–`T090`, and all expanded P11 tasks `T400`–`T428` (32 implementation/spec/conformance tasks across `E11.1`–`E11.6`).

## Resume notes (architect, unblock-T311, 2026-12-02)
- Attempt 1 certified every P11 epic (205/205, `WEAK-NATIVE 0`), reqcov/harness/archcheck green, and was blocked only by
  `link/dll/gnu_ld_run.test` (7 programs from T504, outside P11). `T504b` (priority 0) fixes it; T311 now depends on it.
- Keep the on-disk work from attempt 1 (it is under this task's `paths:`): `tests/conformance/p11/README.md`, the
  `litmus_atomic_ptr_tagged_epoch.ax` UB-06 fix, `e11_6_async_io/direct_mt_taskgroup_io.ax`, the rewritten
  `e11_6_async_io/README.md`, the comment fixes in four E11.6 tests, and `_workspaces/reports/phase-P11-review.md`.
  Update the review (§3–§5) with the re-gate results instead of rewriting it.
- Re-gate: rebuild `axiomc2.exe` in a fresh snapshot on the new HEAD, re-run the P11 suites, and run the COMPLETE
  Tier-2 suite (`--no-cache -j 2`, baseline check) INCLUDING all `tests/selfhost/**` ids (not run in attempt 1);
  `link/dll/gnu_ld_run.test` must PASS. Any new failure outside the baseline → BLOCKED with evidence (R9).
- The `compiler/interp` affected-map gap (§4.1) is handled by `T449f`; T311 does not depend on it.

## Log
- 2026-10-06 02:23:54 covers += REQ-ASY-167, REQ-ASY-168 (metadata only)
- 2026-11-03 00:10:00 updated depends to include T400-T428 in T211 (P11 phase planning)
- 2026-11-13 07:40:00 depends += T434, T435, T436, T430, T431, T432, T433 (ADR-0041 baseline fix tasks; the phase gate runs `--no-cache` and needs an empty-or-admitted baseline)
- 2026-11-25 depends += T428a, T428b, T428c, T428d, T428e, T428f (T428 follow-ups F1–F8: spec violations and interp/native divergences in async I/O; `_workspaces/reports/triage-2026-11-25-T428.md`)
- 2026-12-02 13:19:20 started (attempt 1) T311-impl
- 2026-12-02 16:16:05 block: P11 passes, but full non-selfhost run: link/dll/gnu_ld_run.test FAIL — 7 programs added by T504 (b60c0f32) misbehave under GNU ld: B1 __imp_ refs to program-defined C-ABI callbacks (cmp_i32/cmp_abs/twice); B2 4 dynamic @addr base+offset programs crash 0xC0000005 under ld; needs axiom-backend fix task; also tools/affected_map.txt compiler/interp row too narrow
- 2026-12-02 16:19:25 unblocked (cycle 1) 
- 2026-12-02 21:51:25 started (attempt 1) T311-impl
- 2026-12-03 06:08:26 accepted by QA -> done
