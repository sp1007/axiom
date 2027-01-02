---
id: T798k
title: E18.8 — Connect canonical Loops/SCEV and Bounds-Check Elimination (BCE) to `-O2`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798i, T798j]
priority: 20
status: todo
attempts: 0
paths: [compiler/opt/loops, compiler/opt/bce, tests/run/opt_o2_loops_bce]
locks: [compiler/opt/mod.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-72-loops-scev-bce.md]
covers: [REQ-OPT-292]
---
# T798k — E18.8 — Connect canonical Loops/SCEV and Bounds-Check Elimination (BCE) to `-O2`

## Goal
Connect `compiler/opt/loops/mod.ax` (natural loops, `LoopSimplify`, `LCSSA`, overflow-faithful `SCEV`) and `compiler/opt/bce/mod.ax` (`RangeInfo` + `opt_bce`) inside the single-entry `-O2` `OptIR` pipeline (ADR-0072 Wave 2), retiring the temporary `o2_prop_lt_guards` and `o2_prop_unsigned_bounds` helpers in `compiler/opt/mod.ax`.

## Scope
- Wire `opt_loop_simplify`, `scev_analyze_tree`, `range_build_info`, and `opt_bce` into the single-entry `-O2` `OptIR` runner (`T798i`).
- Delete duplicate `o2_prop_lt_guards` and `o2_prop_unsigned_bounds` from `compiler/opt/mod.ax` in the same commit.
- Verify unproven bounds checks and checked-arithmetic overflow traps (`exit 101`) are strictly retained while proven array/slice/`Vec` checks (including the 26 cold panic edges in `blur_line`) are eliminated.
- Remove `compiler/opt/loops/mod.ax` and `compiler/opt/bce/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `loops` and `bce` ran and eliminated proven bounds checks on `tests/run/opt_o2_loops_bce`, `tools/bench/vs_c/bounds_gather.ax`, and `glass_timed.ax`.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences, including OOB panic cases.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: measurable improvement on `bounds_gather`, `slice_sum`, `array_sum`, `blur`/`glass`; no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with `loops` and `bce` removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798k-report.md` with exact `## Files changed`.

## Out of scope
- `loop_xform` (`T798m`), auto-vectorization (`T798n`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 2)
