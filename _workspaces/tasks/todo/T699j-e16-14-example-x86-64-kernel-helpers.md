---
id: T699j
title: E16.14 (optional example) — examples/os/x86_64 kernel helpers (GDT/TSS/IDT, paging, frames, PIC/PIT/LAPIC, context switch, user mode, syscall)
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T313, T699e, T699h, T699i]
priority: 1091
status: todo
attempts: 0
timeout_min: 300
paths: [examples/os/x86_64, tests/examples/os/x86_64]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md, spec/SPEC-51-raw-memory-volatile-mmio-layout.md, spec/SPEC-52-freestanding-runtime-composition.md]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699j — E16.14 (optional) — x86-64 kernel helper library example

## Goal
An optional, non-std library under `examples/os/x86_64/` (ADR-0057 D10) with the x86-64 building
blocks a kernel needs, each proven by a small kernel booted through the T699i loader.

## Scope
- `instr.ax`: wrappers over `unsafe asm` (`cli`, `sti`, `hlt`, `lgdt`/`lidt`/`ltr`, CR0/CR2/CR3/CR4,
  MSRs, `invlpg`, `swapgs`, port I/O); `serial.ax`: a COM1 16550 driver with a write-string API;
  `spin.ax`: `SpinLock<T>` on `std.sync.atomic` with an RAII guard and an IRQ-saving variant.
- `gdt.ax`, `idt.ax`, `exceptions.ax`: kernel/user code and data descriptors, TSS with IST stacks,
  a 256-entry IDT, and `extern "interrupt"` exception stubs (with and without error code) that
  report the vector, the error code and CR2.
- `paging.ax`, `frames.ax`: page-table entry types and flags, map/unmap/translate over the loader's
  physical direct map, and a bitmap frame allocator built from the `BootInfo` memory map.
- `pic.ax`, `pit.ax`, `apic.ax`: 8259 remap/mask/EOI, PIT channel 0, and the xAPIC LAPIC timer
  calibrated against the PIT.
- `context.ax`, `usermode.ax`, `syscall.ax`: a callee-saved context switch (`@naked`), entering ring 3
  with `iretq`, and `STAR`/`LSTAR`/`FMASK`/`EFER.SCE` set-up with a `@naked` `syscall` entry stub
  (`swapgs`, kernel stack switch through `sym`) and `sysretq`.

## Acceptance
Each test is a kernel booted by the T699i loader (`boot: uefi`, ESP extra file `axkern.pe`).
Debugcon lines and the exit value are compared exactly.
- [ ] `idt.test`: `int3` and a deliberate `#PF` are handled and resumed or skipped; the output
      contains the vector, the error code and the faulting address; exit 0x30.
- [ ] `paging.test`: a frame is mapped at a new virtual address, the same bytes are read through both
      mappings, unmap followed by `invlpg` makes the access fault (caught by the handler), and the
      allocator's free count is correct; exit 0x30.
- [ ] `timer.test`: at least 3 PIT IRQ0 ticks and at least 3 LAPIC timer ticks arrive within the
      timeout; exit 0x30.
- [ ] `context.test`: two contexts ping-pong a fixed number of times in a fixed order; a ring-3
      function issues `syscall` with arguments and receives the kernel's return value; a ring-3 `cli`
      raises `#GP`, which is caught; exit 0x30.
- [ ] Nothing under `std/` changes; full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699j-report.md` with exact `## Files changed`.

## Out of scope
- A scheduler policy or a full kernel (T699k is the demo). SMP, ACPI parsing, a framebuffer
  console, filesystems (ADR-0057 D10). Editing `docs/` or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14, optional example (ADR-0057 D2): low priority, no gate depends on it.
- Kernel builds use `--profile kernel` (no SIMD, T699h).
- Build and test in `build-snap-T699j`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
