---
id: T699b
title: E16.14 — QEMU/OVMF boot test harness (tools/qemu_boot.py, axtest boot kind)
phase: P16-targets-platforms
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T313, T699a]
priority: 141
status: todo
attempts: 0
paths: [tools/qemu_boot.py, tools/axtest.py, tests/boot/harness]
spec: [spec/SPEC-92-boot-kernel-capability.md, spec/decisions/ADR-0057-boot-kernel-capability-primitives.md]
covers: [REQ-OWNER-011, REQ-OWNER-010]
---
# T699b — E16.14 — QEMU/OVMF boot test harness

## Goal
Run boot images (UEFI `.efi` on OVMF, BIOS raw disk images on SeaBIOS) under WSL
`qemu-system-x86_64` from `tools/axtest.py`, and compare debugcon bytes, serial bytes and the
isa-debug-exit value exactly.

## Scope
- `tools/qemu_boot.py` (importable by axtest and runnable from the CLI):
  - Locate `wsl.exe`, `qemu-system-x86_64` and the OVMF files (`/usr/share/OVMF/OVMF_CODE_4M.fd`,
    `OVMF_VARS_4M.fd`, with fallbacks listed in SPEC-92). Report a missing tool as
    `REQUIRES-MISSING <tool>`. Convert paths with `wslpath`.
  - UEFI mode: build a temporary ESP directory (`EFI/BOOT/BOOTX64.EFI` plus extra files named by the
    test), serve it with vvfat (`-drive format=raw,file=fat:rw:<dir>`), and give each run its own copy
    of the VARS file.
  - BIOS mode: pad the image to a 512-byte multiple and attach it with `-drive format=raw`.
  - Common flags (ADR-0057 D11): q35, 256 MiB, `-display none`, `-no-reboot`, serial and debugcon to
    files, `isa-debug-exit` at 0xf4. TCG by default; `--kvm` is opt-in. A timeout (default 60 s,
    scaled by `--timeout-scale`). Map the exit status `(v << 1) | 1` back to `v`, and report
    timeout or triple fault as a distinct result.
- `tools/axtest.py`: the `// test: boot` kind and the directives defined by SPEC-92 (`boot:`,
  `debugcon:`, `serial:`, `boot-exit:`, `requires:`, ESP extra files, build flags such as
  `--target`/`--format`). A missing tool is `REQUIRES-MISSING`, which makes the gate BLOCKED and
  never PASS (R9). Boot tests are excluded from `--smoke` but included in full runs.
- Self-tests in `tests/boot/harness` that need no Axiom compiler features:
  - a Python-generated 512-byte BIOS boot sector (hand-encoded bytes: write `OK\n` to port 0xE9,
    then write 0x10 to port 0xF4) must give debugcon `OK\n` and exit value 0x10;
  - a boot sector that spins forever must give `timeout`;
  - an empty ESP under OVMF must give `timeout` or `no-exit`, not PASS;
  - a mutated expectation must give FAIL.

## Acceptance
- [ ] `python tools/axtest.py tests/boot/harness` passes on this machine (WSL Ubuntu-26.04, QEMU 10.2.1,
      OVMF 2025.11). Each self-test compares the exact debugcon bytes and the exit value.
- [ ] With `qemu-system-x86_64` hidden (a test-only env var), boot tests report `REQUIRES-MISSING` and
      the run exits non-zero.
- [ ] No other test's result changes: the axtest selftests and the smoke list pass.
- [ ] Report `_workspaces/reports/T699b-report.md` with exact `## Files changed`.

## Out of scope
- Installing packages (no sudo). GRUB/xorriso/mtools are not needed (vvfat). Editing `docs/`.

## Notes
- Phase P16, epic E16.14 (ADR-0057 D11). No gate depends on this task.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
