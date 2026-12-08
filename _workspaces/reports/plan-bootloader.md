# plan-bootloader — Bootloader & OS-kernel capability (REQ-OWNER-011, ADR-0057)

## Tóm tắt
Chủ dự án (2026-12-08) muốn Axiom làm được bootloader (UEFI, BIOS) và nhân hệ điều hành như
Rust/C/Zig. Theo lần làm rõ cuối, Axiom chỉ cần *có khả năng*: compiler và ngôn ngữ cung cấp
primitive chung; binding UEFI, thư viện trợ giúp kernel và nhân demo là ví dụ tuỳ chọn ngoài core/std.
Đã thêm REQ-OWNER-011 (một yêu cầu, tier post-v1 = không chặn mốc đóng băng P23, nhưng vẫn lên lịch ở
P16 với độ ưu tiên bình thường), ADR-0057, epic E16.14 với 11 task:
- 8 task core (T699a–T699h, ưu tiên 140–145): spec SPEC-92, harness QEMU/OVMF, `unsafe asm` có lệnh
  đặc quyền/nhãn/`.code16`/`.code32`/`sym()`/`const()`, target `x86_64-uefi` và file `.efi`, kernel
  ở nửa cao, chế độ không SIMD, `@save_simd`;
- 3 task ví dụ tuỳ chọn (T699i–T699k, ưu tiên 1090–1092) trong `examples/os/`, kết thúc bằng một phép
  thử đầu-cuối trên QEMU in "Xin chào thế giới".
Không gate nào phụ thuộc vào E16.14. Đã sửa luôn lỗ hổng truy vết: REQ-OWNER-010 trước đây chỉ có
trong OWNER.md, nay đã vào CATALOG.md. Máy có sẵn QEMU 10.2.1 và OVMF 2025.11 trong WSL, nên không
cần task tải firmware.

## Decisions (details in `spec/decisions/ADR-0057-boot-kernel-capability-primitives.md`)
- **Requirement:** one requirement, REQ-OWNER-011, in OWNER.md and CATALOG.md. It is a capability
  requirement. Tier `post-v1`, because the owner said none of this blocks the P23 freeze; it is
  planned, not deferred.
- **Core vs optional:**
  - Core: T699a–T699h, plus the existing T513 (freestanding), T514 (`@global_allocator`,
    OS-free `std.core`; `covers` added) and T528 (`--format bin`; `covers` added).
  - Optional: `examples/os/{uefi,x86_64,axkern}`. These are never std. They become packages once P20
    E20.2 has path dependencies.
- **Naming:** the SPEC-88 targets `x86_64-uefi` and `x86_64-none`; `extern "efiapi"` (= Win64 on
  x86-64); `--code-model kernel`, `--image-base`, `--target-feature=-sse`, `@save_simd`. Only `=` and
  `.` appear in the examples.
- **16-bit approach:** asm-only. `.code16`/`.code32` live in `unsafe asm` inside `@naked` functions,
  and the encodings are checked against GNU `as`. There is no i386 backend for Axiom code (Revisit).
  New internal relocations `Abs16`/`Rel16` are resolved by `--format bin`; COFF rejects them.
- **Privileged instructions:** through `unsafe asm`, not intrinsics. The current T534 assembler
  lacks them (51 mnemonics, no labels, no `in`/`out`, CR/MSR moves, `lgdt` …), so T699c adds them.
- **UEFI:** reuses the PE32+ writer and the Win64 ABI. Subsystem 10, `.reloc` always, no imports.
- **Primary kernel path:** a PE32+ higher-half kernel loaded by an Axiom UEFI loader. It reuses the
  tested PE/COFF chain and does not wait for T066 (ELF).
  - ELF/Multiboot2 and Limine are rejected for now: GRUB is not installed and there is no
    unattended sudo.
  - Dropped as tasks: the BIOS chain-loader library, Multiboot2, Limine, the SMP trampoline and the
    framebuffer console. Examples or core tests already show these.
