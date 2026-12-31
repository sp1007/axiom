# SPEC-92 — Boot & OS-Kernel Capability Primitives (`x86_64-uefi`, `x86_64-none`, `unsafe asm` modes, QEMU harness)

**Status:** draft (T699a, 2026-12-30) | **Owner:** axiom-architect | **Phase:** P16 (`E16.14`: `T699a`–`T699k`) | **Prefix:** `AXS-BOOT-NNN`
**Decision:** `spec/decisions/ADR-0057-boot-kernel-capability-primitives.md` (D1–D12; this spec makes D3–D11 testable).
**Covers:** `REQ-OWNER-011`.
**Integrates:** `SPEC-44` (CPU features), `SPEC-50` (`unsafe asm`, FFI), `SPEC-52` (freestanding profiles, `@entry`, `extern "interrupt"`), `SPEC-55` (`@at`/`@addr`), `SPEC-88` (targets, `@cfg`), `SPEC-89` (artifact matrix); corpus `0097 §12, §38`, `0220 §11–13`, `0143`.
**Consumers:** `T699b`–`T699k` (every later E16.14 task implements against this spec).

## Tóm tắt

Đặc tả này biến ADR-0057 thành quy tắc kiểm chứng được để Axiom viết được bootloader UEFI/BIOS và
nhân hệ điều hành theo mô hình Rust: core chỉ cung cấp primitive chung, còn binding UEFI, thư viện
trợ giúp kernel và nhân demo nằm ở `examples/os/` tuỳ chọn, không gate nào phụ thuộc vào chúng.
Nội dung chính: hai target `x86_64-uefi` (ảnh `.efi`, ABI Win64 qua `extern "efiapi"`) và
`x86_64-none` (ảnh `pe`/`bin`, code model kernel ở nửa cao); mở rộng `unsafe asm` với chế độ
`.code16`/`.code32`/`.code64` trong hàm `@naked`, nhãn cục bộ, toán hạng `sym(...)`/`const(...)`,
các lệnh đặc quyền và relocation nội bộ 16/32-bit; bố cục `--format bin` đúng như T528/T528a đã
làm (section chưa pin xếp sau vùng pin, căn 16 byte); mặc định không SIMD cho `--profile kernel`
kèm `@save_simd` cho trình xử lý ngắt; và hợp đồng harness QEMU/OVMF (loại test `boot` của axtest,
bố cục ESP, mã thoát, phép thử "Xin chào thế giới" qua ConOut/debugcon/serial). Mọi ví dụ dùng cú
pháp chuẩn: chỉ `=` để gán/khai báo, chỉ `.` để phân giải namespace.

## 0. Decision map (ADR-0057 → rules)

| ADR-0057 | Rules |
|---|---|
| D3 naming, targets, flags | AXS-BOOT-001, 002, 003, 005 |
| D4 asm-only 16/32-bit modes | AXS-BOOT-006, 008, 009, 010 |
| D5 privileged instructions | AXS-BOOT-007 |
| D6 UEFI image | AXS-BOOT-004, 005 |
| D7 flat binaries (T528) | AXS-BOOT-011, 012 |
| D8 kernel code model / no SIMD / `@save_simd` | AXS-BOOT-013, 014, 015, 016 |
| D9 primary kernel path (PE higher-half) | AXS-BOOT-013, 020 |
| D10 `examples/os/` boundary | AXS-BOOT-020 |
| D11 QEMU/OVMF harness | AXS-BOOT-017, 018, 019 |
| Consequences (diagnostics) | AXS-BOOT-021 |

D1, D2 and D12 are requirement/split/planning decisions and need no rule; AXS-BOOT-020 records the
D2 boundary that later tasks must not cross. Rule ids are stable and never renumbered. Each rule
below states its sources and a positive and a negative test sketch (`+` / `-`): the sketch is the
minimum a conformance test for that rule must check, not a substitute for the rule text.

## 1. Targets and naming

### AXS-BOOT-001 — Target `x86_64-uefi` (ADR-0057 D3, D6; SPEC-88 target table)

`--target x86_64-uefi` selects: arch `x86_64`, `target_os = "uefi"`, `target_abi = "efiapi"`,
Win64 calling convention, PE32+ image format, 64-bit pointers, little-endian. It implies
`--profile freestanding` when no profile is given; an explicit `--profile kernel` is accepted and
keeps the UEFI image rules. An explicit `--profile hosted` or `--profile system` with this target
is rejected (`AX_DRIVER_INVALID_PROFILE`, span = the `--profile` value; this extends that code
from unknown profile names to a known profile incompatible with the target — see AXS-BOOT-021 and
SPEC-52 AXS-FRE-002). The default artifact is
the executable `<stem>.efi` (AXS-BOOT-004); `--format` accepts only `efi` (the default) and `pe`
(same bytes, `<stem>.pe` name is not produced — `pe` is accepted as a synonym spelling and still
writes `<stem>.efi`); `--format bin` on this target is rejected with
`AX_DRIVER_FORMAT_UNSUPPORTED`. SSE2 stays enabled (UEFI x64 runs with SSE enabled, ADR-0057 D6),
so the kernel no-SIMD default of AXS-BOOT-014 does not apply unless `--profile kernel` is explicit.
Example:

```axiom
@entry
pub fn efi_main(image: *const u8, system_table: *const u8) -> usize {
    return 0
}
```

