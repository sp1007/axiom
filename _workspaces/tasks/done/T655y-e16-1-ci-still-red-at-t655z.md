---
id: T655y
title: E16.1 — CI still red at T655z (Windows bootstrap) on muse
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T655z]
priority: 0
ci_fix: true
status: done
attempts: 1
paths: [compiler/backend/session.ax, compiler/backend/verify_mc, compiler/target/isa, compiler/target/desc, tests/mc/isa_table, tests/selfhost/backend, tests/selfhost/isel, tests/run/derive_bodies, tests/perf/memory/stage1_stubs.txt, compiler/abi/table, tests/run/target_desc]
spec: [spec/SPEC-81-target-desc-isa-conformance.md]
covers: []
started: 2026-12-30 22:10:00
finished: 2026-12-30 23:25:22
---

# T655y — CI still red at T655z

CI on branch `muse`: last green 9ebd0ff2 (T699a), first red f8bd9288
(T655), still red at 5de23238 (T655z, run 52848679380). Failed step
(via `ci_status.py`, 2026-12-31 05:07 +07): Windows x64 "Bootstrap
axiom0 -> Stage-1 -> Stage-2 -> Stage-3 (+ Linux cross compiler) and
check the fixed point" (`tools/build_axiomc.py --out build-ci/build
--stage 3 --force --target x86_64-linux` on the Windows runner).
Actions logs are not readable from here (401/403); `ci_status.py` is
also intermittently rate-limited (exit 4).

T655z fixed the Linux-visible cause (Machine IR verifier rejected
scalar lane insert; `member_kinds` green locally, stage-3 fixed point
OK, `axiom0_parse_check.py` OK at HEAD 5de23238 — rechecked
2026-12-31). The Windows bootstrap leg still fails, so a second cause
remains. Candidates, reproduce before assuming:

- The verifier (T655) firing while stage-1 compiles the compiler
  itself for the Windows target (Windows-only std/driver code paths
  the Linux build never emits), e.g. another valid instruction form
  the ISA table / verifier does not accept.
- Frozen axiom0 miscompiling the new verifier code (u128 mask
  arithmetic in `compiler/backend/verify_mc` / `session.ax`, pointer
  bindings without explicit type annotation) so stage-1's verifier
  rejects valid code or crashes. Parse is fine; semantics may not be.
- Stage-1 stub list `tests/perf/memory/stage1_stubs.txt` stale after
  T655 added functions on the smoke path (stage0-guard rc=97);
  HANDOFF says it is re-recorded with
  `tools/bootstrap.py --record-stage1-stubs` on Windows — check
  whether the same list can be derived/verified on Linux.
- Fixed-point mismatch or memory cap in the Windows chain.

Reproduce locally as far as Linux allows: clean snapshot of HEAD,
stage-3 build, compile the compiler bundle for the Windows target if
the toolchain supports it from Linux, run the hosted subsets, and
inspect T655/T655z diffs for axiom0-hostile constructs. Fix the root
cause — never weaken the verifier, never remove tests, baselines or
CI steps to get green. Add a guard test for the failure class.

Note: T559d and T599f are QA PASS and waiting; their accept is
blocked while CI is red. Their uncommitted changes sit in the main
tree — do not touch, stage or revert them; work in the snapshot.

## Acceptance
- [ ] Windows-bootstrap failure root-caused (reproduced locally or proven from code) and fixed without weakening tests or the verifier.
- [ ] Targeted + smoke + archcheck green; `axiom0_parse_check.py` OK on the snapshot.
- [ ] Guard test added for the failure class, or report explains why none can run on Linux and what CI will prove.
- [ ] Report `_workspaces/reports/T655y-report.md` with exact `## Files changed`, listing anything not verified locally.

## Log
- 2026-12-31 architect: opened from CI still red at 5de23238 (T655z); T559d/T599f accept blocked until this lands.
- 2026-12-31 architect: impl round 0 root-caused it — frozen axiom0 has no i128/u128 type, T655 put u128 masks into the Windows bundle; fix converts masks to Mask128 {lo,hi}. Paths extended with compiler/abi/table + tests/run/target_desc: impl proved run/target_desc fails (AX_TYPE_MISMATCH) until validate_saved_masks callers there convert too. Acceptance bar unchanged.
- 2026-12-30 22:10:00 started (attempt 1) 
- 2026-12-30 23:25:22 accepted by QA -> done
