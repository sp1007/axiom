---
id: T799s
title: E18.8 — Fused checked arithmetic (`add; jo panic`), cold panic outlining, and shorter x64 instructions
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T799r, T499m]
priority: 12
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/target/x64/encode.ax, compiler/backend/session.ax, compiler/lir/builder.ax, compiler/driver/stages/objemit.ax, tests/run/opt_fused_checks, tests/mc/isel_peephole/isel_peephole_mi.mi, tests/run/tls_clobber/opcode_semantics.ax.in, tests/encode/axiom/gnu_as_vectors.ax, tools/gen_encode_tests.py]
spec: [spec/SPEC-76-perf-tuning-contract.md, _workspaces/reports/T799j-codegen.md]
covers: [REQ-OPT-292, REQ-OPT-293, REQ-OPT-294]
timeout_min: 300
started: 2026-12-27 10:02:09
finished: 2026-12-27 15:56:43
---
# T799s — Fused checked arithmetic (`add; jo panic`), cold panic outlining & shorter x64 instructions

## Goal
Eliminate the remaining hot-loop bloat identified in `_workspaces/reports/T799j-codegen.md` (Draft 4 & Draft 6):
1. Checked arithmetic (`s += x`, `i += 1`, `a * b`) currently computes the operation twice (once for the overflow check,
   once for the result) and runs `seto; and; xor; cmp; je` even after `bool` forwarding.
2. Panic call blocks are emitted inline inside hot loops, polluting the instruction cache and branch predictor.
3. Common constants and zero/sign extensions use bloated 10-byte `mov reg, imm64` and `xor; mov; shl; shr` sequences.

## Scope
1. **Fused overflow & bounds checks (Draft 4):**
   - Extend `X64_MI_ASSERT` with a condition code so overflow and bounds tests feed conditional branches (`jo`/`jb`/`jae`)
     directly without materializing a `bool` or recomputing the arithmetic result.
   - Ensure peephole and spill code never clobber CPU flags between the arithmetic/compare instruction and the conditional
     jump to the panic block.
2. **Cold panic outlining:**
   - Place panic call stubs at the end of the function (cold tail blocks) so hot loops stay straight-line and compact.
   - Preserve exact panic message, file/line/col, exit code, and LIFO drop semantics.
3. **Shorter x64 instructions (Draft 6):**
   - Emit `xor r32, r32` for zero, `mov r32, imm32` for small positive constants, and single `movzx`/`movsxd` instead of
     `xor; mov; shl; shr`; avoid redundant copies through `rax`/`rcx` when the allocator can choose directly.
   - Verify any new instruction encodings against GNU `as` and `tests/run/tls_clobber/opcode_semantics.test`.

## Acceptance
- [ ] `tools/bench/vs_c/run.py` (measured alternately against `-O1` and `gcc -O1`):
      `array_sum <= 5x`, `slice_sum <= 5x`, `closure_call <= 5x`, `matrix <= 10x`, `fib_calls <= 1.7x`.
- [ ] `axiomc` binary size shrinks by `>= 10%` vs pre-T799s.
- [ ] `tests/run/opt_fused_checks/`: tests covering signed/unsigned overflow traps (`add`, `sub`, `mul`), bounds traps,
      and hot-loop checked arithmetic across `--interp`, `-O0`, `-O1`, `-O2` (exact stdout, stderr, exit code).
- [ ] `tools/bench/vs_c/fuzz_native.py` (`>= 300` random programs): 0 differences across `--interp`, `-O0`, `-O1`, `-O2`.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `memgate PASS`, `archcheck` clean, task gate passes; report
      `_workspaces/reports/T799s-report.md` with exact `## Files changed`.

## Out of scope
- Small-function inlining / register return of `Option<i32>` (T799t), `--panic unwind` optimization, `docs/`,
  `bootstrap/axiom0/`.

## Log
- 2026-12-26 created by orchestrator per owner directive (T799j-codegen.md Draft 4 & Draft 6)
- 2026-12-27 09:05:50 started (attempt 1) T799s-impl
- 2026-12-27 09:09:43 requeue: needs compiler/driver/stages/objemit.ax currently held by T499m (not charged: attempt refunded)
- 2026-12-27 10:02:09 started (attempt 1) T799s-impl
- 2026-12-27 15:56:43 accepted by QA -> done