`+` Build the example with `--target x86_64-uefi`: exit 0, output file `<stem>.efi`, no profile flag needed.
`-` Same source with `--target x86_64-uefi --profile hosted`: exit 2, `AX_DRIVER_INVALID_PROFILE`.
[ADR-0057 D3, D6; SPEC-88; SPEC-52 AXS-FRE-002, AXS-FRE-010]

### AXS-BOOT-002 — Target `x86_64-none` (ADR-0057 D3; SPEC-88, SPEC-89)

`--target x86_64-none` selects: arch `x86_64`, `target_os = "none"`, `target_abi = "win64"` (the
Win64 ABI is used for bare-metal x86-64 in this epic, ADR-0057 D8), PE32+ image format by default,
64-bit pointers, little-endian. It accepts `--profile freestanding` and `--profile kernel`; with no
profile it implies `freestanding`. `--format pe` is the default and, when `-o` is omitted, writes
the executable as `<stem>.pe` (PE32+ image bytes; never `<stem>.elf` or an extensionless name on
this target — SPEC-89's bare-metal row states the same). `--format bin` (AXS-BOOT-011) writes
`<stem>.bin` when `-o` is omitted. An explicit `-o <path>` overrides either default name.
`elf` is not accepted until the ELF chain (T066) exists: `--format elf` is rejected with
`AX_DRIVER_FORMAT_UNSUPPORTED`, never silently mapped to `pe`. Requesting a dynamic library kind
on this target stays `AX_DRIVER_INVALID_ARTIFACT_KIND` (SPEC-89).
`+` `--target x86_64-none --profile kernel` on a freestanding `@entry` program: exit 0, `<stem>.pe` written; the same build with `--format bin`: exit 0, `<stem>.bin` flat image written.
`-` `--target x86_64-none --format elf`: exit 2, `AX_DRIVER_FORMAT_UNSUPPORTED` naming `elf`.
[ADR-0057 D3, D8, D9; SPEC-88; SPEC-89]

### AXS-BOOT-003 — `@cfg` keys, manifest spelling, new flags (ADR-0057 D3; SPEC-88)

The closed `@cfg` key/value matrix gains no new keys; the existing keys take these values:
`@cfg(target_os = "uefi")` is true exactly for `x86_64-uefi`, `@cfg(target_os = "none")` exactly
for `x86_64-none`, `@cfg(target_abi = "efiapi")` exactly for `x86_64-uefi`, and
`@cfg(target_arch = "x86_64")` for both. Manifest spelling in `axiom.toml` is:

```toml
[build]
target = "x86_64-uefi"
profile = "kernel"
```

New CLI flags, also accepted as `[build]` keys of the same name with `-` replaced by `_`
(`code_model`, `image_base`): `--code-model small|kernel` (default `small`) and
`--image-base <addr>` where `<addr>` is an unsigned 64-bit integer in decimal or `0x` hex.
An unknown `--code-model` value is `AX_DRIVER_INVALID_CODE_MODEL` (exit 2, span = the flag value);
a malformed or overflowing `--image-base` is `AX_DRIVER_INVALID_IMAGE_BASE` (exit 2, span = the
flag value). CLI flags override manifest keys. No other spellings are canonical: in particular the
target names are exactly `x86_64-uefi` and `x86_64-none` (vendor-expanded aliases, if accepted at
all, follow SPEC-88 normalisation and are never printed back).
`+` A module with `@cfg(target_os = "uefi")` and `@cfg(target_os = "none")` items built for each target keeps exactly the matching item.
`-` `--code-model medium`: exit 2, `AX_DRIVER_INVALID_CODE_MODEL`; `--image-base 0xZZ`: exit 2, `AX_DRIVER_INVALID_IMAGE_BASE`.
[ADR-0057 D3; SPEC-88 AXS-XCMP-002]

## 2. UEFI image

### AXS-BOOT-004 — `.efi` image contents (ADR-0057 D6)

A `--target x86_64-uefi` executable is a PE32+ image reusing the existing PE writer. A test reading
it with `objdump -p` (or an equivalent PE parser) must find exactly these pinned fields; every
other header field follows the normal PE writer rules and is not pinned here:

| Field | Required value |
|---|---|
| COFF `Machine` | `0x8664` (`IMAGE_FILE_MACHINE_AMD64`) |
| Optional header `Magic` | `0x20B` (PE32+) |
| `Subsystem` | `10` (`IMAGE_SUBSYSTEM_EFI_APPLICATION`) |
| `DllCharacteristics` | bits `0x0040` (`DYNAMIC_BASE`) and `0x0100` (`NX_COMPAT`) both set |
| `AddressOfEntryPoint` | RVA of the `@entry` function (SPEC-52 AXS-FRE-010 signature `fn(*const u8, *const u8) -> usize`) |
| Data directory 5 (`.reloc`, base relocation) | non-zero RVA and non-zero size, always emitted |
| Data directory 1 (import) | RVA `0`, size `0` (no import directory, no `__chkstk` import) |
| `SectionAlignment` | `0x1000` |
| `SizeOfImage` | a multiple of `SectionAlignment`, covering every section |
| `ImageBase` | the `--image-base` value when given, otherwise the PE writer default |

Stack probes stay inline (ADR-0003). Subsystems 11/12 (boot/runtime drivers) are out of scope and
must not be selectable in this epic. The image must load at an address different from `ImageBase`
using only its `.reloc` directory (firmware loads at any address).
`+` Build AXS-BOOT-001's example, parse the header: every row above holds; relocating the image by `+0x100000` and applying `.reloc` fixes every absolute address.
`-` A build that emits an import directory or omits `.reloc` fails the header test even if OVMF happens to boot it.
[ADR-0057 D6; ADR-0003; SPEC-52 AXS-FRE-010; SPEC-89 `.efi` row]

### AXS-BOOT-005 — `extern "efiapi"` (ADR-0057 D3; SPEC-50)

`extern "efiapi"` is the calling-convention name for UEFI firmware function-pointer types. On
x86-64 it is exactly the Win64 convention (UEFI 2.10 §2.3.4): arguments in `rcx`, `rdx`, `r8`, `r9`,
then the stack, 32-byte shadow space, `rsp` 16-byte aligned before `call`, callee-saved set as
Win64. It is accepted on `x86_64-uefi` and `x86_64-none` (a loader calls firmware, a kernel may be
handed firmware pointers); on any other target it is rejected with `AX_FFI_UNKNOWN_ABI`
(span = the ABI string) until that target's UEFI ABI exists — the existing SPEC-50 code for an
unknown or target-unsupported ABI string, reused unchanged. `efiapi` and `win64` function-pointer
types are the same type for assignment on x86-64 targets. Example:

```axiom
pub type ConOutWrite = extern "efiapi" fn(this: *const u8, text: *const u16) -> usize
```

`+` Declare `ConOutWrite` for `x86_64-uefi` and call through it: the call site reserves shadow space and passes `this` in `rcx`.
`-` The same declaration for `x86_64-linux`: `AX_FFI_UNKNOWN_ABI` at the `"efiapi"` string.
[ADR-0057 D3; SPEC-50; SPEC-88 `target_abi`]

## 3. `unsafe asm` extensions

### AXS-BOOT-006 — `.code16` / `.code32` / `.code64` modes and the `@naked` rule (ADR-0057 D4)

Axiom code is compiled only for 64-bit long mode; there is no i386/real-mode backend. Inside an
`unsafe asm(...)` template (SPEC-50, T534), the directives `.code16`, `.code32` and `.code64`
switch the assembler's encoding mode from that point until the next directive or the end of the
statement. The mode governs operand-size/address-size prefixes (`0x66`/`0x67`), forbids REX
prefixes outside `.code64`, selects 16-bit ModRM addressing (`[bx+si]`, `[bp+di]`, …) in
`.code16`, the short `inc`/`dec` register forms in `.code16`/`.code32`, and far `jmp`/`call`
with `seg:off` operands where the mode allows them. A function that is not `@naked` may use only
`.code64` (explicit or implied): `.code16` or `.code32` in a non-`@naked` function is
`AX_ASM_MODE_REQUIRES_NAKED` (span = the directive). An unknown directive is
`AX_ASM_UNKNOWN_DIRECTIVE` (span = the directive). Encodings must match GNU `as` for the same
template and mode (checked byte-for-byte in tests). Example:

```axiom
@naked
pub fn boot_stub() -> never {
    unsafe asm(".code16\n cli\n jmp 0x0000, {0}", sym(boot_stage2))
}
```

`+` Assemble the example: bytes equal GNU `as` output for the same text in `.code16` (far jump `EA` + 16-bit offset + segment).
`-` The same body without `@naked`: `AX_ASM_MODE_REQUIRES_NAKED` at `.code16`, no object emitted.
[ADR-0057 D4; SPEC-50; SPEC-52 `@naked`]

### AXS-BOOT-007 — Privileged and system instruction list (ADR-0057 D5)

No intrinsics are added. `unsafe asm` must accept, in the modes where the architecture defines
them, at least: `cli`, `sti`, `hlt`, `lgdt`, `lidt`, `ltr`, `sgdt`, `sidt`, `mov` to/from
`cr0`/`cr2`/`cr3`/`cr4`/`cr8`, `mov` to/from segment registers, `rdmsr`, `wrmsr`, `invlpg`,
`in`/`out` (imm8 and `dx` forms, 8/16/32-bit), `swapgs`, `syscall`, `sysretq`, `iretq`,
`int imm8`, `int3`, `rep movsb`, `rep stosb`, `lodsb`, `wbinvd`, `xgetbv`, `rdrand`,
`jmp`/`jcc`/`call`/`loop` to labels and to `sym(...)` operands, `retfq`/`lretq`, `push imm`, and
`lea` with a `sym(...)` operand — in addition to every mnemonic T534 already accepts. An unknown
mnemonic is `AX_ASM_UNKNOWN_MNEMONIC` (span = the mnemonic); a known mnemonic with an operand
form the mode does not define is `AX_ASM_INVALID_OPERAND` (span = the operand). Wrapper functions
(`read_cr3()`, `outb(port, v)`, …) belong to the optional library (AXS-BOOT-020), never to core.
`+` `unsafe asm("mov cr3, rax")` and `unsafe asm("out dx, al")` assemble to the GNU `as` bytes.
`-` `unsafe asm("mov cr9, rax")`: `AX_ASM_INVALID_OPERAND` (or unknown-register) at `cr9`; `unsafe asm("frobnicate rax")`: `AX_ASM_UNKNOWN_MNEMONIC`.
[ADR-0057 D5; SPEC-50]

### AXS-BOOT-008 — Local labels (ADR-0057 D4)

An `asm` template may define labels (`name:` at the start of a line, `name` an identifier) and
branch to them (`jmp name`, `jcc name`, `call name`, `loop name`). Labels are scoped to the one
`asm` statement: the same label name in two statements does not collide, and a label is never
visible as a symbol outside the statement. Branch displacement size is the smallest the mode
allows that reaches the target (short form preferred when it fits, as GNU `as` chooses).
Referencing an undefined label is `AX_ASM_UNDEFINED_LABEL` (span = the reference); defining the
same label twice in one statement is `AX_ASM_DUPLICATE_LABEL` (span = the second definition,
label note at the first).
`+` A `.code16` loop `1: lodsb / test al, al / jnz 1` written with a named label assembles and the `jnz` displacement matches GNU `as`.
`-` `jmp nowhere` with no `nowhere:` in the statement: `AX_ASM_UNDEFINED_LABEL` at `nowhere`.
[ADR-0057 D4]

### AXS-BOOT-009 — `sym(path)` / `const(expr)` operands and `{N}` placeholders (ADR-0057 D4)

An `asm` statement gains two operand kinds beside the T534 register operands:
`sym(path.to.item)` names an item by its dot path (function, static or const item) and
`const(expr)` is a compile-time constant integer expression. In the template, operands are
referenced as `{0}`, `{1}`, … in operand order; a placeholder may appear wherever an immediate,
displacement or branch target is allowed in the current mode. `sym(...)` in a branch is a
relocation against the item (AXS-BOOT-010); `sym(...)` as an immediate/displacement is the item's
address under the image layout. `const(expr)` is folded at compile time and range-checked for the
operand size in the current mode. A placeholder index with no matching operand is
`AX_ASM_BAD_PLACEHOLDER` (span = the placeholder); an unresolvable `sym` path is the normal name
resolution diagnostic at the path; a `const` value out of range for its operand is
`AX_ASM_CONST_OUT_OF_RANGE` (span = the placeholder). Register operands stay explicit, as in T534.
Example:

```axiom
pub fn load_gdt() {
    unsafe asm("lgdt [{0}]", sym(kernel.gdt_ptr))
}
```

`+` The example emits `lgdt` with a relocation against `kernel.gdt_ptr`; in a `bin` image the displacement is the item's final address.
`-` `unsafe asm("mov ax, {0}", const(0x1_0000))` in `.code16`: `AX_ASM_CONST_OUT_OF_RANGE` at `{0}`.
[ADR-0057 D4; SPEC-50]

### AXS-BOOT-010 — Internal relocation kinds and `AX_LINK_RELOC_UNREPRESENTABLE` (ADR-0057 D4)

ObjModel gains internal relocation kinds `Abs16`, `Abs32` (zero-extended), `Rel8` and `Rel16`,
beside the existing kinds, produced by `sym(...)` operands and label branches in `.code16`/
`.code32` modes. `--format bin` resolves all of them against the final layout (AXS-BOOT-011) and
range-checks each: a value that does not fit its kind is `AX_LINK_RELOC_OUT_OF_RANGE` naming the
symbol and the kind. The COFF writer rejects `Abs16` and `Rel16` with
`AX_LINK_RELOC_UNREPRESENTABLE` (COFF AMD64 has no 16-bit relocations; span = the `asm` statement
when known, otherwise the object symbol), and must never truncate them to 16 bits silently.
`Abs32`/`Rel8` in a COFF object are written only when a COFF AMD64 relocation of the same width and
meaning exists; otherwise they are also `AX_LINK_RELOC_UNREPRESENTABLE`.
`+` A `.code16` far jump to `sym(stage2)` linked with `--format bin` patches the 16-bit offset to `stage2`'s address.
`-` The same object written as COFF (`.obj` or PE link): `AX_LINK_RELOC_UNREPRESENTABLE`, no truncated bytes in any output.
[ADR-0057 D4]

## 4. Flat binaries

### AXS-BOOT-011 — `--format bin` layout (ADR-0057 D7, as implemented by T528/T528a)

This rule records what T528/T528a implemented (`linker_emit_raw_binary_image` in
`compiler/link/linker.ax`) and what follow-up tasks must preserve:

1. The image is headerless. Pinned sections (from `@at`/`@addr` placement, SPEC-55) sit at their
   pinned VMAs; overlapping pinned sections, and overlays falling inside a pinned section, are
   `AX_LINK_AT_OVERLAP`.
2. The file starts at `A_min`, the lowest pinned VMA among non-empty pinned sections (file offset
   `0` is VMA `A_min`); with no pinned section the file starts at VMA `0` (see point 5 for
   `--image-base`). Gaps between sections are filled with `0x00`. A pure-`.bss` section occupies
   its span as `0x00` bytes in the file.
3. Unpinned sections are placed after the pinned range, never in holes between pinned sections:
   placement starts at `A_max`, the end of the highest pinned section (or `0` with no pins), and
   each unpinned section, in linker section order, is placed at the next 16-byte boundary at or
   after the running cursor; the cursor then advances past that section. Section alignment beyond
   16 bytes is not honoured for unpinned sections in a `bin` image.
4. Relocations are resolved with `A_min` (or `0`) as the image base, so pinned and absolute VMAs
   keep their exact addresses. A total span over 256 MiB is `AX_LINK_IMAGE_TOO_LARGE`; a pinned
   VMA whose end would overflow is `AX_LINK_AT_UNPLACEABLE`.
5. `--image-base` (new in this epic, not in T528/T528a): with no pinned sections, `--image-base B`
   makes the first unpinned section start at `B` (16-byte aligned) and relocations use `B` as the
   base, while the file still starts at that first section. With pinned sections, `--image-base`
   must equal `A_min`; any other value is `AX_LINK_CODE_MODEL_RANGE` (AXS-BOOT-021) naming both
   addresses, because the file start is already fixed by the pins. Follow-up tasks must implement
   this point; T528/T528a silently had no `--image-base` for `bin` at all, which is the one
   recorded difference from D7's letter.
6. `--format bin` is accepted only for executable builds under `freestanding`/`kernel` profiles
   (T528a); other uses are `AX_DRIVER_FORMAT_UNSUPPORTED`.
`+` Pins at `0x7C00` (16 bytes) and `0x7DFE` (2 bytes) plus one unpinned `.text`: file starts at `0x7C00`, `.text` starts at file offset `0x200` (VMA `0x7E00`, the first 16-byte boundary at or after `A_max = 0x7E00`), gap bytes are `0x00`.
`-` An unpinned section that would fit in a hole between two pins is still placed after `A_max`; a test expecting hole-filling fails against this rule.
[ADR-0057 D7; T528 report; T528a report; SPEC-55]

### AXS-BOOT-012 — Boot sector shape (ADR-0057 D7)

The compiler has no MBR knowledge. A boot sector is an ordinary `bin` image whose lowest pinned
VMA is `0x7C00`; the `0x55AA` signature is source, not compiler output:

```axiom
@at(0x7DFE) @used
static BOOT_SIGNATURE: [2]u8 = [0x55, 0xAA]
```

With the entry stub pinned at `0x7C00` and no unpinned section extending past `0x7E00`, the file
is exactly 512 bytes and its last two bytes are `55 AA`. Nothing in core knows the number 512,
the address `0x7C00`, or the signature.
`+` Build the boot-sector test program with `--format bin`: file size `512`, bytes `[510] = 0x55`, `[511] = 0xAA`.
`-` Removing `@used` so the signature is section-GC'd must not be compensated by the compiler inventing a signature; the size/signature test then fails, as it should.
[ADR-0057 D7; SPEC-55 AXS-ADR-001]

## 5. Kernel code model, SIMD, interrupts

### AXS-BOOT-013 — `--code-model kernel`, `--image-base`, kernel PE fields (ADR-0057 D8, D9)

`--code-model kernel` is accepted only for `x86_64-none`. On `x86_64-uefi` it is rejected with
`AX_DRIVER_INVALID_CODE_MODEL` (exit 2, span = the flag value, or the manifest `code_model`
value when set there; message per AXS-BOOT-021 case 2), because firmware images are position
independent at any address. An explicit `--code-model small` is accepted on both `x86_64-none`
and `x86_64-uefi` and selects the default small model on each; it is never an error on either
target. An unknown value on either target is AXS-BOOT-021 case 1. It requires every image VMA to lie in
`[0xFFFF_FFFF_8000_0000, 2^64)` — the top 2 GiB. Code stays RIP-relative; absolute 32-bit
references are sign-extended, so an `ADDR32`-style reference against a kernel-model symbol is
legal and denotes the sign-extended address. `--image-base` fixes the base; the default base for
`--code-model kernel` is `0xFFFF_FFFF_8000_0000`. Any section, pinned VMA or symbol placed
outside the range, and any `--image-base` outside it, is `AX_LINK_CODE_MODEL_RANGE` naming the
offending address and the allowed range (span = the `@at` attribute or flag value when known).
A kernel PE image (`--format pe`) uses `Subsystem = 1` (`IMAGE_SUBSYSTEM_NATIVE`), has no import
directory, keeps a non-zero `.reloc` directory, `Machine = 0x8664`, `Magic = 0x20B`, and
`ImageBase` equal to the chosen base. This PE higher-half image, loaded by an Axiom UEFI loader
example, is the primary kernel path (D9); ELF/Multiboot2/Limine are later optional libraries.
`+` `--target x86_64-none --profile kernel --code-model kernel` with no `--image-base`: `ImageBase = 0xFFFF_FFFF_8000_0000`, `Subsystem = 1`, entry RVA inside the image; `--target x86_64-uefi --code-model small`: exit 0, `<stem>.efi` written.
`-` The same kernel build with `@at(0x100000)` on a static: `AX_LINK_CODE_MODEL_RANGE` naming `0x100000`; `--target x86_64-uefi --code-model kernel`: exit 2, `AX_DRIVER_INVALID_CODE_MODEL` with the case-2 message naming `x86_64-uefi`.
[ADR-0057 D8, D9; SPEC-55]

### AXS-BOOT-014 — No-SIMD kernel default and `AX_TARGET_FLOAT_DISABLED` (ADR-0057 D8; SPEC-44)

`--profile kernel` defaults to the feature set with `sse` removed (`--target-feature=-sse`
semantics, SPEC-44 hierarchy: removing `sse` removes every dependent feature). The compiler then
emits no XMM/YMM/ZMM instruction anywhere in the image: aggregate copy and zeroing lower to GPR
moves or `rep movsb`/`rep stosb`, and no function uses a vector register for spilling or argument
passing. `f32`/`f64` arithmetic (including `f16`/`bf16` arithmetic and float-to-int/int-to-float
conversions) in such a build is rejected with `AX_TARGET_FLOAT_DISABLED` (span = the arithmetic
expression); merely naming a float type in a struct field or pointer is allowed. There is no
soft-float lowering in this epic. `--target-feature=+sse2` (or `+sse`) explicitly re-enables SIMD
in a kernel build, restoring float arithmetic and the AXS-BOOT-015 warning. The default applies to
`--profile kernel` on any x86-64 target except an explicit-profile `x86_64-uefi` build still
defaults to no-SIMD only when `--profile kernel` was given (AXS-BOOT-001).
`+` A kernel-profile program copying a 64-byte struct: disassembly contains no `xmm` register; the copy is GPR/`rep movsb`.
`-` `let x = 1.5f64 + 2.5f64` under `--profile kernel` with no feature flag: `AX_TARGET_FLOAT_DISABLED` at the `+` expression.
[ADR-0057 D8; SPEC-44 AXS-CPU-002, AXS-CPU-003]

### AXS-BOOT-015 — `@save_simd` and `AX_FRE_INTERRUPT_SIMD_UNSAVED` (ADR-0057 D8; SPEC-52 AXS-FRE-015)

`@save_simd` may annotate an `extern "interrupt"` function (SPEC-52 AXS-FRE-015); on any other
item it is `AX_TARGET_INVALID_ATTRIBUTE` (span = the attribute). The handler prologue saves the
full SSE state with `FXSAVE64` into a 16-byte-aligned 512-byte area in its frame, before any
instruction that could touch XMM state, and the epilogue restores it with `FXRSTOR64` before
`IRETQ`; the GPR preservation of AXS-FRE-015 is unchanged. In an image where SIMD is enabled
(AXS-BOOT-014 re-enabled, or a non-kernel profile), an `extern "interrupt"` handler without
`@save_simd` that is reachable in the image gets the warning `AX_FRE_INTERRUPT_SIMD_UNSAVED`
(span = the handler name); the warning is not an error and does not change the exit code. With
SIMD disabled there is no warning, with or without `@save_simd` (the attribute is then a no-op
that still assembles). Example:

```axiom
@save_simd
extern "interrupt" fn timer_isr(frame: view<InterruptFrame>) {
}
```

`+` Build the example with `--profile kernel --target-feature=+sse2`: prologue contains `fxsave64` to a 16-byte-aligned slot, epilogue `fxrstor64` then `iretq`, no warning.
`-` The same handler without `@save_simd` under `+sse2`: build succeeds with exactly one `AX_FRE_INTERRUPT_SIMD_UNSAVED` warning at `timer_isr`.
[ADR-0057 D8; SPEC-52 AXS-FRE-015, AXS-FRE-016]

### AXS-BOOT-016 — Red-zone rule (ADR-0057 D8)

The Win64 ABI has no red zone, and `x86_64-none`/`x86_64-uefi` use Win64 in this epic, so no
code in this epic may rely on memory below `rsp`. Rule for later SysV/ELF kernels (T066 line):
under `--profile kernel`, the SysV lowering never uses memory below `rsp` (no red-zone leaf
frames), because an interrupt or exception can overwrite it. A test for that later line checks
that a leaf kernel function stores nothing at `[rsp-8]` or below.
`+` A leaf function in a kernel build keeps locals at `[rsp]` and above only.
`-` A SysV kernel leaf using `[rsp-16]` as a local slot fails the red-zone test even if it runs under QEMU by luck.
[ADR-0057 D8]

## 6. QEMU harness contract

### AXS-BOOT-017 — axtest `boot` kind, directives, exit-code mapping (ADR-0057 D11)

`tools/qemu_boot.py` runs QEMU (`qemu-system-x86_64`, via `wsl.exe -e` on Windows hosts) with
`-machine q35 -m 256M -display none -no-reboot -serial file:<serial.log> -debugcon
file:<debugcon.log> -global isa-debugcon.iobase=0xe9 -device
isa-debug-exit,iobase=0xf4,iosize=0x04`, TCG by default (`--kvm` opt-in), timeout default 60 s.
Windows paths are converted with `wslpath`. The guest writes a value `v` to port `0xF4`; QEMU
exits with status `(v << 1) | 1`; the harness maps that back to `v` and reports `v` as the boot
exit value. A timeout, a QEMU startup failure, or an exit status that is not of the form
`(v << 1) | 1` is a test failure, never a pass and never `REQUIRES-MISSING`.

The axtest kind is declared in the test source header:

```text
// test: boot
// boot: uefi
// boot-args: --profile kernel --code-model kernel
// debugcon: AXU16 0058 0069
// serial: Xin
// boot-exit: 0
// requires: qemu-system-x86_64 ovmf
```

Directives: `// test: boot` selects the kind; `// boot: uefi|bios` selects firmware (UEFI: OVMF
pflash + ESP, AXS-BOOT-018; BIOS: SeaBIOS with `-drive format=raw,file=<image>`); `// boot-args:`
adds compiler flags for building the test program (`uefi` implies `--target x86_64-uefi`, `bios`
implies `--target x86_64-none --format bin`, unless `boot-args` overrides the target/format);
`// debugcon:` and `// serial:` each name a byte string that must appear verbatim in the
respective log (repeatable; every occurrence must match, in order); `// boot-exit: <v>` is the
required mapped exit value; `// requires:` lists host tools. A missing required tool makes the
test `REQUIRES-MISSING` and the gate BLOCKED (R9) — it is never skipped as PASS and never counted
as a failure of the code under test.
`+` A UEFI boot test writing `0` to port `0xF4`: QEMU exits `1`, harness reports boot exit `0`, test passes when the log directives also match.
`-` The same test on a host without `qemu-system-x86_64`: result `REQUIRES-MISSING`, gate BLOCKED, not PASS.
[ADR-0057 D11; ROADMAP R9]

### AXS-BOOT-018 — ESP layout and extra ESP files (ADR-0057 D11)

For `// boot: uefi` the harness builds an ESP directory served by QEMU vvfat
(`-drive format=raw,file=fat:rw:<dir>`; no mtools/mkfs.fat needed), with OVMF code as read-only
pflash (`/usr/share/OVMF/OVMF_CODE_4M.fd`) and a per-run copy of `OVMF_VARS_4M.fd`. The built
`.efi` is placed at `EFI/BOOT/BOOTX64.EFI` inside the ESP. Extra files are declared with
repeatable directives:

```text
// boot-esp: kernel.pe = EFI/AXIOM/KERNEL.PE
// boot-esp: data/hello.txt = EFI/AXIOM/HELLO.TXT
```

The left side is a path relative to the test file's directory (a build product of a `boot-args`
step or a checked-in fixture); the right side is the destination path inside the ESP, using `/`
separators. Destinations must be relative, must not contain `..`, and must not collide with
`EFI/BOOT/BOOTX64.EFI` or with each other (case-insensitive, FAT semantics); a violation is a
harness error reported as a test failure with the offending directive quoted. Parent directories
of a destination are created. The ESP directory is fresh per run; nothing persists between runs
except the per-run `OVMF_VARS` copy, which is also fresh.
`+` The two directives above produce an ESP containing `EFI/BOOT/BOOTX64.EFI`, `EFI/AXIOM/KERNEL.PE` and `EFI/AXIOM/HELLO.TXT`, and the loader opens the kernel by that path.
`-` `// boot-esp: x = ../ESCAPE.TXT`: harness error, QEMU is not started.
[ADR-0057 D11]

