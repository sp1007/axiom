---
id: T798n
title: E18.8 — Connect Loop and SLP Auto-Vectorization lowered to `MIR_RVALUE_SIMD` in `-O2`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798m]
priority: 23
status: todo
attempts: 0
paths: [compiler/opt/vectorize, compiler/opt/slp, tests/run/opt_o2_autovec]
locks: [compiler/opt/mod.ax, compiler/opt/optir/mod.ax, compiler/lir/builder.ax, compiler/target/x64/isel.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-74-auto-vectorization.md, spec/SPEC-41-floating-point.md, spec/SPEC-43-simd-backend.md]
covers: [REQ-OPT-292]
---
# T798n — E18.8 — Connect Loop and SLP Auto-Vectorization lowered to `MIR_RVALUE_SIMD` in `-O2`

## Goal
Connect `compiler/opt/vectorize/mod.ax` and `compiler/opt/slp/mod.ax` into `-O2` (ADR-0072 Wave 4) and implement actual `MIR_RVALUE_SIMD` emission during `optir_reconstruct_mir` (with scalar remainder epilogue loops for `N % VF`) so `axiomc build -O2` emits real x64 SSE2/AVX2 instructions on `blur`, `glass`, `bytes_clear`, `array_sum`, and `slice_sum`.

## Scope
- Wire `opt_loop_vec` and `opt_slp_vec` into the single-entry `-O2` `OptIR` runner (`T798i`).
- Upgrade `vectorize` and `slp` from metadata-only (`LoopVecRecord`/`SlpTree`) to emitting real `MIR_RVALUE_SIMD` statements (vector load/store/splat/arith/shuffle + scalar remainder epilogue) lowered through the shipped `compiler/lir/builder.ax` -> `compiler/target/x64/isel.ax` SSE2/AVX2 path (ADR-0072 D5).
- Preserve strict IEEE-754 floating-point ordering by default (`SPEC-41`, `SPEC-74`), capability-disjoint dependence proofs (`mut_view` vs `view`), and fail-closed scalar fallback on `MayAlias`/`UnknownAlias`/`volatile`/`atomic`.
- Emit `--opt-remarks` / `--emit=vectorize` reasons for both vectorized loops/packs and refusals.
- Remove `compiler/opt/vectorize/mod.ax` and `compiler/opt/slp/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `vectorize` and `slp` vectorized loops/packs and emitted x64 SSE2/AVX2 instructions (verified via disassembly/MI) on `tests/run/opt_o2_autovec` and `glass_timed.ax`.
- [ ] `blur` and `glass` at `-O2` are `<= 2.5x` `clang -O2 -ffp-contract=off` (min of 7 alternating runs); `glass_timed.ax` checksum stays `757702231`; `bytes_clear`, `array_sum`, `slice_sum` improve markedly; no `vs_c` pair slower by > 5%. If `<= 2.5x` is not reached, the report quantifies the remaining causes.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 2,000` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences, including zero, unit, prime, and unaligned lengths.
- [ ] `python tools/reachcheck.py` exits 0 with `vectorize` and `slp` removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798n-report.md` with exact `## Files changed`.

## Out of scope
- Fast-math / FP reassociation (`SPEC-41`). `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 4)
