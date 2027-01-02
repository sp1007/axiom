---
id: T798l
title: E18.8 — Connect global Scalar (SCCP/GVN/CSE/DCE) and MemorySSA MemOpt to `-O2`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798k]
priority: 21
status: todo
attempts: 0
paths: [compiler/opt/scalar, compiler/opt/memopt, tests/run/opt_o2_scalar_memopt]
locks: [compiler/opt/mod.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-70-optir-ssa-memoryssa.md, spec/SPEC-71-alias-escape-promotion.md]
covers: [REQ-OPT-292]
---
# T798l — E18.8 — Connect global Scalar (SCCP/GVN/CSE/DCE) and MemorySSA MemOpt to `-O2`

## Goal
Connect `compiler/opt/scalar/mod.ax` (`SCCP`, `InstCombine`, `GVN`/`CSE`, `DCE`, `CFG` simplify) and `compiler/opt/memopt/mod.ax` (store-to-load forwarding, RLE, DSE, `memmove -> memcpy`) into the single-entry `-O2` `OptIR` pipeline (ADR-0072 Wave 3a), retiring the temporary scalar/copy-prop/enum-threading helpers in `compiler/opt/mod.ax`.

## Scope
- Wire `scalar_run_pipeline` and `memopt` passes into the single-entry `-O2` `OptIR` runner (`T798i`).
- Fold enum switch-threading (`o2_thread_enum_switch`) into `scalar`'s CFG/jump-threading and delete `o2_local_cse_and_copy_prop`, `o2_fold_const_div_overflows`, `o2_fold_const_asserts`, and `o2_thread_enum_switch` from `compiler/opt/mod.ax` in the same commit.
- Trim unused standalone boilerplate in `scalar`/`memopt` so self-build peak memory stays within `T799w` (`<= 900 MB`).
- Remove `compiler/opt/scalar/mod.ax` and `compiler/opt/memopt/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `scalar` and `memopt` executed and transformed IR on `tests/run/opt_o2_scalar_memopt` and `tools/bench/vs_c`.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences, preserving `volatile`/`atomic`/`zeroize`/`black_box`/checked-overflow/IEEE-754 barriers.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with `scalar` and `memopt` removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798l-report.md` with exact `## Files changed`.

## Out of scope
- `loop_xform` (`T798m`), `escape` (`T798o`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 3a)
