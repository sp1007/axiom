---
id: T798m
title: E18.8 — Connect Loop Transformations (LICM, IVSR, peeling, unrolling, fusion) to `-O2`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798l]
priority: 22
status: todo
attempts: 0
paths: [compiler/opt/loop_xform, tests/run/opt_o2_loop_xform]
locks: [compiler/opt/mod.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-72-loops-scev-bce.md]
covers: [REQ-OPT-292]
---
# T798m — E18.8 — Connect Loop Transformations (LICM, IVSR, peeling, unrolling, fusion) to `-O2`

## Goal
Connect `compiler/opt/loop_xform/mod.ax` (`LICM`, induction-variable strength reduction, peeling, unswitching, bounded unrolling, versioning, iterator fusion) into the single-entry `-O2` `OptIR` pipeline (ADR-0072 Wave 3b), retiring the duplicate `o2_licm_mir` in `compiler/opt/mod.ax`.

## Scope
- Wire `opt_loop_xform` into the single-entry `-O2` `OptIR` runner after `loops`/`bce`.
- Delete `o2_licm_mir` and its private dominator/helper routines from `compiler/opt/mod.ax` in the same commit so `compiler/opt/mod.ax` contains no duplicate `-O2` passes.
- Ensure 0-trip loop trap safety (never hoisting potentially trapping `div`/`rem`/checked arithmetic out of unexecuted loops) and bounded code-size growth.
- Remove `compiler/opt/loop_xform/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `loop_xform` ran and hoisted/transformed loops on `tests/run/opt_o2_loop_xform`, `matrix.ax`, and `glass_timed.ax`.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: measurable improvement on `matrix` and loop kernels; no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with `loop_xform` removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798m-report.md` with exact `## Files changed`.

## Out of scope
- Auto-vectorization (`T798n`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 3b)