### AXS-BOOT-019 — "Xin chào thế giới" probe: ConOut, serial bytes, debugcon dump (ADR-0057 D11)

The end-to-end UTF probe uses the exact string `Xin chào thế giới` (NFC; code points
`0058 0069 006E 0020 0063 0068 00E0 006F 0020 0074 0068 1EBF 0020 0067 0069 1EDB 0069`) followed
by CRLF. Three channels are checked:

1. **debugcon UTF-8 (byte-exact).** The program writes the UTF-8 bytes to port `0xE9`. Expected
   byte sequence: `58 69 6E 20 63 68 C3 A0 6F 20 74 68 E1 BA BF 20 67 69 E1 BB 9B 69 0D 0A`.
2. **debugcon UTF-16 hex dump (exact format).** The UTF-16 code units passed to
   `ConOut.OutputString`, including the CRLF and the terminating NUL, are dumped to debugcon as
   one ASCII line: the literal prefix `AXU16`, then each code unit as a space followed by exactly
   four lowercase hex digits, then a single `\n`. For the probe string the exact line is:
   `AXU16 0058 0069 006e 0020 0063 0068 00e0 006f 0020 0074 0068 1ebf 0020 0067 0069 1edb 0069 000d 000a 0000`
   followed by `\n`.
3. **ConOut → serial rendering.** The `ConOut.OutputString` call must return `EFI_SUCCESS`, an
   ASCII sentinel written through ConOut must appear on serial, and the probe string rendered by
   firmware must appear on serial as the byte sequence in point 1. Derivation: OVMF's serial
   console terminal type is VT_UTF8 in OVMF 2025.11 — edk2 commit `cf6a0a52b0`
   ("OvmfPkg/PlatformBootManagerLib: use utf8 for the serial console", in edk2-stable202305 and
   later) replaced the historical PC_ANSI default, and TerminalDxe in VT_UTF8 mode encodes each
   CHAR16 as UTF-8 (`UnicodeToUtf8`). So the expected serial bytes are exactly the UTF-8 bytes
   above. If a future OVMF changes the default terminal type again, this rule is revisited
   (ADR-0057 Revisit) and the expected bytes change here, not in the test.
