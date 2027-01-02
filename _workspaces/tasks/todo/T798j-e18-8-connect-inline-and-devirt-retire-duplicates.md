---
id: T798j
title: E18.8 — Connect canonical Inliner and Devirtualizer to `-O2` and retire ad-hoc duplicates
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798h, T798i]
priority: 19
status: todo
attempts: 0
paths: [compiler/opt/inline, compiler/opt/devirt, tests/run/opt_o2_inline_devirt]
locks: [compiler/opt/mod.ax, compiler/driver/stages/objemit.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-73-inlining-specialization-devirt.md]
covers: [REQ-OPT-292]
---
# T798j — E18.8 — Connect canonical Inliner and Devirtualizer to `-O2` and retire ad-hoc duplicates

## Goal
Replace the temporary ad-hoc `-O2` inliner and closure devirtualizer in `compiler/opt/mod.ax` and `compiler/driver/stages/objemit.ax` with the canonical Phase 15 `CallGraph` Tarjan-SCC inliner (`compiler/opt/inline/mod.ax`) and 3-tier devirtualizer (`compiler/opt/devirt/mod.ax`) (ADR-0072 Wave 1c), leaving zero duplicate implementations.

## Scope
- Connect `compiler/opt/inline/mod.ax` and `compiler/opt/devirt/mod.ax` into `-O2` (decoupled from optional `escape` imports until `T798o`).
- Delete the retired duplicate helpers (`pipe_o2_inline_calls`, `pipe_o2_try_inline_call`, `opt_pe_inline_call`, `opt_o2_devirt_closure_calls`) from `compiler/driver/stages/objemit.ax` and `compiler/opt/mod.ax` in the same commit.
- Ensure `@inline`, `@inline(always)`, `@inline(never)`, target-feature gates, recursion depth, `Drop` order, and exact/guarded `dyn Trait` + closure devirtualization work through real `axiomc build -O2` with `--opt-remarks` / counters.
- Remove `compiler/opt/inline/mod.ax` and `compiler/opt/devirt/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `inline` and `devirt` executed and transformed calls on `tests/run/opt_o2_inline_devirt` and `glass_timed.ax`.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: preserves or improves `closure_call` (`<= 1.8x`), `generic_fn` (`<= 3.8x`), `iter_chain`, `blur`, `glass`; no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with `inline` and `devirt` removed from `tools/reachcheck.allow` and ad-hoc duplicates deleted.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798j-report.md` with exact `## Files changed`.

## Out of scope
- Call-site specialization / `@tailcall` (`T798o`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 1c)
