---
id: T798i
title: E18.8 — Connect single-entry `-O2` OptIR runner, PassManager, Effects, Alias and Bisect
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798c]
priority: 18
status: todo
attempts: 0
paths: [compiler/opt/effects, compiler/opt/passmgr, compiler/opt/alias, compiler/opt/bisect, tests/run/opt_o2_optir_runner]
locks: [compiler/opt/mod.ax, compiler/opt/optir/mod.ax, compiler/driver/opts.ax, compiler/driver/stages/objemit.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-70-optir-ssa-memoryssa.md, spec/SPEC-71-alias-escape-promotion.md]
covers: [REQ-OPT-292]
---
# T798i — E18.8 — Connect single-entry `-O2` OptIR runner, PassManager, Effects, Alias and Bisect

## Goal
Establish the single-entry `-O2` `OptIR` pipeline foundation (ADR-0072 Wave 1b) so every subsequent `OptIR` pass builds `OptBody` once per function in a per-function scratch arena, runs under `PassManager` fail-closed contracts with `Effects` + capability `AliasInfo`, reports deterministic pass remarks/counters in real `axiomc build -O2` invocations, and supports `--opt-bisect-limit`.

## Scope
- Connect `compiler/opt/effects/mod.ax`, `compiler/opt/passmgr/mod.ax`, `compiler/opt/alias/mod.ax`, and `compiler/opt/bisect/mod.ax` into `compiler/opt/mod.ax` and `axiomc build -O2`.
- Add the single-entry `OptIR` runner (`optir_build_from_verified_mir` once per function in a per-function scratch arena freed immediately after `optir_reconstruct_mir`).
- Wire `--opt-remarks` / `--emit=opt-stats` counters and `--opt-bisect-limit` in `compiler/driver/opts.ax` and `compiler/driver/stages/objemit.ax` so real `axiomc build -O2` builds report pass runs, changes, and rollbacks.
- Trim unused standalone test-only helpers/formatters if needed to keep self-build memory within the `900 MB` `T799w` cap.
- Remove `compiler/opt/effects/mod.ax`, `compiler/opt/passmgr/mod.ax`, `compiler/opt/alias/mod.ax`, and `compiler/opt/bisect/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` (or `--emit=opt-stats`) proves `effects`, `passmgr`, and `alias` ran on a conformance program, and `--opt-bisect-limit` deterministically bisects `-O2` steps (`tests/run/opt_o2_optir_runner`).
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `_workspaces/reports/ui-speed/glass_timed.ax`: no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with all 4 modules removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798i-report.md` with exact `## Files changed`.

## Out of scope
- Wiring `scalar`, `memopt`, `loops`, `bce`, `inline`, `vectorize`. `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 1b)
