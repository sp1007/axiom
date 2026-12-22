---
id: T699k
title: E16.14 (optional example) — axkern mini-kernel end-to-end QEMU proof (UEFI loader → kernel → user syscall)
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T313, T699i, T699j]
priority: 1092
status: todo
attempts: 0
timeout_min: 240
paths: [examples/os/axkern, tests/examples/os/axkern]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699k — E16.14 (optional) — `axkern` end-to-end proof

## Goal
The one end-to-end proof of REQ-OWNER-011 (ADR-0057 D2). An Axiom UEFI loader boots an Axiom
higher-half kernel under QEMU/OVMF. The kernel sets up its IDT and paging, takes timer interrupts,
switches between two kernel threads, enters user mode, and a user program makes a syscall that
prints `Xin chào thế giới` over serial. QEMU then exits with a fixed code.

## Scope
- `examples/os/axkern/`, built with `--target x86_64-none --profile kernel --code-model kernel` on the
  T699j helpers:
  - GDT/TSS/IDT, own page tables (higher half + direct map), and the frame allocator from `BootInfo`;
  - PIT or LAPIC timer preemption with a round-robin scheduler of two kernel threads;
  - one ring-3 task whose syscall `write(ptr, len)` the kernel validates (user range) and copies to
    COM1;
  - then `exit` through isa-debug-exit.
- Deterministic output: the threads do not print per tick. The scheduler records that each thread
  ran at least 3 times, and the kernel prints one summary line.
- README section in `examples/os/axkern/README.md` with build and run commands.

## Acceptance
- [ ] `tests/examples/os/axkern/axkern.test` (`boot: uefi`, ESP: the T699i loader as `BOOTX64.EFI` and
      `axkern.pe`): serial is exactly
      `axkern: idt ok\naxkern: paging ok\naxkern: timer ok\naxkern: threads ok\nXin chào thế giới\naxkern: user exit 0\n`
      (UTF-8 bytes, written by the kernel's COM1 driver), and the exit value is 0x31.
- [ ] A negative variant: a user `write` with a kernel-space pointer is rejected, the kernel prints
      `axkern: efault`, and the exit value is 0x32.
- [ ] Mutating the expected text makes the test FAIL (mutation check recorded in the QA report).
- [ ] Nothing under `std/` or `compiler/` changes; full task gate in the snapshot (`axiomc2.exe`).
- [ ] Report `_workspaces/reports/T699k-report.md` with exact `## Files changed`.

## Out of scope
- A real OS (filesystems, drivers beyond serial/timer, SMP, ELF/Multiboot2 boot). Editing `docs/`
  or `bootstrap/axiom0/`.

## Notes
- Phase P16, epic E16.14, optional example (ADR-0057 D2): low priority, no gate depends on it.
- Build and test in `build-snap-T699k`.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