- **No-SIMD kernels:** the kernel profile defaults to `-sse`. Floats are rejected with
  `AX_TARGET_FLOAT_DISABLED`; soft-float is Revisit.
- **Harness:** `tools/qemu_boot.py` drives WSL `qemu-system-x86_64` with debugcon (0xE9),
  isa-debug-exit (0xF4), OVMF pflash and a vvfat ESP, using TCG by default. A missing tool is
  `REQUIRES-MISSING`, and the gate is then BLOCKED, never PASS.
  - UTF-8 is checked byte-exactly through debugcon.
  - The UTF-16 code units are checked through a hex dump.
  - The ConOut serial rendering follows SPEC-92 (Revisit).
- **Scheduling:** every task depends on T313 (ROADMAP §4.2). No gate (T313, T316, T323) depends on
  any E16.14 task.

## Tools checked (2026-12-08)
- WSL 2, distribution `Ubuntu-26.04` (kernel 6.18.33.2-microsoft-standard-WSL2).
- `qemu-system-x86_64` 10.2.1 (Debian 1:10.2.1+ds-1ubuntu3.3), with the `isa-debug-exit` and
  `isa-debugcon` devices.
- OVMF 2025.11-3ubuntu7.4: `/usr/share/OVMF/OVMF_CODE_4M.fd`, `OVMF_VARS_4M.fd`, `/usr/share/ovmf/OVMF.fd`.
- GNU `as` (verified Intel syntax with `.code16`), `objdump`, `x86_64-linux-gnu-ld`, `/dev/kvm`.
- Missing: `grub-mkrescue`, `xorriso`, `mtools`, `mkfs.fat`, `nasm`; no native Windows QEMU; `sudo`
  needs a password. None is required, because the ESP is served by QEMU vvfat. No harness task is
  needed to fetch OVMF.

## New tasks (P16, epic E16.14)
| id | title (short) | owner / model / gate | priority | depends |
|---|---|---|---|---|
| T699a | SPEC-92 boot & kernel capability spec | architect / opus / opus | 140 | T313, T513, T528, T534 |
| T699b | QEMU/OVMF boot harness (`tools/qemu_boot.py`, axtest `boot`) | qa / sonnet / sonnet | 141 | T313, T699a |
| T699c | `unsafe asm` privileged instructions + local labels | backend / sonnet / sonnet | 141 | T313, T534, T699a |
| T699d | `.code16`/`.code32` modes, Abs16/Rel16 relocations, `--format bin` | backend / opus / sonnet | 142 | T313, T528, T699c |
| T699e | `sym()`/`const()` operands + BIOS real→long-mode QEMU test | backend / sonnet / sonnet | 143 | T313, T528, T699b, T699d |
| T699f | `x86_64-uefi`, `extern "efiapi"`, `.efi` image, OVMF test | backend / sonnet / sonnet | 142 | T313, T513, T528, T699b, T699c |
| T699g | `--code-model kernel`, `--image-base`, higher-half PE kernel | backend / sonnet / sonnet | 144 | T313, T528, T699f |
| T699h | kernel no-SIMD (`-sse`), `AX_TARGET_FLOAT_DISABLED`, `@save_simd` | backend / opus / sonnet | 145 | T313, T476, T513, T699b, T699c, T699f |
| T699i | (optional) `examples/os/uefi` bindings + kernel loader | stdlib / opus / sonnet | 1090 | T313, T514, T699b, T699c, T699f, T699g |
| T699j | (optional) `examples/os/x86_64` kernel helpers | stdlib / opus / sonnet | 1091 | T313, T699e, T699h, T699i |
| T699k | (optional) `axkern` end-to-end QEMU proof | stdlib / opus / opus | 1092 | T313, T699i, T699j |

Every task lists every file and directory it edits under `paths:` (monolith companions per ADR-0054
included). Acceptance criteria compare observable output: debugcon/serial bytes, the isa-debug-exit
value, `objdump` fields, or GNU `as` bytes. Each has a negative or mutation check.

