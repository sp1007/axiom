---
id: T798o
title: E18.8 — Connect Escape Analysis / Allocation Promotion and IPA Specialization / Tail-Call to `-O2`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798n]
priority: 24
status: todo
attempts: 0
paths: [compiler/opt/escape, compiler/opt/ipa, tests/run/opt_o2_escape_ipa]
locks: [compiler/opt/mod.ax, compiler/opt/sroa/mod.ax, compiler/driver/stages/objemit.ax, tools/reachcheck.allow]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-71-alias-escape-promotion.md, spec/SPEC-73-inlining-specialization-devirt.md]
covers: [REQ-OPT-292]
---
# T798o — E18.8 — Connect Escape Analysis / Allocation Promotion and IPA Specialization / Tail-Call to `-O2`

## Goal
Connect `compiler/opt/escape/mod.ax` (Tarjan-SCC escape analysis and `Box`/closure/buffer stack promotion, feeding `EscapeInfo` to `sroa`) and `compiler/opt/ipa/mod.ax` (call-site constant/closure specialization and `@tailcall` self-tail-recursion lowering) into `-O2` (ADR-0072 Wave 5).

## Scope
- Wire `escape` into `-O2` (feeding `EscapeInfo` into `sroa` while honoring `address_of`, `@at`, `volatile`, and LIFO `Drop` order) and `ipa` (call-site specialization under `SpecializationBudget` + `@tailcall` $O(1)$-stack lowering).
- Trim redundant standalone boilerplate in `escape` (7,793L) so self-build peak memory stays within `T799w` (`<= 900 MB`).
- Remove `compiler/opt/escape/mod.ax` and `compiler/opt/ipa/mod.ax` from `tools/reachcheck.allow`.

## Acceptance
- [ ] Real `axiomc build -O2 --opt-remarks` proves `escape` promoted non-escaping allocations and `ipa` specialized/tail-called functions on `tests/run/opt_o2_escape_ipa` (including deep `@tailcall` recursion in $O(1)$ stack).
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 500` programs, `--interp` vs `-O0`/`-O1`/`-O2`): 0 differences.
- [ ] Before/after numbers on `tools/bench/vs_c/run.py` and `glass_timed.ax`: no pair slower by > 5%.
- [ ] `python tools/reachcheck.py` exits 0 with `escape` and `ipa` removed from `tools/reachcheck.allow`.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`), `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; report `_workspaces/reports/T798o-report.md` with exact `## Files changed`.

## Out of scope
- Whole-program LTO/PGO (`T798p`), `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by T798c (ADR-0072 Wave 5)
