---
id: T473b
title: E12.4 — x86-64 AVX2/FMA3 native 256-bit YMM/VEX selection, 32-byte frames & VZEROUPPER
phase: P12-numeric-floating-point-simd
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T473a]
priority: 163
status: done
attempts: 1
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, tests/lir/simd_avx2, tests/run/simd/avx2_native]
locks: [compiler/target/x64/mod.ax, compiler/lir/lir.ax, compiler/lir/builder.ax]
spec: [spec/SPEC-43-simd-backend.md, spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md, 0095, tasks/0341, tasks/0344, tasks/0403, tasks/0407]
covers: [REQ-SIMD-093, REQ-SIMD-255]
started: 2026-12-09 09:39:11
finished: 2026-12-09 15:32:48
---
# T473b — E12.4 — AVX2/FMA3 native YMM/VEX selection, 32-byte frames & VZEROUPPER

## Goal
With `avx2` (and `fma`) enabled, 256-bit vector operations compile to native VEX `YMM0`–`YMM15`
instructions instead of the T473a two-halves fallback, FMA3 is used for explicit `fma`, and every
AVX function obeys the `VZEROUPPER` hygiene of AXS-SBE-022. Second part of the former T473 (ADR-0056).

## Scope
- `avx2`: VEX 256-bit forms of AXS-SBE-042 item 2 (`VMOVDQA/U`, `VMOVAPS/UPS`, `VPADD*`, `VPSUB*`,
  `VPMULLW/D`, `VADDPS/PD`, `VSUBPS/PD`, `VMULPS/PD`, `VDIVPS/PD`, `VSQRTPS/PD`, `VPAND/POR/PXOR/PANDN`,
  `VPSLLVD/Q`, `VPSRLVD/Q`, `VPSRAVD`, `VPERMD`/`VPERMQ`/`VPERM2I128`/`VEXTRACTI128`/`VINSERTI128`,
  `VPBLENDVB`/`VBLENDVPS`/`VBLENDVPD`, `VGATHERDPS`/`VGATHERDPD` after the active-lane bounds check).
  Ops with no native YMM form keep the T473a halves fallback.
- `fma`: `LIR_INST_VFMA` → `VFMADD213PS/PD` (128 and 256 bit); uncontracted `a * b + c` stays
  mul + add (SPEC-41 AXS-FLT-014).
- Frame: 32-byte V256 slots aligned to 32, `RSP` realigned to 32 in functions holding them,
  `REG_CLASS_VEC256` liveness/regalloc or slot-based model consistent with T472's `Vec128` model,
  live YMM values spilled across calls (Win64: upper halves of `YMM6`–`YMM15` are volatile).
- `VZEROUPPER` (`C5 F8 77`) before every `RET` and before every `CALL` to a callee not statically
  known to be AVX-enabled, in functions that touch a YMM register (AXS-SBE-022).
- Encoding through the `encode.ax` VEX emitters (T471); MI verifier accepts the new forms and
  rejects illegal register-class / VEX state with `AX_ICE_INTERNAL` (AXS-SBE-050).

## Acceptance
- [ ] `tests/lir/simd_avx2/*` show YMM/VEX and FMA3 forms selected only when `avx2`/`fma` are enabled
  (attribute and `--target-feature`), the T473a fallback otherwise, and `VZEROUPPER` before `RET` and
  non-AVX calls (and not in functions that never touch YMM).
- [ ] `tests/run/simd/avx2_native/*.ax` pass under `--interp`, native and native `-O1` with checked
  observable results (`WEAK-NATIVE 0`): 256-bit integer/float arith, variable shifts, permutes,
  blends, gather with in-bounds and trapping lanes, FMA results bit-identical to the oracle's fused
  result, a call-heavy test with more than 16 live vectors across calls.
- [ ] The report states that the host CPU supports AVX2 and FMA (how it was checked).
- [ ] `tests/selfhost/bundles_current.test` passes in the snapshot; the per-task gate suite passes in
  `build-snap-T473b` under `axiomc2.exe`; `archcheck.py` clean.
- [ ] Report `_workspaces/reports/T473b-report.md` with exact `## Files changed`.

## Out of scope
- `std.arch.x86_64` intrinsics, prefetch / non-temporal source reachability (T473c).
- AVX-512 / 512-bit native forms (512-bit stays split, T470); runtime detection and multiversioning
  (T477–T479).

## Notes
- Builds on the T473a feature mask and 32-byte halves layout; reuse its slot model.
- `bootstrap/axiom0` is frozen (ROADMAP R3); changes stay within the `SPEC-00 §9` self-host subset.
- Build and test inside the task snapshot (`build-snap-T473b`), as in T473a.
- Canonical syntax (`axiom-syntax`): `=` only, `.` paths.

## Log
- 2026-12-08 created by architect (unblock-T473, ADR-0056): split of T473
- 2026-12-09 09:39:11 started (attempt 1) 
- 2026-12-09 15:32:48 accepted by QA -> done
