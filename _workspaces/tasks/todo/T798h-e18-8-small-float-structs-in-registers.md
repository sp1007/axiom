---
id: T798h
title: E18.8 — A small struct of floats lives in registers, not in memory
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798b, T798c]
priority: 17
status: todo
attempts: 0
paths: [compiler/opt, compiler/lir, compiler/target/x64, compiler/abi, compiler/driver/stages, tests/run/small_structs, tools/bench/vs_c, tools/reachcheck.allow]
spec: [spec/SPEC-77-regalloc-machine-opt.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OPT-292]
---
# T798h — E18.8 — A small struct of floats lives in registers, not in memory

## Goal
T798b made the inliner take functions with several branches; the second half of its scope is open. `Color` (three `f32`) is still copied field by field through stack slots, passed and returned through memory, and the address of a pixel is computed again for each field.
Measured on Windows at `-O2`: blur 9.0 times and glass 9.5 times gcc `-O2` (`tools/bench/vs_c`), blur 320 ms and glass6 84 ms in `glass_timed.ax`.

## Scope
- Split a struct whose address is not taken into its fields before register allocation (`compiler/opt/sroa` exists and is on the list of `tools/reachcheck.allow`: connect it or say why not).
- Pass and return structs of up to 16 bytes of floats in xmm registers between Axiom functions; `extern "C"` and function pointers that cross it keep their ABI.
- Float constants in a loop come from `.rdata` or a register that lives through the loop (today `mov eax, imm; movd`).
- One computation of the element address for all fields of an element. Connecting the vectoriser is T798m (ADR-0072).

## Acceptance
- [ ] A real `axiomc build -O2` shows by remark or counter that the SROA/struct
  splitting ran and changed code (or `compiler/opt/sroa` is deleted and its
  `tools/reachcheck.allow` entry removed in the same commit, tests retargeted);
  self-build time and peak memory reported (T799v/T799w limits, REQ-OWNER-012).
- [ ] Blur and glass at `-O2` at most half of today's time, numbers before and after for all pairs, none slower by more than 5 %. If not reached, the report names what is left, with numbers.
- [ ] `tests/run/small_structs`: 1 to 5 floats, mixed with integers, nested, as `mut_view`, across unwinding, recursion, function pointers and closures, in interp, `-O0`, `-O1`, `-O2`.
- [ ] `fuzz_native.py` with 2,000 programs, no difference. The check sum of `glass_timed.ax` stays 757702231.
- [ ] `FIXED-POINT (O1) OK`; groups `encode/`, `abi/`, `ffi/`, `opt/`, `opt2/`, `selfhost/opt`, `selfhost/interp_opt`, `selfhost/lir`; report `_workspaces/reports/T798h-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T798a, T798b and T599b
- 2027-01-02 changed by T798c to fit ADR-0072 (remark/counter proof, self-build
  time/peak memory, `tools/reachcheck.allow` in paths, vectoriser is T798m)
