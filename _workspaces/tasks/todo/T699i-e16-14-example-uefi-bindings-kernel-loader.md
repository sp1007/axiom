---
id: T699i
title: E16.14 (optional example) — examples/os/uefi bindings and UEFI kernel loader for higher-half PE kernels
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T514, T699b, T699c, T699f, T699g]
priority: 1090
status: todo
attempts: 0
timeout_min: 300
paths: [examples/os/uefi, examples/os/README.md, tests/examples/os/uefi]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md, spec/SPEC-52-freestanding-runtime-composition.md]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699i — E16.14 (optional) — UEFI bindings and kernel loader example

## Goal
An optional, non-std Axiom library under `examples/os/uefi/` (ADR-0057 D10) that a UEFI bootloader
can use, and a loader built on it that boots a higher-half `x86_64-none` PE kernel (D9).

## Scope
- Bindings, written in Axiom with `extern "efiapi"` function-pointer fields in `@repr(C)` tables:
  `SystemTable`, `BootServices` (`AllocatePages`, `GetMemoryMap`, `ExitBootServices`,
  `LocateProtocol`, `HandleProtocol`, `Stall`), `SimpleTextOutput`, `LoadedImage`,
  `SimpleFileSystem`/`File` (open, read, get info), `GraphicsOutput` (mode and framebuffer), status
  codes, GUIDs, ACPI RSDP lookup in the configuration table, and UTF-8 → UTF-16 conversion into a
  caller buffer.
- Loader (`examples/os/uefi/loader.ax` + `main.ax`):
  - read `\axkern.pe` from the boot volume and parse the PE32+ headers (reject anything that is not
    an `x86_64-none` kernel image);
  - allocate pages, copy sections and build 4-level page tables: identity for the low 4 GiB, the
    kernel at its image base, and a physical-memory direct map at `0xFFFF_8000_0000_0000`;
  - fill the example-defined `BootInfo` (`@repr(C)`, magic and version, memory map, framebuffer,
    RSDP, physical-map offset, kernel physical/virtual base);
  - call `ExitBootServices` (retrying on a stale map key), load CR3, and jump to the kernel entry
    with `rcx = &BootInfo`.
- `examples/os/README.md`: what is here, that it is optional and not part of std, and how to build and
  boot each example.

## Acceptance
- [ ] `tests/examples/os/uefi/hello.test` (`boot: uefi`): a bindings-based hello prints
      `Xin chào thế giới` through ConOut (serial rendering per SPEC-92) and the UTF-8 bytes on debugcon,
      reports the GOP resolution and a memory-map entry count > 0, and exits with 0x20.
- [ ] `tests/examples/os/uefi/loader.test` (`boot: uefi`, ESP extra file `axkern.pe`): the loader boots
      a stub kernel built in the test with `--target x86_64-none --profile kernel --code-model kernel`.
      The stub writes to debugcon `kernel at ffffffff8…` (its own `fn_addr`), the `BootInfo` magic
      and the memory-map count, then exits with 0x21. The debugcon lines and the exit value are
      compared exactly.
- [ ] A corrupted kernel file makes the loader print its error line and exit with 0x2F (negative test).
- [ ] Nothing under `std/` changes; full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699i-report.md` with exact `## Files changed`.

## Out of scope
- Making this a std module or a published package (P20 E20.2 later). BIOS chain-loading,
  Multiboot2, Limine (dropped, ADR-0057 D9/D10). Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14, optional example (ADR-0057 D2): low priority, no gate depends on it.
- Build and test in `build-snap-T699i`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
