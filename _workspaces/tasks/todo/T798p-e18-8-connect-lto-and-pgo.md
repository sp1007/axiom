---
id: T798p
title: E18.8 — Connect opt-in Whole-Program LTO and PGO (with real counter emission) to `axiomc`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798o]
priority: 25
status: todo
attempts: 0
paths: [compiler/opt/lto, compiler/opt/pgo, tests/run/opt_o2_lto_pgo]
locks: [compiler/opt/mod.ax, compiler/driver/opts.ax, compiler/driver/stages/objemit.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-75-lto-wpo-section-gc-pgo.md]
covers: [REQ-OPT-292]
---
# T798p — E18.8 — Connect opt-in Whole-Program LTO and PGO (with real counter emission) to `axiomc`

## Goal
Connect `compiler/opt/lto/mod.ax` (`--lto=off|thin|full`) and `compiler/opt/pgo/mod.ax` (`--pgo-gen` / `--pgo-use`) into the shipped `axiomc` driver (ADR-0072 Wave 6), upgrading `pgo_instrument_body` to emit real counter-increment instructions in `MirBody` so `--pgo-gen` -> run -> `--pgo-use` works end-to-end.

## Scope
- Wire `--lto=off|thin|full` into `compiler/driver/opts.ax` and `compiler/driver/stages/objemit.ax`, executing `lto` cross-module internalization, inlining, devirtualization, and generic deduplication while preserving function-pointer identity and explicit export roots (`@entry`, `@export`, FFI, `@at`).
- Wire `--pgo-gen` and `--pgo-use` into the driver; implement real counter-increment emission in `MirBody` for `--pgo-gen` and feed merged profile counts into `CostModel` (profitability only, never upgrading `Possible`/`Unknown` safety proofs to `Proven`).
- Remove `compiler/opt/lto/mod.ax` and `compiler/opt/pgo/mod.ax` from `tools/reachcheck.allow` (leaving zero `compiler/opt/*` entries in `tools/reachcheck.allow`).

## Acceptance
- [ ] Real `axiomc build -O2 --lto=full --opt-remarks` and `axiomc build -O2 --pgo-gen` -> run -> `axiomc build -O2 --pgo-use --opt-remarks` prove both passes ran and transformed code (`tests/run/opt_o2_lto_pgo`).
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O2` vs `-O2 --lto=full`): 0 differences.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with **zero** `compiler/opt/*` entries remaining in `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798p-report.md` with exact `## Files changed`.

## Out of scope
- Linker section GC / ICF (`T798f`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 6)
