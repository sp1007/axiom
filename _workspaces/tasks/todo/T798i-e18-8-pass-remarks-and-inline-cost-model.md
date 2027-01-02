---
id: T798i
title: E18.8 — `-O2` passes report remarks/counters; inline cost model ported, `compiler/opt/inline` removed
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798c]
priority: 17
status: todo
attempts: 0
paths: [compiler/opt, compiler/driver/stages, tests/run/small_structs, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-one-optimiser-pipeline.md, spec/SPEC-70-optir-ssa-memoryssa.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OPT-292]
---
# T798i — E18.8 — `-O2` passes report remarks/counters; inline cost model ported, `compiler/opt/inline` removed

## Goal
ADR-0072: one `-O2` pipeline on MIR in `compiler/opt/mod.ax`. This task covers
inline (3,725 lines) and the remark/counter part of passmgr/bisect. Connect the pass (porting its logic into the MIR pipeline where a smaller
version already ships), or remove the module if it cannot pay for itself; no feature
in two versions. `-O1` stays byte-identical to axiom0.

## Acceptance
- [ ] A real `axiomc build -O2` shows by remark or counter that the pass ran and
  changed code (or the module is deleted and its `tools/reachcheck.allow` entry
  removed in the same commit, with tests retargeted at the shipped pass).
- [ ] `fuzz_native.py` 2,000 programs, interpreter against `-O2`, no difference;
  checksum of `glass_timed.ax` stays 757702231.
- [ ] All 19 `tools/bench/vs_c` pairs and the ui-speed kernels before/after, none
  slower by more than 5 %; self-build time and peak memory reported (T799v/T799w
  limits, REQ-OWNER-012).
- [ ] `FIXED-POINT (O1) OK`; groups `encode/`, `opt/`, `opt2/`, `selfhost/opt`,
  `selfhost/interp_opt`, `selfhost/lir`; report `_workspaces/reports/T798i-report.md`
  with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072)
