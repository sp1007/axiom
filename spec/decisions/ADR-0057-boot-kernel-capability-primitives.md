# ADR-0057 — Bootloader and OS-kernel capability: core primitives vs optional examples

Status: accepted (2026-12-08, architect, plan-bootloader). Class: TYPE C (new owner requirement
REQ-OWNER-011, new epic E16.14, new spec SPEC-92). Revisit: yes (D4 asm-only 16/32-bit code, D9
primary kernel path, D11 ConOut rendering), see "Revisit" at the end.

## Tóm tắt

Chủ dự án (2026-12-08) muốn Axiom viết được bootloader (UEFI và BIOS) và nhân hệ điều hành, giống
Rust/C/Zig. Ý chủ dự án là theo mô hình Rust: ngôn ngữ và compiler phải có đủ khả năng, còn bản thân
bootloader và nhân là thư viện hoặc ví dụ tuỳ chọn nằm ngoài core/std. Quyết định:
(1) Một yêu cầu REQ-OWNER-011 về khả năng. Tier `post-v1`, nghĩa là không chặn mốc đóng băng v1
(P23), nhưng các task vẫn nằm trên board ở P16 với độ ưu tiên bình thường.
(2) Phần "core" chỉ gồm các primitive chung: target `x86_64-uefi` với file `.efi`, target
`x86_64-none` với code model kernel ở nửa cao, chế độ `.code16`/`.code32` trong `unsafe asm`, các
lệnh đặc quyền qua `unsafe asm` (không thêm intrinsic), đặc tính không SIMD cho kernel, `@save_simd`
cho trình xử lý ngắt, và harness QEMU. `@global_allocator` và tầng `std.core` đã do T514 làm;
đầu ra freestanding do T513 làm; ảnh nhị phân phẳng do T528 làm.
(3) Phần tuỳ chọn (binding UEFI kèm loader, thư viện trợ giúp x86-64 cho kernel, nhân demo) nằm ở
`examples/os/`, có độ ưu tiên thấp và không gate nào phụ thuộc vào chúng.
(4) Một phép thử đầu-cuối duy nhất trên QEMU: loader UEFI → nhân → syscall in "Xin chào thế giới"
qua serial, thoát với mã cố định.
Đã kiểm tra máy: WSL Ubuntu-26.04 có qemu-system-x86_64 10.2.1, OVMF 2025.11, isa-debug-exit,
isa-debugcon, GNU as/objdump và /dev/kvm. Không có GRUB, xorriso, mtools, nasm, mkfs.fat, và không
có sudo không mật khẩu; ESP dùng vvfat của QEMU nên không cần các công cụ này.

## Context

- Owner messages 2026-12-08 (via the coordinator), three steps: (a) bootloaders UEFI + BIOS + kernel
  images tested under QEMU; (b) add what the language/compiler/library must provide to write an OS
  kernel core; (c) clarification that overrides the emphasis of (a)/(b): "the Rust model". Axiom
  must be *capable*; bootloader and kernel pieces are optional external libraries/examples; core
  primitives are minimal and generic, run at normal priority, and do not block the P23 freeze;
  one end-to-end QEMU proof is enough; prefer fewer, larger tasks.
- What exists (verified at HEAD 029dbada):
  - T513 (doing): `--profile freestanding|kernel`, CRT-free PE32+, `@entry`, `@naked`,
    `extern "interrupt"` + `iretq` (no XMM save), `@section`, `@used`, `@no_mangle`, panic trap.
    SPEC-52 AXS-FRE-010 already admits the entry signature `fn(arg0: *const u8, arg1: *const u8) ->
    usize` ("UEFI `efi_main`").
  - T514 (todo): freestanding `std.core` subset, `@panic_handler`, `@global_allocator`. The
    `std.core` / `std.alloc` / `std` split is SPEC-52 AXS-FRE-003. Atomics (P11 T405–T409, done) and
    volatile/`Mmio<T>` (SPEC-51, T506–T510, done) exist. There is no spinlock in `std`.
  - T528 (todo): COFF absolute symbols, pinned VMA sections, `--format bin`.
  - T534 (done): `unsafe asm(...)`. Its line assembler (`compiler/target/x64/encode.ax`
    `x64_encode_inline_asm*`) knows 51 mnemonics (`mov`, ALU, SSE moves, `cpuid`, `rdtsc`, fences,
    `ud2`, `.byte` …). It has **no** labels or branches, no `in`/`out`, `cli`/`sti`/`hlt`,
    `lgdt`/`lidt`/`ltr`, control-register moves, `rdmsr`/`wrmsr`, `invlpg`, `swapgs`,
    `syscall`/`sysretq`/`iretq`, `int n`, segment-register moves, far jumps, no 16/32-bit modes, and
    no symbol or constant operands.
  - SPEC-88 already names the targets `x86_64-uefi` (`target_os = "uefi"`, `target_abi = "efiapi"`,
    PE32+ `IMAGE_SUBSYSTEM_EFI_APPLICATION`) and `x86_64-none` (`target_os = "none"`); SPEC-89 lists
    the `.efi` artifact. No board task implements either. `compiler/link/pe.ax` writes only
    `IMAGE_SUBSYSTEM_WINDOWS_CUI`.
  - The P13 and P16 id blocks are full (`taskctl new-id` → "use a suffix id"); E16.13 is iOS.