`+` The UEFI probe test passes only when all three channels match byte-for-byte and `OutputString` returned `EFI_SUCCESS`.
`-` A build that passes a UTF-8 byte string where CHAR16 units are expected produces a different `AXU16` line and fails, even if the serial log looks plausible.
[ADR-0057 D11; owner UTF-8/UTF-16 probe rule]

## 7. Core vs optional boundary

### AXS-BOOT-020 — Core primitives vs `examples/os/` (ADR-0057 D2, D9, D10)

Core (compiler, language, `std.core`) provides only the generic primitives of this spec plus the
existing freestanding surface (SPEC-52: `@entry`, `@naked`, `@section`, `@used`, `@no_mangle`,
`@panic_handler`, `@global_allocator`, `std.core`/`std.alloc` split; SPEC-55 `@at`; atomics;
volatile/MMIO). Everything OS-specific lives in `examples/os/` and is never part of `std` or the
std manifests: `examples/os/uefi/` (UEFI bindings — system table, boot services,
`SimpleTextOutput`, GOP, `SimpleFileSystem`, memory map, `ExitBootServices` — and the kernel
loader), `examples/os/x86_64/` (privileged-instruction wrappers, port I/O, COM1 serial,
`SpinLock`, GDT/TSS, IDT/exception stubs, paging, frame allocator, PIC/PIT/LAPIC, context switch,
user-mode entry, `syscall`/`sysretq`), and `examples/os/axkern/` (demo kernel; tests in
`tests/examples/os/`). The examples may assume: the primitives of this spec, `std.core`, an
`@global_allocator` they register themselves, and the loader→kernel hand-off of D9 (boot-info
pointer in `rcx`, Win64). They may not assume: any UEFI type or constant in core, a spinlock in
`std`, a Multiboot2/Limine header in core, or a gate depending on them — no gate (T313, T316,
T323) depends on any E16.14 task. The one end-to-end proof is: UEFI loader → higher-half kernel →
syscall prints `Xin chào thế giới` on serial → fixed boot exit value (AXS-BOOT-017).
`+` `examples/os/axkern` builds using only core primitives plus `examples/os/uefi` and `examples/os/x86_64`; removing `examples/os/` breaks no core test.
`-` Adding a `std.boot.uefi` module or a UEFI struct layout to `std.core` violates this rule even if tests pass.
[ADR-0057 D2, D9, D10; REQ-OWNER-011]

