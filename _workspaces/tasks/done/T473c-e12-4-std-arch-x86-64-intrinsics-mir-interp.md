---
id: T473c
title: E12.4 — std.arch.x86_64 explicit intrinsics with MIR/interp lowering of prefetch, non-temporal stores & fences
phase: P12-numeric-floating-point-simd
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T473b, T476, T473d]
priority: 163
status: done
attempts: 1
paths: [std/arch/x86_64.ax, tests/run/simd/arch_x86_64, tests/ui/simd/arch_x86_64]
locks: [compiler/mir/builder.ax, compiler/lir/builder.ax, compiler/interp/interp.ax, std/core/prelude.ax]
spec: [spec/SPEC-43-simd-backend.md, spec/SPEC-44-cpu-features-multiversioning.md, spec/decisions/ADR-0056-simd-x64-feature-gated-backend-split.md, 0095, tasks/0341, tasks/0344, tasks/0403]
covers: [REQ-SIMD-009, REQ-SIMD-010, REQ-SIMD-093, REQ-SIMD-117, REQ-SIMD-172, REQ-SIMD-173, REQ-SIMD-255, REQ-SIMD-279]
started: 2026-12-13 15:38:50
finished: 2026-12-13 16:59:23
---
# T473c — E12.4 — `std.arch.x86_64` intrinsics with MIR/interp lowering

## Goal
Programs can call the explicit x86-64 architecture intrinsics of AXS-SBE-043 from
`std.arch.x86_64`; prefetch and non-temporal stores reach the existing `LIR_INST_PREFETCH` /
`LIR_MEM_FLAG_NONTEMPORAL` forms and emit real `PREFETCH*` / `MOVNT*` instructions, while the
interpreter gives the same observable results and traps on misuse. Third part of the former T473
(ADR-0056).

## Scope
- New `std/arch/x86_64.ax` (`module std.arch.x86_64`): `pub unsafe fn` `prefetch_t0/t1/t2/nta`,
  `store_nontemporal_i128`, `store_nontemporal_f32x4`, `store_nontemporal_f64x2`,
  `store_nontemporal256_i256`, `store_nontemporal256_f32x8`, `load_nontemporal_i128`; safe `sfence`,
  `lfence`, `mfence`, `pause`; pure value intrinsics (at least `paddb_128`, `pmaddwd_128`,
  `pshufb_128`, `vpaddd_256`, `vfmadd213_ps256`) written over `std.simd` operations so they use the
  T473a/T473b selection. Mark the AVX2/FMA ones with `@target_feature` so T476's legality check applies.
- `compiler/mir/builder.ax`: name-based lowering of the prefetch / non-temporal functions (same
  approach as `mb_try_build_volatile_call` for `std.mem.mmio` barriers) into MIR forms that
  `compiler/lir/builder.ax` turns into `LIR_INST_PREFETCH` / non-temporal stores; fences and `pause`
  reuse the existing barrier and `spin_loop_hint` lowering.
- Interpreter: prefetch is a no-op; non-temporal load/store behaves as an aligned store and traps with
  `AX_UNSAFE_INTERP_UB` (exit 125) on misalignment (16 / 32 bytes) or out-of-bounds (AXS-SBE-050).

## Acceptance
- [ ] `tests/run/simd/arch_x86_64/*.ax` pass under `--interp`, native and native `-O1` with checked
  observable results (`WEAK-NATIVE 0`): streaming copy with `store_nontemporal_*` + `sfence`,
  prefetch in a loop, fences, `pause`, the value intrinsics; misaligned and out-of-bounds non-temporal
  stores trap with exit 125 in `--interp`.
- [ ] An MI/asm-level test shows `PREFETCHT0`/`PREFETCHNTA`, `MOVNTDQ`/`MOVNTPS`, `SFENCE` emitted.
- [ ] `tests/ui/simd/arch_x86_64/*.ax`: calling an `unsafe` intrinsic outside `unsafe` gives
  `AX_UNSAFE_REQUIRED` (AXS-SBE-051 example).
- [ ] `tests/selfhost/bundles_current.test` passes in the snapshot; the per-task gate suite passes in
  `build-snap-T473c` under `axiomc2.exe`; `archcheck.py` clean.
- [ ] Report `_workspaces/reports/T473c-report.md` with exact `## Files changed`.

## Out of scope
- `cpuid`/`xgetbv` and `is_x86_feature_detected` (T477, which later edits `std/arch/x86_64.ax`).
- New instruction selection in `compiler/target/x64` (done in T473a/T473b).

## Notes
- The former T473 report `_workspaces/reports/T473-report.md` §3 maps the MIR/LIR entry points.
- `compiler/mir/builder.ax` and `compiler/lir/builder.ax` are hot shared files: keep the change minimal.
- `bootstrap/axiom0` is frozen (ROADMAP R3); changes stay within the `SPEC-00 §9` self-host subset.
- Build and test inside the task snapshot (`build-snap-T473c`).
- Canonical syntax (`axiom-syntax`): `=` only, `.` paths.
- ADR-0060: 32-byte aligned frames come from T473d (dependency). `store_nontemporal256_*` may emit
  `VMOVNTDQ`/`VMOVNTPS ymm` only on the caller's stated alignment (`unsafe` contract); stack destination buffers
  in tests rely on T473d's realignment. Do not change frame layout here.

## Log
- 2026-12-08 created by architect (unblock-T473, ADR-0056): split of T473
- 2026-12-09 architect: depends on T473d (aligned frames, ADR-0060 D2; T473b QA follow-up 1)
- 2026-12-13 15:38:50 started (attempt 1) T473c-impl
- 2026-12-13 16:59:23 accepted by QA -> done
