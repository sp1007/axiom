---
id: T799t
title: E18.8 — Small-function inlining, <=8B aggregate register return (`Option<i32>`), and `-O2` loop/LICM optimization
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799s]
priority: 13
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/opt, compiler/driver/stages/objemit.ax, tests/run/opt_inline_loops, tests/mc/isel_peephole/isel_peephole_mi.mi]
spec: [spec/SPEC-76-perf-tuning-contract.md, _workspaces/reports/T799j-codegen.md]
covers: [REQ-OPT-292, REQ-OPT-293, REQ-OPT-294]
timeout_min: 300
started: 2026-12-27 17:39:31
finished: 2026-12-28 05:37:53
---
# T799t — Small-function inlining, `<= 8B` register return & `-O2` loop/LICM optimization

## Goal
Close the remaining performance gap to C/Rust on iterator pipelines, generic/closure callbacks, `Vec` loops, and matrix
kernels (`_workspaces/reports/T799j-codegen.md` Draft 5 + wiring `compiler/opt/loops` / `loop_xform` under `-O2`):
1. Small aggregates up to 8 bytes (e.g., `Option<i32>`) are currently constructed field-by-field in stack memory (`slot 0`)
   and read back as a single 64-bit word, causing store-forwarding stalls on every iterator step.
2. Tiny functions (`vec_len`, `vec_get_ptr`, `Range.next`, closures passed to generics) are never inlined.
3. Loop-invariant calculations (`i * N` in `matrix`) remain inside inner loops because `loops`/`loop_xform` are not
   wired into `-O2`.

## Scope
1. **Register assembly for `<= 8B` return values (Draft 5 part 1):**
   - For `slot 0` aggregates `<= 8` bytes written field-by-field, assemble directly in a register (or promote field slots)
     so `Option<i32>` / small structs return without store-to-load forwarding stalls.
2. **Small-function inlining at `-O2` (Draft 5 part 2):**
   - Wire small/leaf function inlining (either via `compiler/opt/inline` or a bounded leaf/small-callee inliner in the
     `-O2` MIR pipeline), strictly respecting `@inline(never)`, target features, recursion depth, `drop` order, and
     panic location semantics.
   - Keep self-build peak memory growth `< 5%`.
3. **Wire loop simplification / LICM (`loops`, `loop_xform`) under `-O2`:**
   - Enable `loops_simplify_mir_body` / `loop_xform_optimize_mir_body` (LICM) under `-O2` (and optionally SLP/loop
     vectorization if lowering is ready and passes differential verification; otherwise document clearly for follow-up).

## Acceptance
- [ ] `tools/bench/vs_c/run.py` (measured alternately against `-O1` and `gcc -O1`):
      `iter_chain <= 8x`, `generic_fn <= 6x`, `closure_call <= 3x`, `vec_push_index <= 4x`, `matrix <= 5x`.
      Include full before/after table vs `T799s` and `gcc -O1`/`-O2`.
- [ ] `tests/run/opt_inline_loops/`: tests covering `Option<i32>` register return, `@inline(never)`, inlined panic/drop
      order, iterator chains, and loop-invariant hoisting across `--interp`, `-O0`, `-O1`, `-O2`.
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 300` random programs): 0 differences across `--interp`, `-O0`, `-O1`, `-O2`.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `memgate PASS` (self-build peak memory `< 5%` growth), `archcheck` clean,
      task gate passes; report `_workspaces/reports/T799t-report.md` with exact `## Files changed`.

## Out of scope
- `--panic unwind` register allocation (Draft 7), LTO/PGO cross-crate inlining, `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-26 created by orchestrator per owner directive (T799j-codegen.md Draft 5 + -O2 loop/LICM)
- 2026-12-27 17:39:31 started (attempt 1) T799t-impl
- 2026-12-28 05:37:53 accepted by QA -> done
