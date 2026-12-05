---
id: T549a
title: Fix — CI hosted failure: conformance/p11/e11_5_executors/fiber_switch_conformance.ax [native-O1] crashes (0xC0000005)
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: []
priority: 15
status: done
attempts: 1
paths: [tests/conformance/p11/e11_5_executors/fiber_switch_conformance.ax]
locks: [compiler/opt, compiler/mir, compiler/target/x64, compiler/lir, compiler/types, compiler/traits]
spec: [spec/decisions/ADR-0054-external-review-remediation.md]
covers: []
started: 2026-12-04 18:24:21
finished: 2026-12-05 07:31:08
---
# T549a — Fix `fiber_switch_conformance.ax [native-O1]` compiler crash (0xC0000005)

## Why
First hosted GitHub Actions CI run (`T499f`, `windows-latest`, `--compiler build-ci/build/axiomc.exe`, `axtest -j 2 --timeout-scale 3.0 --no-cache`) passed `6552/6667` (`archcheck` 0 violations, `24.6 min`), with a **single failure**:
```
CRASH   conformance/p11/e11_5_executors/fiber_switch_conformance.ax [native-O1]: `axiom0 build` died with status 3221225477
```
(`3221225477 == 0xC0000005` Windows `STATUS_ACCESS_VIOLATION` inside `axiomc.exe build -O1` when compiling `fiber_switch_conformance.ax` on a fresh `windows-latest` runner).

Per `T499f` Acceptance: a hosted failure becomes a fix task for the failing area, never a weakened `tests/ci-hosted.list`.

## Scope
1. Reproduce and isolate the root cause of `axiomc.exe build -O1 tests/conformance/p11/e11_5_executors/fiber_switch_conformance.ax` crashing with `0xC0000005` (`3221225477`).
   - Check uninitialized reads, out-of-bounds arena/vector indexing, `-O1` optimizer passes (`opt/`), LIR/x64 codegen, or stack overflow in `axiomc.exe` (note: test under both clean `build-ci/build/` fresh checkout layout and repeated runs / `-O1` debug build to catch latent UB/memory bugs).
2. Fix the compiler bug cleanly in `compiler/` (within `SPEC-00 §9` self-host subset, without weakening `fiber_switch_conformance.ax` or `tests/ci-hosted.list`).
3. Verify `fiber_switch_conformance.ax` passes reliably across repeated `-O1` builds (e.g., 10/10 runs), Stage-2/3 fixed point holds, `ci_hosted.py` passes cleanly, and `taskgate.py --task T549a` exits 0 with `archcheck` 0 violations.

## Acceptance
- [ ] Root cause of `0xC0000005` in `axiomc.exe build -O1` on `fiber_switch_conformance.ax` identified and fixed.
- [ ] `fiber_switch_conformance.ax` passes 10 consecutive `axiomc2.exe build -O1` invocations and `axtest` `[interp]`, `[native]`, `[native-O1]`.
- [ ] Stage-2 == Stage-3 fixed point holds; `taskgate.py --task T549a` passes (`BASELINE OK`, `archcheck` 0 violations).
- [ ] Report `_workspaces/reports/T549a-report.md` with root cause and exact `## Files changed`.

## Log
- 2026-12-04 created after first GitHub Actions CI run (`T499f` acceptance follow-up)
- 2026-12-04 18:24:21 started (attempt 1) t549a-impl
- 2026-12-05 07:31:08 accepted by QA -> done
