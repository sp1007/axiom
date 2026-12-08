---
id: T699g
title: E16.14 — x86_64-none kernel image: --code-model kernel, --image-base, higher-half PE32+ kernel
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T528, T699f]
priority: 144
status: todo
attempts: 0
paths: [compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/stages, compiler/link/pe.ax, compiler/link/linker.ax, compiler/link/mod.ax, compiler/obj, compiler/target/x64/isel.ax, compiler/target/x64/encode.ax, compiler/diag/code.ax, tests/link/kernel_image, tests/ui/kernel_image]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-55-fixed-address-declarations.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011]
---
# T699g — E16.14 — Higher-half kernel code model and kernel image

## Goal
`axiomc build --target x86_64-none --profile kernel --code-model kernel` produces a PE32+ kernel
image linked at `0xFFFF_FFFF_8000_0000` (ADR-0057 D8, D9).

## Scope
- Flags `--code-model small|kernel` and `--image-base <addr>` (also in `axiom.toml`, SPEC-92). The
  default base for `--code-model kernel` is `0xFFFF_FFFF_8000_0000`.
- Linker: every section VMA must lie in the kernel range, otherwise `AX_LINK_CODE_MODEL_RANGE`
  (names the item and its address). `ADDR32` relocations against kernel-model symbols are
  sign-extended and legal. `REL32` range checks hold for 64-bit bases.
- Codegen audit: no instruction sequence assumes a zero-extended 32-bit absolute address. Fix any
  `isel`/`encode` path that does under `--code-model kernel`.
- Kernel PE image: `Subsystem = 1` (`NATIVE`), no imports, `.reloc` kept, entry = `@entry`
  (`fn(arg0: usize) -> never`). `--format bin` also works for `x86_64-none` (T528 layout).

## Acceptance
- [ ] `tests/link/kernel_image`: `objdump -p` shows `ImageBase ffffffff80000000`, subsystem 1, no
      import directory, and the entry at the `@entry` symbol. `objdump -d` shows every data reference
      RIP-relative or sign-extended. `fn_addr(kmain)` and `static_addr` values recorded in a
      `.rdata` self-check table are ≥ `0xFFFF_FFFF_8000_0000` (golden compared).
- [ ] `tests/ui/kernel_image`: a pinned `@at(0x1000)` placement under `--code-model kernel`, and an
      `--image-base` below the kernel range, give `AX_LINK_CODE_MODEL_RANGE`.
- [ ] The hosted default (`--code-model small`) output is unchanged; full task gate in the snapshot
      (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699g-report.md` with exact `## Files changed`.

## Out of scope
- Booting the kernel (needs the optional loader, T699i/T699k). ELF kernel images (after T066; no
  task now). Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). Build and test in `build-snap-T699g`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