## 8. Diagnostics

### AXS-BOOT-021 — Diagnostic codes, messages, spans (ADR-0057 Consequences)

Every diagnostic introduced by this spec has a stable code, a message naming the offending value,
and a span. Exit codes follow the existing convention: driver/CLI errors exit `2`, compile and
link errors exit `1`, warnings do not change the exit code.

| Code | Severity | Message (template) | Span |
|---|---|---|---|
| `AX_LINK_RELOC_UNREPRESENTABLE` | error | `relocation kind <kind> against <symbol> cannot be represented in a COFF AMD64 object` | the `asm` statement, else the object symbol |
| `AX_LINK_CODE_MODEL_RANGE` | error | `address <addr> is outside the kernel code-model range [0xffff_ffff_8000_0000, 2^64)` (for `bin`: `image base <base> does not equal the lowest pinned address <a_min>`) | `@at` attribute or flag value |
| `AX_TARGET_FLOAT_DISABLED` | error | `floating-point arithmetic is disabled in this build (no SIMD); re-enable with --target-feature=+sse2` | the arithmetic expression |
| `AX_FRE_INTERRUPT_SIMD_UNSAVED` | warning | `interrupt handler <name> does not save SIMD state; add @save_simd` | the handler name |
| `AX_ASM_UNKNOWN_MNEMONIC` | error | `unknown asm mnemonic <name>` | the mnemonic |
| `AX_ASM_UNKNOWN_DIRECTIVE` | error | `unknown asm directive <name>` | the directive |
| `AX_ASM_MODE_REQUIRES_NAKED` | error | `<directive> is only allowed in a @naked function` | the directive |
| `AX_ASM_UNDEFINED_LABEL` | error | `undefined asm label <name>` | the reference |
| `AX_ASM_DUPLICATE_LABEL` | error | `duplicate asm label <name>` (note at first definition) | second definition |
| `AX_ASM_INVALID_OPERAND` | error | `operand <text> is not valid for <mnemonic> in <mode> mode` | the operand |
| `AX_ASM_BAD_PLACEHOLDER` | error | `asm placeholder {<n>} has no matching operand` | the placeholder |
| `AX_ASM_CONST_OUT_OF_RANGE` | error | `const value <value> does not fit the <size>-bit operand` | the placeholder |
| `AX_DRIVER_INVALID_CODE_MODEL` | error (exit 2) | case 1, unknown value: `invalid code model <value>; expected small or kernel`; case 2, `kernel` on a target that does not accept it: `code model kernel is not supported for target <target>; expected small` | the flag value, or the manifest `code_model` value when set there |
| `AX_DRIVER_INVALID_IMAGE_BASE` | error (exit 2) | `invalid image base <value>; expected an unsigned 64-bit address` | the flag value |

