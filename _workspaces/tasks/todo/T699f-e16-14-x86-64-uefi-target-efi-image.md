---
id: T699f
title: E16.14 — x86_64-uefi target, extern "efiapi" and .efi PE32+ EFI_APPLICATION image, booted under OVMF
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T513, T528, T699b, T699c]
priority: 142
status: todo
attempts: 0
timeout_min: 240
paths: [compiler/driver/opts.ax, compiler/driver/pipeline.ax, compiler/driver/stages, compiler/link/pe.ax, compiler/link/linker.ax, compiler/link/mod.ax, compiler/abi/win64.ax, compiler/types/typeck.ax, compiler/types/check, compiler/hir, compiler/diag/code.ax, tests/link/uefi, tests/ui/uefi, tests/boot/uefi_min]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-88-cross-compilation-platform-layer.md, spec/SPEC-89-artifact-library-matrix.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md, 0097, 0220]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699f — E16.14 — `x86_64-uefi` target and `.efi` images

## Goal
`axiomc build --target x86_64-uefi` produces a `.efi` application that OVMF boots (ADR-0057 D3, D6).
The program is written with no library support, which proves the primitive itself.

## Scope
- Register the `x86_64-uefi` target in the driver (SPEC-88 row: `target_os = "uefi"`,
  `target_abi = "efiapi"`, the implied `--profile freestanding` and `.efi` artifact, and the `@cfg`
  values). Also register `x86_64-none` (flag plumbing only; its kernel image is T699g).
- `extern "efiapi"` = Win64 on x86-64, for functions and function-pointer types; rejected on targets
  without a UEFI ABI.
- PE32+ writer: `Subsystem = 10`, `DllCharacteristics = DYNAMIC_BASE | NX_COMPAT`, `.reloc` always
  emitted, no import directory, entry = the `@entry` function (SPEC-52 signature
  `fn(*const u8, *const u8) -> usize`), output `<stem>.efi`. Stack probes stay inline.
- `tests/boot/uefi_min`: an EFI app that uses raw `@repr(C)` structs and pointer offsets only:
  - reads `SystemTable.ConOut` and calls `OutputString` through an `extern "efiapi"` function
    pointer with a UTF-16 `[N]u16` buffer holding `Xin chào thế giới\r\n`, plus the ASCII sentinel
    line SPEC-92 defines;
  - writes the UTF-8 bytes of the same text and the UTF-16 hex dump to debugcon with `unsafe asm`
    `out`, and `conout=<status>`;
  - exits through port 0xF4 with value 0x11.

## Acceptance
- [ ] `tests/link/uefi`: `objdump -p` shows `Subsystem 0000000a (EFI application)`, a non-empty base
      relocation directory, no import directory, and the entry RVA = `efi_main`. The image is
      deterministic (byte-identical across two builds).
- [ ] `tests/boot/uefi_min` (`boot: uefi`): debugcon is exactly the UTF-8 text, the SPEC-92 UTF-16 hex
      dump and `conout=0`; serial contains the ASCII sentinel and the SPEC-92 rendering of the
      Vietnamese line; the exit value is 0x11.
- [ ] `tests/ui/uefi`: `extern "efiapi"` on a non-UEFI-capable target, a missing `@entry`, and a wrong
      entry signature give their diagnostics.
- [ ] Hosted `x86_64-windows` output is byte-identical to before for `tests/run` samples (no
      regression); full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699f-report.md` with exact `## Files changed`.

## Out of scope
- UEFI protocol bindings and the loader (optional example T699i). Boot/runtime driver subsystems
  11/12. aarch64-uefi. Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057). Monolith lock rule (ADR-0054): `pipeline.ax` →
  `compiler/driver/stages`, `typeck.ax` → `compiler/types/check`; both are in `paths`.
- When T654 lands later, its TargetDesc registry carries these two targets (noted on T654).
- Build and test in `build-snap-T699f`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
