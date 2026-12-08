---
id: T473a
title: E12.4 — x86-64 per-body target-feature mask (LIR to MI), SSE4.1 selection & correct V256 via two 128-bit halves
phase: P12-numeric-floating-point-simd
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T472, T476]
priority: 163
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/lir/lir.ax, compiler/lir/builder.ax, tests/lir/simd_sse41, tests/run/simd/sse41_native, tests/run/simd/v256_split]
locks: [compiler/target/x64/mod.ax]
spec: [spec/SPEC-43-simd-backend.md, spec/SPEC-44-cpu-features-multiversioning.md, spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md, tasks/0403, tasks/0407]
covers: [REQ-SIMD-093]
started: 2026-12-08 22:00:58
finished: 2026-12-09 01:28:16
---
# T473a — E12.4 — x86-64 per-body target-feature mask, SSE4.1 selection & correct V256 via halves

## Goal
The x86-64 backend knows which target features each function body is compiled with, selects the
SSE4.1 single-instruction forms of AXS-SBE-042 item 1 only when `sse4.1` is enabled, and compiles
256-bit `LIR_TYPE_V256` values correctly on every feature set (today `@target_feature("avx2")` code
with 256-bit vectors is lowered to `V256` by `compiler/lir/builder.ax` but treated as 128-bit by
isel/frame: a miscompile). First of three parts of the former T473 (ADR-0056).

## Scope
- Feature mask: carry the per-body feature set already computed in `compiler/lir/builder.ax`
  (`lb_apply_feature_token`: `target_has_sse41/avx2/fma`, `uses_vec256`) plus the compilation-wide
  `--target-feature` set and implication closure from T476 into `LirBody` (new field or `frame_req`
  bits in `compiler/lir/lir.ax`) and from there into isel/frame. One source of truth for the
  closure (`avx2 => avx => sse4.2 => sse4.1 => ...`, `fma => avx`): reuse T476's table, do not copy it.
- SSE4.1 (only when `sse4.1` is in the closure; SSE2 sequences otherwise, unchanged): `PMULLD`,
  `PCMPEQQ`, `PBLENDVB`/`BLENDVPS`/`BLENDVPD` (implicit `XMM0` mask), `PINSRB/D/Q`, `PEXTRB/D/Q`,
  `PMINSD/UD`, `PMAXSD/UD`, `PMOVSX*`/`PMOVZX*` widening, `PTEST` for `all`/`none`, `ROUNDPS`/`ROUNDPD`
  (`imm8 0x09/0x0A/0x0B/0x08`). Encoding goes through the existing `encode.ax` `0F 38`/`0F 3A`
  emitters from `frame.ax`; no `.byte` inline-asm shortcuts (ADR-0056 option 2 rejected).
- V256 correctness: a `V256` value occupies a 32-byte slot; every V256 op lowers as two 128-bit ops on
  the halves at +0/+16 through the SSE2/SSE4.1 path. Cross-half ops (reductions, `bitmask`,
  extract/insert in the high half, shuffles, compares producing a 256-bit mask) are handled explicitly.
  Win64 V256 argument/return passing stays as specified in AXS-SBE-020 (by reference).
- `compiler/target/x64/mod.ax` re-exports as needed.

## Acceptance
- [ ] `tests/lir/simd_sse41/*` (LIR/MI or encode-level tests) show each SSE4.1 form selected with
  `@target_feature("sse4.1")` (and via `--target-feature=+sse4.1`, and implied by `+avx2`) and the SSE2
  sequence without it; encodings agree with GNU `as`/`objdump` where the existing encode tests do so.
- [ ] `tests/run/simd/sse41_native/*.ax` pass under `--interp`, native and native `-O1` with checked
  observable results (`WEAK-NATIVE 0`), including `round_ties_even`, unsigned 32-bit min/max with the
  sign bit set, and blend with mixed masks.
- [ ] `tests/run/simd/v256_split/*.ax`: `@target_feature("avx2")` functions using `f32x8`, `i32x8`,
  `u8x32`, `f64x4` (arith, compare/select, reduce, bitmask, high-half extract/insert, shuffle) give
  interp-identical results natively; at least one test fails at HEAD a3258401 (miscompile witness,
  recorded in the report).
- [ ] `tests/selfhost/bundles_current.test` passes in the snapshot; the per-task gate suite passes in
  `build-snap-T473a` under `axiomc2.exe`; `archcheck.py` clean.
- [ ] Report `_workspaces/reports/T473a-report.md` with exact `## Files changed`.

## Out of scope
- Native YMM/VEX 256-bit instructions, FMA3, gather, 32-byte stack alignment, `VZEROUPPER` (T473b).
- `std.arch.x86_64`, prefetch / non-temporal source reachability (T473c).
- Feature legality diagnostics (T476) and runtime detection / multiversioning (T477–T479).

## Notes
- Former T473 report `_workspaces/reports/T473-report.md` has the code map (MI record packing in
  isel, `x64_encode_mi_vec_inst` in frame, `lb_apply_feature_token`).
- `compiler/lir/builder.ax` and `compiler/lir/lir.ax` are hot shared files: keep the change minimal.
- `bootstrap/axiom0` is frozen (ROADMAP R3); changes stay within the `SPEC-00 §9` self-host subset.
- Build and test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T473a/build`,
  `python tools/axtest.py --compiler build-snap-T473a/build/axiomc2.exe --exclude-requires axiom0-internal`).
- Canonical syntax (`axiom-syntax`): `=` only, `.` paths.

## Log
- 2026-12-08 created by architect (unblock-T473, ADR-0056): split of T473
- 2026-12-08 22:00:58 started (attempt 1) 
- 2026-12-09 01:28:16 accepted by QA -> done