Reused existing codes keep their SPEC-50/52/88/89 meanings, with one stated extension:
`AX_DRIVER_FORMAT_UNSUPPORTED`, `AX_DRIVER_INVALID_ARTIFACT_KIND`, `AX_FFI_UNKNOWN_ABI` (unknown
or target-unsupported ABI string, SPEC-50 — this is the code for `extern "efiapi"` off the UEFI
targets, AXS-BOOT-005), `AX_TARGET_INVALID_ATTRIBUTE`, `AX_LINK_AT_OVERLAP`,
`AX_LINK_AT_UNPLACEABLE`, `AX_LINK_IMAGE_TOO_LARGE`, `AX_LINK_RELOC_OUT_OF_RANGE`.
`AX_DRIVER_INVALID_PROFILE` is extended by this spec: besides an unknown profile name
(SPEC-52 AXS-FRE-002) it also covers a known profile incompatible with the target
(`hosted`/`system` on `x86_64-uefi`, AXS-BOOT-001), exit 2, span = the `--profile` value (or the
manifest `profile` value when set there), message naming the profile and the target; SPEC-52
AXS-FRE-002 and AXS-FRE-050 state the same extension. Registering the new codes and this
extension in `spec/diagnostics.md` is the implementing task's job (that file is outside
T699a's paths).
`+` Each row is exercised by the negative sketch of its rule, checking code, message value and span.
`-` Emitting any of these conditions under a generic code (or as a panic/ICE) fails the rule.
[ADR-0057 Consequences]

## 9. Out of scope

Compiler code, tests and `examples/os/` code (T699b–T699k); subsystems 11/12; an i386 backend;
soft-float; ELF/Multiboot2/Limine kernel paths; SMP AP startup; a framebuffer console. Each is
recorded in ADR-0057 (D4, D6, D8–D10, Revisit) and needs its own decision to enter scope.
