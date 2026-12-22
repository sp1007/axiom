---
id: T699h
title: E16.14 — Kernel no-SIMD feature set (-sse), AX_TARGET_FLOAT_DISABLED and @save_simd interrupt handlers
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T476, T513, T699b, T699c, T699f]
priority: 145
status: todo
attempts: 0
timeout_min: 240
paths: [compiler/target/x64/isel.ax, compiler/target/x64/frame.ax, compiler/target/x64/encode.ax, compiler/lir, compiler/types/typeck.ax, compiler/types/check, compiler/hir, compiler/driver/pipeline.ax, compiler/driver/stages, compiler/diag/code.ax, tests/mc/kernel_nosimd, tests/ui/kernel_nosimd, tests/boot/uefi_save_simd]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/SPEC-44-cpu-features-multiversioning.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011]
---
# T699h — E16.14 — No-SIMD kernels and `@save_simd`

## Goal
Kernel code never touches XMM/YMM state unless asked to, and interrupt handlers can opt in to save
the SSE state (ADR-0057 D8).

## Scope
- `--profile kernel` defaults to `-sse` through the T476 feature hierarchy (all dependents off).
  `--target-feature=+sse2` re-enables SIMD.
- With SSE off, the backend emits no XMM/YMM instruction anywhere: aggregate copy/zero/move, spills,
  argument passing, `memcpy`/`memset` lowering, and constant materialisation use GPRs or
  `rep movsb`/`rep stosb`. `f32`/`f64` arithmetic, conversions and literals that need SSE give
  `AX_TARGET_FLOAT_DISABLED` (span on the expression); there is no soft-float lowering.
- `@save_simd` on `extern "interrupt"` functions: `FXSAVE64`/`FXRSTOR64` into a 16-byte-aligned
  512-byte area of the handler frame. The attribute on any other function is an error. A kernel built
  with SIMD enabled warns `AX_FRE_INTERRUPT_SIMD_UNSAVED` for an interrupt handler without it.

## Acceptance
- [ ] `tests/mc/kernel_nosimd`: kernel-profile builds of programs with large struct copies, array
      zeroing, by-value aggregates and slices contain no `xmm`/`ymm` register in `objdump -d` (the test
      greps and fails on any match). The same programs built hosted still use SSE where they did
      before.
- [ ] `tests/ui/kernel_nosimd`: float use in a kernel build, `@save_simd` on a normal fn, and the
      unsaved-SIMD warning are each diagnosed.
- [ ] `tests/boot/uefi_save_simd` (`boot: uefi`, SSE enabled): the app copies the firmware IDT, installs
      a `@save_simd extern "interrupt"` handler at vector 0x40 that overwrites xmm0–xmm15, loads known
      values, executes `int 0x40`, and reports on debugcon `saved=ok`; a second handler without
      `@save_simd` reports `unsaved=clobbered` (proving the probe detects loss); the exit value is 0x12.
- [ ] Full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699h-report.md` with exact `## Files changed`.

## Out of scope
- Soft-float (ADR-0057 Revisit). XSAVE/AVX state (`@save_simd` saves only SSE via FXSAVE). Editing
  `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). T513 delivered `extern "interrupt"` without SIMD saving.
- Build and test in `build-snap-T699h`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
