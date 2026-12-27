---
id: T799r
title: E18.8 — Real `-O2` optimization tier (distinct from `-O1`): wire `compiler/opt` passes, `bool` forwarding, and `mul`/`div`
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799l, T799j]
priority: 11
status: done
attempts: 1
paths: [compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/opt, tests/run/opt_o2_pipeline, tests/mc/isel_peephole/isel_peephole_mi.mi]
spec: [spec/SPEC-76-perf-tuning-contract.md, _workspaces/reports/T799j-codegen.md]
covers: [REQ-OPT-292, REQ-OPT-293, REQ-OPT-294]
timeout_min: 300
started: 2026-12-27 04:15:44
finished: 2026-12-27 08:51:20
---
# T799r — Real `-O2` optimization tier (distinct from `-O1`)

## Goal
Today `-O2` produces a byte-identical binary to `-O1` across all 17 benchmarks in `tools/bench/vs_c/` and the compiler
self-build (`_workspaces/reports/T799j-codegen.md` §1, §3), because `compiler/driver/opts.ax` maps `-O2` to the same
`opt_O1` flag and none of the `compiler/opt/` SSA/OptIR passes are wired into `build`.

Make `-O2` a real, distinct, higher-performance optimization tier while preserving exact semantic equivalence with
`--interp`, `-O0`, and `-O1` (including all safety traps, overflow checks, bounds checks, and LIFO drop order).

## Scope
1. **Distinct `-O2` driver flag (`compiler/driver/opts.ax`, `compiler/driver/pipeline.ax`):**
   - Preserve `opt_O1` for `-O1` and add a distinct `opt_O2` flag (or numeric `opt_level: u8` = 0/1/2) propagated
     through MIR optimization and x64 isel/frame lowering.
2. **Backend wins from `T799j-codegen.md` (Draft 2 & Draft 3):**
   - Enable `bool` forwarding (`isel_bool_def_is_normal` in `isel_opt_pass3_aliases`) so comparisons feed branches
     directly without round-tripping through a 1-byte stack slot.
   - Replace the 25-instruction 64-bit unsigned multiply overflow sequence in `isel_emit_uoverflow` with single-operand
     `mul` + `seto`, and replace the 25-instruction `isel_emit_udiv_urem` sequence with native `div` (omitting redundant
     zero/`-1` checks when the divisor is a non-zero/non-`-1` constant).
   - Verify register clobber masks (`RAX`/`RDX`) for `mul`/`div` against `tests/run/tls_clobber/opcode_semantics.test`.
3. **Wire safe `compiler/opt/` MIR passes under `-O2`:**
   - Wire and validate `scalar_optimize_mir_body` (SCCP/GVN/CSE/DCE), `memopt_optimize_mir_body`, `bce_optimize_mir_body`,
     and `sroa_optimize_mir_in_place` (as many as pass full differential verification without regressions; document any
     pass that needs a separate follow-up fix and why).
   - Every wired pass must preserve all safety barriers (unproven bounds checks, checked integer overflow, division by
     zero, panic message/exit code, LIFO drop order).

## Acceptance
- [ ] `-O2` produces smaller/faster codegen distinct from `-O1` (not byte-identical on `tools/bench/vs_c` benchmarks).
- [ ] `tools/bench/vs_c/run.py` (measured alternately against `-O1` and `gcc -O1`): geometric mean ratio `-O2 / gcc -O1`
      improves meaningfully over `-O1` (target `<= 6.5x`, with `matrix <= 25x`, `sort_insert <= 12x`, `bytes_clear <= 12x`,
      `div_shift <= 7x`). Include full before/after table in the report.
- [ ] `tools/run/opt_o2_pipeline/` tests covering `bool` forwarding, 64-bit unsigned `mul`/`div`/`rem` boundary values
      (`0, 1, 2^32-1, 2^32, 2^63, 2^64-1`), and `-O2` vs `--interp`/`-O0`/`-O1` equivalence including traps/drops.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 300` random programs): 0 differences across `--interp`, `-O0`, `-O1`, `-O2`.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `memgate PASS` (peak memory growth `< 5%`), `archcheck` clean, task gate
      passes; report `_workspaces/reports/T799r-report.md` with exact `## Files changed`.

## Out of scope
- Inlining across modules / full call-graph inliner (Draft 5), `--panic unwind` optimization (Draft 7), `docs/`,
  `bootstrap/axiom0/`.

## Log
- 2026-12-26 created by orchestrator per owner directive ("-O2 hiện cho ra binary giống hệt -O1 => cần fix", from T799j-codegen.md)
- 2026-12-27 04:15:44 started (attempt 1) T799r-impl
- 2026-12-27 08:51:20 accepted by QA -> done
