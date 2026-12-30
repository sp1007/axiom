# T699a Report — E16.14 Boot & OS-kernel capability primitives specification (SPEC-92)

## Summary
Wrote `spec/SPEC-92-boot-kernel-capability.md` (541 lines, `## Tóm tắt`, rules `AXS-BOOT-001`..`021`,
each with sources and one positive + one negative test sketch) turning ADR-0057 D3–D11 into a
testable spec, with a D→rule map in §0. Amended SPEC-52 (`@save_simd` in AXS-FRE-015, `x86_64-uefi`
note in AXS-FRE-010), SPEC-88 (AXS-XCMP-028 cross-reference) and SPEC-89 (UEFI/bare-metal rows),
and added SPEC-92 plus the `AXS-BOOT-NNN` prefix to `spec/INDEX.md`.

Key derivations recorded in the spec:
- `--format bin` layout (AXS-BOOT-011) is stated exactly as T528/T528a implemented it
  (`linker_emit_raw_binary_image`): file starts at lowest pinned VMA, unpinned sections after the
  pinned range at 16-byte boundaries in linker order (never hole-filled), `0x00` gaps, 256 MiB cap.
  The one difference from ADR-0057 D7's letter: T528/T528a had no `--image-base` for `bin`;
  AXS-BOOT-011 point 5 defines it (base for unpinned-only images; must equal lowest pin otherwise)
  as work for follow-up tasks.
- ConOut serial bytes (AXS-BOOT-019): OVMF 2025.11's serial terminal is VT_UTF8 (edk2 commit
  `cf6a0a52b0`, in edk2-stable202305+, replaced the PC_ANSI default), so TerminalDxe renders
  `Xin chào thế giới\r\n` as its UTF-8 bytes `58 69 6E 20 63 68 C3 A0 6F 20 74 68 E1 BA BF 20 67
  69 E1 BB 9B 69 0D 0A`. The debugcon UTF-16 hex dump format is pinned exactly (`AXU16` + space +
  4 lowercase hex digits per unit incl. CRLF and NUL, one `\n`).
- Diagnostics (AXS-BOOT-021): the four ADR-0057 codes plus asm/driver codes, each with message
  template, span and exit-code convention. Registering them in `spec/diagnostics.md` is left to
  the implementing tasks (outside this task's paths).
- New spellings decided here within ADR-0057's frame: `// boot-args:` and `// boot-esp: <src> =
  <dst>` axtest directives (AXS-BOOT-017/018), `--format pe` as synonym spelling on `x86_64-uefi`
  still writing `<stem>.efi` (AXS-BOOT-001).

## Verification
- Scripted check of SPEC-92: 21 rules, each exactly one `+` and one `-` sketch; D3–D11 all mapped;
  zero occurrences of `::`, `:=` or the word `var` in the file; `## Tóm tắt` present.
- UTF-8/UTF-16 byte sequences computed with python3 from the NFC string and cross-checked.
- `python3 .claude/skills/axiom-tasks/scripts/harness_check.py`: only the pre-existing environment
  problem `core.hooksPath is '/dev/null'` (plus the optional guard-hook warning); no spec problem.
- `git diff --stat` on the four amended files: INDEX +2, SPEC-52 +2, SPEC-88 1 line, SPEC-89 2 lines.
  `spec/diagnostics.md` was already dirty from another task (T655) and was not touched.

## Not verified / limits
- No compiler code or tests exist yet for these rules (by design; T699b–T699k). The `.efi` header
  table, asm encodings and QEMU behaviour are specified, not executed.
- The VT_UTF8 derivation rests on the edk2 commit being in OVMF 2025.11; it was not observed by
  booting OVMF here (no QEMU run in this spec task). ADR-0057's Revisit note covers re-checking at
  T699f.
- Example `unsafe asm(...)` operand syntax (`sym(...)`/`const(...)` as extra arguments) follows the
  T534 operand position; exact grammar is for the implementing task to confirm against SPEC-50.

## Fix round 1 (QA FAIL round=0: F1, F2, F3)
- F1: `AX_FFI_UNSUPPORTED_ABI` (nonexistent) replaced by the canonical `AX_FFI_UNKNOWN_ABI`
  (SPEC-50, unknown or target-unsupported ABI string) in AXS-BOOT-005 (rule text and negative
  sketch) and AXS-BOOT-021's reused-codes paragraph. `AX_DRIVER_INVALID_PROFILE` is now stated
  as an explicit extension — known profile incompatible with the target, in addition to unknown
  profile names — in AXS-BOOT-001, AXS-BOOT-021 (exit 2, span, message naming profile and
  target) and SPEC-52 AXS-FRE-002 / AXS-FRE-050. Registering the extension in
  `spec/diagnostics.md` remains the implementing task's job (outside paths, dirty from T655).
- F2: `--format pe` on `x86_64-none` now pins the default output name `<stem>.pe` (never
  `<stem>.elf` or extensionless; `<stem>.bin` for `--format bin`; `-o` overrides) in
  AXS-BOOT-002 including its positive sketch, and SPEC-89's bare-metal row states the same for
  `x86_64-none` while other `<arch>-none` targets keep `<stem>.elf`. Consistent with the
  `boot-esp: kernel.pe` example in AXS-BOOT-018.
- F3: `AX_DRIVER_INVALID_CODE_MODEL` split into case 1 (unknown value: `invalid code model
  <value>; expected small or kernel`) and case 2 (`kernel` on a target that does not accept it:
  `code model kernel is not supported for target <target>; expected small`), span = flag value
  or manifest `code_model` value, in AXS-BOOT-021; AXS-BOOT-013 rewritten to match and now pins
  explicit `--code-model small` as accepted on both `x86_64-none` and `x86_64-uefi`, with both
  cases in its `+`/`-` sketches.
- Re-verified after the fix: zero `AX_FFI_UNSUPPORTED_ABI` in SPEC-92/52/89, 21 rules each with
  one `+` and one `-` sketch, zero `::` / `:=` / word `var` in SPEC-92; `harness_check.py` still
  shows only the pre-existing `core.hooksPath is '/dev/null'` environment problem.

## Files changed
- spec/SPEC-92-boot-kernel-capability.md (new)
- spec/SPEC-52-freestanding-runtime-composition.md
- spec/SPEC-88-cross-compilation-platform-layer.md
- spec/SPEC-89-artifact-library-matrix.md
- spec/INDEX.md
- _workspaces/reports/T699a-report.md (this report)

STATUS: COMPLETE round=1