## Board and requirement changes
- `covers` REQ-OWNER-011 added to T514 and T528.
- `covers` REQ-OWNER-010 added to T652, T660, T664, T668, T672, T676, T680, T684, T688 and T680a.
  REQ-OWNER-010 was missing from CATALOG.md and is now added.
- Notes added to T654 (the TargetDesc registry carries `x86_64-uefi`/`x86_64-none`) and to T066
  (kernel SysV has no red zone).
- Not touched: doing/ (T513), `build-snap-T513`, compiler sources, `docs/`. No commit or push.
- Checks: `taskctl.py validate` OK (844 tasks); `harness_check.py` HARNESS OK (only the standing
  guard-hook WARN); `reqcov.py --strict` COVERAGE OK (0 gaps, 0 problems).

## Risks
- T699e, T699f and T699h are on the edge of a 180-minute run; they have `timeout_min: 240`.
- T699a must fit `--format bin` to whatever T528 actually implements.
- The ConOut rendering of non-ASCII characters under OVMF is pinned by the spec, not yet observed
  (Revisit).

## Files changed
- spec/decisions/ADR-0057-boot-kernel-capability-primitives.md
- spec/requirements/OWNER.md
- spec/requirements/CATALOG.md
- spec/COVERAGE.md
- spec/ROADMAP.md
- _workspaces/tasks/todo/T699a-e16-14-boot-kernel-capability-spec.md
- _workspaces/tasks/todo/T699b-e16-14-qemu-ovmf-boot-test-harness.md
- _workspaces/tasks/todo/T699c-e16-14-asm-privileged-instructions-local-labels.md
- _workspaces/tasks/todo/T699d-e16-14-asm-code16-code32-modes-boot-relocs.md
- _workspaces/tasks/todo/T699e-e16-14-asm-sym-const-operands-bios-boot-test.md
- _workspaces/tasks/todo/T699f-e16-14-x86-64-uefi-target-efi-image.md
- _workspaces/tasks/todo/T699g-e16-14-kernel-code-model-higher-half-image.md
- _workspaces/tasks/todo/T699h-e16-14-kernel-nosimd-feature-save-simd-interrupts.md
- _workspaces/tasks/todo/T699i-e16-14-example-uefi-bindings-kernel-loader.md
- _workspaces/tasks/todo/T699j-e16-14-example-x86-64-kernel-helpers.md
- _workspaces/tasks/todo/T699k-e16-14-example-mini-kernel-qemu-e2e.md
- _workspaces/tasks/todo/T066-linux-x86-64-sysv-abi-elf64-writer-static-elf-link.md
- _workspaces/tasks/todo/T514-e13-3-std-core-freestanding-panic-alloc-hooks.md
- _workspaces/tasks/todo/T528-e13-6-coff-absolute-symbols-pinned-sections-raw-image.md
- _workspaces/tasks/todo/T652-e16-9-linux-x86-64-static-elf-conformance.md
- _workspaces/tasks/todo/T654-e16-1-target-desc-registry-regfile-abi-table.md
- _workspaces/tasks/todo/T660-e16-2-linux-elf-dynamic-conformance.md
- _workspaces/tasks/todo/T664-e16-3-aarch64-linux-conformance.md
- _workspaces/tasks/todo/T668-e16-4-macos-aarch64-macho-conformance.md
- _workspaces/tasks/todo/T672-e16-5-android-aarch64-jni-conformance.md
- _workspaces/tasks/todo/T676-e16-6-wasm32-conformance.md
- _workspaces/tasks/todo/T680-e16-7-riscv64-conformance.md
- _workspaces/tasks/todo/T680a-ci-qemu-user-aarch64-riscv64-jobs.md
- _workspaces/tasks/todo/T684-e16-8-cross-compilation-platform-conformance.md
- _workspaces/tasks/todo/T688-e16-10-artifact-library-matrix-conformance.md
- _workspaces/reports/plan-bootloader.md

STATUS: COMPLETE round=0