- Toolchain on this machine (checked 2026-12-08): WSL 2 `Ubuntu-26.04`, kernel
  6.18.33.2-microsoft-standard-WSL2; `qemu-system-x86_64` 10.2.1 (Debian 1:10.2.1+ds-1ubuntu3.3)
  with `isa-debug-exit` and `isa-debugcon`; OVMF 2025.11-3ubuntu7.4
  (`/usr/share/OVMF/OVMF_CODE_4M.fd`, `OVMF_VARS_4M.fd`); GNU `as` (Intel syntax with `.code16`
  verified) and `objdump`; `/dev/kvm` (group `kvm`). Missing: `grub-mkrescue`, `xorriso`,
  `mtools`, `mkfs.fat`, `nasm`; `sudo` needs a password, so nothing can be apt-installed unattended
  (`apt-get download` + `dpkg-deb -x` would work without root if ever needed). No native Windows QEMU.

## Options

1. **Everything in core/std** (`std.boot.uefi`, `std.kernel.*`, BIOS loader, Multiboot2 in std,
   gated by T316). Rejected by the owner's clarification: OS-specific code in std, and it would delay
   P16/P23.
2. **Primitives in core, OS pieces as optional examples (chosen).** This mirrors Rust (`core`,
   `no_std`, `x86_64-unknown-uefi`, `code-model=kernel`, `-sse` features in rustc; `uefi-rs`, the
   `x86_64` crate and the `bootloader` crate outside std).
3. **Primitives only, no end-to-end proof.** Rejected: a capability without a running proof under
   QEMU is unverified (R9, REQ-OWNER-010).

## Decision

### D1 — Requirement
`REQ-OWNER-011` (one requirement, owner 2026-12-08): "Axiom can be used to write UEFI and legacy
BIOS bootloaders and OS kernels, as Rust, C and Zig can: the language and compiler provide the
necessary low-level primitives (freestanding and UEFI images, raw binaries, 16/32-bit boot-stub
encoding, a higher-half kernel code model, a no-SIMD kernel feature set, privileged instructions,
interrupt handlers with optional SIMD-state saving, an OS-free `core` layer with allocator and panic
hooks); OS-specific support (UEFI bindings, kernel helpers, demo kernel) lives in optional
libraries/examples outside core/std; the capability is proven by building and booting under QEMU".
Tier `post-v1`: it is not a P23 prerequisite. Its tasks are nevertheless on the board in P16 at
normal priority and run as soon as their dependencies are done. It is not deferred.

### D2 — Core vs optional split
Core (compiler/language/std.core), E16.14 tasks T699a–T699h plus the existing T513, T514 and T528.
Optional (`examples/os/`), E16.14 tasks T699i–T699k at priority 1090+. **No gate depends on any
E16.14 task**: neither T316 nor T313 nor T323. The existing P13 tasks keep their gates.

### D3 — Canonical naming (only `=` and `.`)
- Targets (SPEC-88 names, no new spellings): `--target x86_64-uefi` and `--target x86_64-none`.
  Manifest: `[build] target = "x86_64-uefi"`, `profile = "kernel"`. Conditions:
  `@cfg(target_os = "uefi")`, `@cfg(target_os = "none")`.
- `x86_64-uefi` implies `--profile freestanding` (or `kernel` when given), the `.efi` artifact and
  the Win64 ABI. `x86_64-none` accepts `--profile freestanding|kernel` and the formats `pe`
  (default) and `bin`; `elf` follows once T066 exists (no task now).
