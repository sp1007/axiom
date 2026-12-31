---
id: T699a
title: E16.14 — Boot & OS-kernel capability primitives specification (SPEC-92)
phase: P16-targets-platforms
owner: axiom-architect
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T313, T513, T528, T528a, T534]
priority: 140
status: done
attempts: 1
paths: [spec/SPEC-92-boot-kernel-capability.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/SPEC-88-cross-compilation-platform-layer.md, spec/SPEC-89-artifact-library-matrix.md, spec/INDEX.md]
spec: [spec/decisions/ADR-0057-boot-kernel-capability-primitives.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/SPEC-55-fixed-address-declarations.md, spec/SPEC-88-cross-compilation-platform-layer.md, spec/SPEC-89-artifact-library-matrix.md, spec/SPEC-44-cpu-features-multiversioning.md, spec/SPEC-50-unsafe-ub-ffi.md, 0097, 0220, 0143]
covers: [REQ-OWNER-011]
started: 2026-12-30 19:58:53
finished: 2026-12-30 20:38:03
---
# T699a — E16.14 — Boot & OS-kernel capability primitives specification (SPEC-92)

## Goal
Turn ADR-0057 into a canonical, testable spec `spec/SPEC-92-boot-kernel-capability.md` with rule ids
`AXS-BOOT-NNN`. Every later E16.14 task (T699b–T699k) implements against it.

## Scope
- `## Tóm tắt` (Vietnamese) and the rules, each with an id, sources and at least one example in
  canonical syntax (`=` and `.` only):
  - targets `x86_64-uefi` / `x86_64-none`: implied profile, formats (`efi`, `pe`, `bin`), ABI,
    `@cfg` keys, `axiom.toml` spelling (ADR-0057 D3);
  - `.efi` image contents (ADR-0057 D6), with the exact PE header fields an `objdump -p` test checks;
    `extern "efiapi"`;
  - `unsafe asm` extensions: the instruction list (D5); local labels; `.code16`/`.code32`/`.code64`
    semantics and the `@naked` rule; `sym(path)`/`const(expr)` operands and `{N}` placeholders;
    internal relocation kinds and `AX_LINK_RELOC_UNREPRESENTABLE` (D4);
  - `--format bin` layout for boot images (D7). State precisely how unpinned sections are placed
    relative to pinned ones and to `--image-base`, consistent with what T528 implemented: read T528's
    report and code first. If T528 differs from D7, record the difference and the rule the follow-up
    tasks must implement.
  - `--code-model kernel`, `--image-base`, kernel PE fields, `AX_LINK_CODE_MODEL_RANGE`; the
    no-SIMD kernel default and `AX_TARGET_FLOAT_DISABLED`; `@save_simd` and
    `AX_FRE_INTERRUPT_SIMD_UNSAVED`; the SysV red-zone rule for later kernels (D8);
  - the QEMU harness contract: the axtest `boot` kind and its directives, the exit-code mapping, the
    `REQUIRES-MISSING` → BLOCKED rule, and the ESP layout including extra ESP files (D11);
  - the expected serial bytes of the ConOut rendering of `Xin chào thế giới` under OVMF 2025.11's
    default terminal type, derived from edk2 TerminalDxe's documented behaviour, plus the exact
    UTF-16 hex dump format written to debugcon (D11);
  - the boundary between core and `examples/os/` (D2, D10): what the optional examples may assume.
- Amend SPEC-52 (`@save_simd` in AXS-FRE-015, an `x86_64-uefi` note in AXS-FRE-010), SPEC-88 and
  SPEC-89 (cross-references to SPEC-92), and add SPEC-92 to `spec/INDEX.md`.

## Acceptance
- [ ] `spec/SPEC-92-boot-kernel-capability.md` exists with `## Tóm tắt`. Every ADR-0057 decision D3–D11
      maps to at least one `AXS-BOOT-NNN` rule, and each rule has a positive and a negative test
      sketch (input, expected output or diagnostic).
- [ ] The diagnostics listed in ADR-0057 "Consequences" are specified with code, message and span.
- [ ] SPEC-52/88/89 cross-references and `spec/INDEX.md` are updated; there are no `::`, `:=` or `var`
      in examples.
- [ ] Report `_workspaces/reports/T699a-report.md` with exact `## Files changed`.

## Out of scope
- Compiler code, tests, `examples/os/` code. Editing `docs/`.

## Notes
- Phase P16 (`P16-targets-platforms`), epic E16.14 (ADR-0057). No gate depends on this task (D2).
- REQ-OWNER-011 is a capability requirement: core gets only generic primitives.

## Log
- 2026-12-08 created by architect (plan-bootloader, ADR-0057)
- 2026-12-22 depends += T528a: read its report and code together with T528 for D7 (architect, unblock-T528; ADR-0065)
- 2026-12-30 19:58:53 started (attempt 1) T699a-impl
- 2026-12-30 20:38:03 accepted by QA -> done
