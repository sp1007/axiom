---
id: T798a
title: E18.8 — `f32` and `f64` values stay in xmm registers (no round trip through integer registers)
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 16
status: done
attempts: 1
paths: [compiler/target/x64, compiler/lir, tools/bench/vs_c, tests/run/float_regs, tests/perf/float_regs]
spec: [spec/SPEC-41-floating-point.md, spec/SPEC-77-regalloc-machine-opt.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OPT-292]
started: 2027-01-01 16:23:16
finished: 2027-01-01 23:36:00
---
# T798a — E18.8 — `f32` and `f64` values stay in xmm registers

## Goal
At `-O2` the drawing program of `_workspaces/reports/ui-speed/` has 1510 scalar float instructions and 1071 groups `movq rcx, xmm1; mov ecx, ecx; movq xmm0, rcx`: nearly every `f32` operand goes through an integer register to clear bits that no float instruction reads.
Glass panels take 10 times as long as with clang `-O2`, and longer than with clang `-O0`. T799l put the values into xmm registers; the copies between them still take the old way.

## Scope
- A copy, load, store, argument, result, phi or branch value of type `f32`/`f64` uses `movaps`/`movss`/`movsd`. An integer register only for `to_bits`, `from_bits`, conversions and varargs of the C ABI.
- The source operand of `addss` and the like may be the register of the other value, without a copy; float constants come from `.rdata` or a register that lives through the loop, not `mov eax, imm; movd` in the loop.
- Compare and branch on floats (`if v < 0.0`) as one `ucomiss` and jump, NaN as today; `if a < b { a } else { b }` may become `minss`/`maxss` only where the result is the same for NaN and -0.0.
- NaN payloads and signalling NaN stay as SPEC-41 says.

## Acceptance
- [ ] In the code of `glass_timed.ax` at `-O1` and `-O2` the group above occurs 0 times; a test in `tests/perf/float_regs` counts it (and fails with today's compiler).
- [ ] New pairs in `tools/bench/vs_c`: blur and glass (from `kernels.c`), same output in Axiom and C. Numbers before and after for all pairs; blur and glass at `-O2` at most half of today's ratio. If not, the report says what is left.
- [ ] `tests/run/float_regs` (interp, `-O0`, `-O1`, `-O2`, exact stdout): more than 16 live floats, floats across calls and across unwinding, mixed `f32`/`f64`/integer arguments, struct fields, NaN with payload, -0.0, infinities. The check sum of `glass_timed.ax` stays 757702231.
- [ ] `fuzz_native.py` with float programs, at least 2,000 programs, no difference between the interpreter and the three levels.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; `run/numeric`, all float, SIMD and `conformance` groups; report `_workspaces/reports/T798a-report.md` with exact `## Files changed`.

## Out of scope
- Inlining and small structs (T798b), the math library (T461d), AArch64 and RISC-V (say in the report whether they have the same fault). `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-01 created from the measurement for the GUI direction (ADR-0071)
- 2027-01-01 16:23:16 started (attempt 1) T798a-impl
- 2027-01-01 23:36:00 accepted by QA -> done