- `extern "efiapi"` is the calling-convention name for firmware function-pointer types. On x86-64 it
  is exactly `Win64` (UEFI spec 2.10 §2.3.4), so it reuses `compiler/abi/win64.ax`. On other targets
  it is rejected until that target's UEFI ABI exists.
- New flags: `--code-model small|kernel` (default `small`), `--image-base <addr>`. New attribute:
  `@save_simd` on `extern "interrupt"` functions. The no-SIMD feature set is spelled with the T476
  feature syntax: `--target-feature=-sse` (removing `sse` removes every dependent feature through the
  T476 hierarchy).
- Example (canonical):
  ```axiom
  @entry
  pub fn efi_main(image: *const u8, system_table: *const u8) -> usize {
      let st = system_table as *const uefi.SystemTable;
      return uefi.console_write(st, "Xin chào thế giới\r\n");
  }
  ```

### D4 — 16/32-bit encoding: asm-only modes
Axiom code is compiled only for 64-bit long mode. Real-mode and protected-mode code is written as
`@naked` functions whose body is `unsafe asm(...)`, with GNU-style mode directives `.code16`,
`.code32` and `.code64` in the template. The mode lasts until the next directive or the end of the
statement; a non-`@naked` function may use only `.code64`. The assembler applies the mode's
operand-size and address-size rules: `0x66`/`0x67` prefixes, no REX outside 64-bit mode, 16-bit
ModRM addressing (`[bx+si]` …), the short `inc`/`dec` forms, far `jmp`/`call` with `seg:off`. The same
assembler gains local labels (scoped to one `asm` statement) and two operand kinds,
`sym(path.to.item)` and `const(expr)`, referenced in the template as `{0}`, `{1}` … (register
operands stay explicit, as in T534). ObjModel gains internal relocation kinds `Abs16`, `Abs32`
(zero-extended), `Rel8` and `Rel16`. `--format bin` resolves them. The COFF writer rejects
`Abs16`/`Rel16` with `AX_LINK_RELOC_UNREPRESENTABLE` (COFF AMD64 has no 16-bit relocations).
Rejected: an i386/real-mode backend for full Axiom code (a second data layout with 32-bit
`usize`, as in Rust's `i386-code16-boot-sector` target). It costs a backend and every boot stub
that C/Rust loaders use fits in asm. Encodings are checked against GNU `as` (`--32`, `.code16`) in
WSL.

### D5 — Privileged instructions through `unsafe asm`
No intrinsics. `unsafe asm` covers them once T699c extends the assembler (D4 list plus `cli`, `sti`,
`hlt`, `lgdt`, `lidt`, `ltr`, `sgdt`, `sidt`, `mov` to/from `cr0`/`cr2`/`cr3`/`cr4`/`cr8` and segment
registers, `rdmsr`, `wrmsr`, `invlpg`, `in`/`out` (imm8 and `dx`, 8/16/32-bit), `swapgs`, `syscall`,
`sysretq`, `iretq`, `int imm8`, `int3`, `rep movsb`/`stosb`, `lodsb`, `wbinvd`, `xgetbv`, `rdrand`,
`jmp`/`jcc`/`call`/`loop` to labels and `sym`, `retfq`/`lretq`, `push imm`, `lea` with `sym`).
Wrapper functions (`read_cr3()`, `outb(port, v)` …) belong to the optional x86-64 library.

### D6 — UEFI image: reuse the PE32+ writer and the Win64 ABI
`--target x86_64-uefi` writes a PE32+ image: `Machine = AMD64`; `Subsystem = 10`
(`EFI_APPLICATION`); `DllCharacteristics = DYNAMIC_BASE | NX_COMPAT`; a `.reloc` directory is always
emitted, because firmware loads at any address; no import directory; entry = the `@entry` function
with the SPEC-52 signature `fn(*const u8, *const u8) -> usize`; file name `<stem>.efi`. Stack probes
stay inline (ADR-0003), with no `__chkstk` import. SSE2 stays enabled (UEFI x64 runs with SSE
enabled). Subsystems 11/12 (boot/runtime drivers) are a flag on the same writer and are out of scope.

### D7 — Flat binaries reuse T528 `--format bin`
No MBR knowledge in the compiler. A boot sector is an ordinary image whose lowest pinned VMA is
`0x7C00`. The file starts at the lowest pinned VMA, and gaps are zero-filled (T528). The `0x55AA`
signature is `@at(0x7DFE) @used static BOOT_SIGNATURE: [2]u8 = [0x55, 0xAA]`. The test checks that
the file size is 512 and the signature is present.

### D8 — Kernel code model, image base, no SIMD, `@save_simd`
- `--code-model kernel` (meaningful for `x86_64-none`) requires every image VMA in
  `[0xFFFF_FFFF_8000_0000, 2^64)`. Code stays RIP-relative. Absolute 32-bit references are
  sign-extended (`ADDR32` legal against kernel-model symbols). The linker reports out-of-range
  placements as `AX_LINK_CODE_MODEL_RANGE`. `--image-base` fixes the base (default for
  `--code-model kernel`: `0xFFFF_FFFF_8000_0000`). A kernel PE image uses `Subsystem = 1` (`NATIVE`),
  has no imports, and keeps `.reloc`.
- Red zone: Win64 has none. `x86_64-none` uses the Win64 ABI in this epic. Rule for later SysV/ELF
  kernels (T066 line): under `--profile kernel` the SysV lowering never uses memory below `rsp`.
- `--profile kernel` defaults to `-sse` (no SIMD). The compiler then emits no XMM/YMM instruction:
  aggregate copy and zero lower to GPR moves or `rep movsb`/`rep stosb`. `f32`/`f64` arithmetic is
  rejected with `AX_TARGET_FLOAT_DISABLED`. There is no soft-float lowering in this epic; that is
  Revisit. `--target-feature=+sse2` re-enables SIMD in a kernel.
- `@save_simd` on an `extern "interrupt"` function saves and restores the full SSE state with
  `FXSAVE64`/`FXRSTOR64` into a 16-byte-aligned 512-byte frame area. In a kernel image with SIMD
  enabled, an interrupt handler without `@save_simd` gets the warning
  `AX_FRE_INTERRUPT_SIMD_UNSAVED`.

### D9 — Primary kernel path: PE32+ higher-half kernel loaded by an Axiom UEFI loader
The proof boots a `--target x86_64-none --profile kernel --code-model kernel` PE32+ kernel, loaded
by an Axiom UEFI application (optional example). The loader maps the kernel at its higher-half base,
builds a boot-info structure (memory map, framebuffer, RSDP, physical-memory offset; defined by the
example library, not core), calls `ExitBootServices`, and jumps to the kernel `@entry` with the
pointer in `rcx` (Win64). Reasons: it reuses the PE/COFF writer and linker that are tested since
T026–T028, it needs nothing from the ELF chain (T066, P16), and it is Windows-first like the rest of
the project. Rejected as primary: ELF64 + Multiboot2 (needs T066, a 32-bit protected-mode entry and
GRUB, which is not installable unattended here), and the Limine protocol (needs the Limine binaries).
Both stay possible later as optional libraries: a Multiboot2 header is a `@section` static plus a
`.code32` stub, and no task is planned for it now.

### D10 — Optional libraries and examples live in `examples/os/`
- `examples/os/uefi/` — UEFI bindings (system table, boot services, `SimpleTextOutput`, GOP,
  `SimpleFileSystem`, memory map, `ExitBootServices`) and the kernel loader.
- `examples/os/x86_64/` — kernel helpers: privileged-instruction wrappers, port I/O, COM1 serial,
  `SpinLock`, GDT/TSS, IDT and exception stubs, 4-level paging and a frame allocator, PIC/PIT/LAPIC
  timer, context switch, user-mode entry, `syscall`/`sysretq`.
- `examples/os/axkern/` — the demo kernel. Tests go in `tests/examples/os/`.
These are never part of `std` or the std manifests. They become packages (`axiom-uefi`,
`axiom-x86_64`) once P20 E20.2 path dependencies exist; no task is planned for that now.
Dropped after the owner's review, because an example or a core test already shows them: a separate
BIOS chain-loader (the T699e boot-sector test already goes real mode → protected mode → long mode),
the Multiboot2 header (D9), SMP AP startup (it reuses D4; possible later in the example), and a
framebuffer text console (serial is the probe).

### D11 — QEMU/OVMF test harness
`tools/qemu_boot.py` (T699b) runs `wsl.exe -e qemu-system-x86_64` with `-machine q35 -m 256M
-display none -no-reboot -serial file:<serial.log> -debugcon file:<debugcon.log> -global
isa-debugcon.iobase=0xe9 -device isa-debug-exit,iobase=0xf4,iosize=0x04`, TCG by default (KVM is
opt-in, `--kvm`), and a timeout (default 60 s).
- UEFI: `-drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd`, a per-run copy
  of `OVMF_VARS_4M.fd`, and an ESP directory `EFI/BOOT/BOOTX64.EFI` served by QEMU's vvfat
  (`-drive format=raw,file=fat:rw:<dir>`), so mtools and mkfs.fat are not needed.
- BIOS: SeaBIOS (QEMU default) with `-drive format=raw,file=<image>`.
- Windows paths are converted with `wslpath`. The QEMU exit status `(v << 1) | 1` is mapped back to
  the written value `v`.
- New axtest kind `// test: boot` with `// boot: uefi|bios`, `// debugcon:`, `// serial:`,
  `// boot-exit: <v>`, and `// requires: qemu-system-x86_64` (plus `ovmf` for UEFI). A missing tool
  makes the test `REQUIRES-MISSING` and the gate BLOCKED (R9), never skipped as PASS.
Probe for UTF-8 and UTF-16 (owner rule "Xin chào thế giới"):
- Byte-exact UTF-8 goes through debugcon (port 0xE9).
- The UTF-16 code units passed to `ConOut.OutputString` are also dumped as hex to debugcon and
  compared exactly.
- The ConOut call must return `EFI_SUCCESS`, and an ASCII sentinel written through ConOut must appear
  on serial.
- The serial rendering of the non-ASCII characters depends on OVMF's terminal type. T699a pins the
  expected bytes from edk2 TerminalDxe's documented translation for the terminal type OVMF uses, and
  the test compares against that (Revisit).

### D12 — Ids, phase, priorities, dependencies
- Epic E16.14 in P16, ids `T699a`–`T699k` (P16 block full; suffix ids per ROADMAP §4.7).
- Every task depends on the P13 gate T313 (P16 needs P13, §4.2).
- Core tasks have priorities 140–146 (normal P16 range). Optional tasks have priorities 1090–1092,
  so they run after all core work.
- T316 does not depend on any of them (D2).
- `covers: REQ-OWNER-011` is also added to the existing T514 (allocator/panic hooks, OS-free core)
  and T528 (raw binary). T513 is being gated and is not touched.

## Consequences
- New canonical spec `spec/SPEC-92-boot-kernel-capability.md` (T699a; rule ids `AXS-BOOT-NNN`),
  plus amendments to SPEC-52 (`@save_simd`, the `extern "efiapi"` cross-reference) and SPEC-88/89
  (cross-references only).
- New diagnostics: `AX_LINK_RELOC_UNREPRESENTABLE`, `AX_LINK_CODE_MODEL_RANGE`,
  `AX_TARGET_FLOAT_DISABLED`, `AX_FRE_INTERRUPT_SIMD_UNSAVED`, plus the asm diagnostics T699c–T699e
  define (unknown mnemonic or mode, undefined or duplicate label, operand not allowed in `@naked`).
- `spec/requirements/OWNER.md` and `CATALOG.md` gain REQ-OWNER-011. `CATALOG.md` also gains the
  missing REQ-OWNER-010 row, with `covers:` added to its tasks (it had been recorded in OWNER.md
  only).
- ROADMAP: E16.14 epic, phase-map ids, artifact matrix rows `x86_64-uefi` and `x86_64-none`, change
  log.
- Notes added to T654 (the TargetDesc registry must carry the two targets) and T066 (the kernel
  red-zone rule).
- No requirement dropped. No gate, P23 or self-host path changes.

## Sources
Owner 2026-12-08 (three messages via the coordinator); SPEC-52 AXS-FRE-002/003/010/013/015/023;
SPEC-55; SPEC-88 (target table, AXS-XCMP-028); SPEC-89 (`.efi` row); SPEC-44 / T476 (feature
hierarchy); SPEC-50 / T534 (`unsafe asm`); ADR-0001; ADR-0003; ADR-0005 §14; ROADMAP §4, R9;
REQ-OWNER-010; docs/base 0097 §12, §38; 0220 §11–13; 0143.

## Revisit
- D4: if the owner wants Axiom (not asm) code in 16/32-bit mode, add an i386 code-generation epic.
- D8: soft-float lowering for kernels (floating point without SSE).
- D9: an ELF64/Multiboot2 or Limine path once T066 lands, or if GRUB interop is requested.
- D11: the ConOut serial rendering of non-ASCII characters (terminal type) once T699a and T699f
  have observed it.
