---
id: T794
title: E18.8 — axiom0 -> axiomc1 memory headroom: shrink what the frozen seed compiler must compile
phase: P18-compiler-architecture-2-0
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: opus
depends: [T558, T793]
priority: 61
status: done
attempts: 1
paths: [tools/build_axiomc.py, tools/bootstrap.py, tools/memgate.py, tests/perf/memory, tests/build/stage1_bundle, tests/selfhost/stage1/stage1_oracle.py]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-76-performance-contract.md, spec/SPEC-20-selfhost.md]
covers: [REQ-OWNER-012]
timeout_min: 300
started: 2026-12-22 19:23:44
finished: 2026-12-23 07:11:00
---
# T794 — E18.8 — axiom0 -> axiomc1 memory headroom: shrink what the frozen seed compiler must compile

## Goal
axiom0 (frozen C) compiling the axiomc bundle to axiomc1 must stay below its 4608 MB cap while the compiler keeps growing.
Measured peak commit: 4010 MB (T557 build), 4237 MB (T790 gate), 4262 MB (T558 round 2). About 350 MB are left, so at this
rate the cap is reached during P14 or P15.

## Scope
1. Measure which modules cost axiom0 the most (compile reduced bundles; peak commit per removed module group).
2. Implement the first option that brings stage 1 to 3400 MB or less, in this order:
   a. **Reduced stage-1 bundle**: axiom0 compiles only what `check` and `build` need; tool commands that a compiler build never
      runs (lsp, fmt, docgen, pkg, refactor, registry, sdk, conformance, ...) are replaced by generated stubs in the bundle.
      axiomc1 then compiles the complete bundle, so stage 2 and stage 3 are unchanged.
   b. If (a) saves too little: the committed seed compiler builds stage 1 by default, and the axiom0 chain runs in full runs and
      phase gates only, compared with the seed chain so the trust chain stays checked.
3. `memgate` prints a WARN for `b5_axiom0_stage1` above 4400 MB; refresh the baseline downwards.

## Acceptance
- [ ] Stage-1 peak commit at most 3400 MB in a complete `build_axiomc.py --stage 3` run, `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`.
- [ ] The final `axiomc2.exe` is byte-identical (sha256) to one built with the complete stage-1 bundle from the same sources.
- [ ] A test in `tests/build/stage1_bundle` fails when a module needed by `build`/`check` is left out or a stubbed command is reached
  in a compiler build.
- [ ] Table of measurements per module group; report `_workspaces/reports/T794-report.md` with exact `## Files changed`.

## Out of scope
- Raising the 4608 MB cap (needs an ADR amendment); changing `bootstrap/axiom0/` (frozen); editing `docs/`.

## Notes
- If neither option reaches the target, write `STATUS: BLOCKED` with the measurements; the architect decides.
- `tests/selfhost/stage1` uses axiomc1: tests that call a stubbed command on axiomc1 must move to axiomc2; list them in the report
  (they are outside `paths:`, so the architect adds them).

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 14:56:25 started (attempt 1) T794-impl
- 2026-12-22 19:23:43 requeue: restart (not charged: attempt refunded)
- 2026-12-22 19:23:44 started (attempt 1) T794-impl
- 2026-12-23 07:11:00 accepted by QA -> done
