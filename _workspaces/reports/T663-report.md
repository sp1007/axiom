# T663 report — AArch64 encoder, ELF64 relocations/veneers, std.sys.linux_aarch64

## Summary
Implemented the deterministic 32-bit AArch64 encoder
(`compiler/target/aarch64/encode`), ELF64 `EM_AARCH64` relocation
application + header/rela writers (`compiler/obj/elf_aarch64`),
veneer/PLT synthesis and image layout (`compiler/link/elf_aarch64`),
and the Linux AArch64 syscall backend (`std/sys/linux_aarch64`).
Every encoder/relocation validates fields and returns an explicit
error instead of truncating; unknown relocation types are rejected.

Encoder coverage: ADD/SUB/ADDS/SUBS imm+reg+extended, logical imm
(bitmask search) + reg, MOVZ/MOVN/MOVK, ADR/ADRP, SBFM/BFM/UBFM,
EXTR, B/BL, B.cond, CBZ/CBNZ, TBZ/TBNZ, branch relaxation count,
BR/BLR/RET, SVC/BRK/NOP, DMB/DSB/ISB/CLREX, MRS TPIDR_EL0,
ADC/SBC, CSEL family, CCMP reg/imm, MADD/MSUB/SMULL/UMULL/SMULH/
UMULH, SDIV/UDIV/shift-variable, RBIT/REV/CLZ, scalar FP
(FADD..FMINNM, FSQRT/FNEG/FABS/FRINTN/FCVT, FCMP, FCSEL, FMADD
family, FCVTZS/FCVTZU/SCVTF/UCVTF/FMOV), LDR/STR unsigned scaled,
unscaled/pre/post-index, register offset, LDP/STP/LDPSW,
LDXR/STXR/LDAXR/STLXR/LDAR/STLR/LDAPR, LSE CAS/CASP and RMW
(LDADD/LDCLR/LDEOR/LDSET/LDSMAX/LDSMIN/LDUMAX/LDUMIN/SWP with A/L
suffixes), NEON three-same integer/FP and DUP-from-GPR.

Relocations: ADR_PREL_LO21, ADR_PREL_PG_HI21, ADD/LDST8..128
ABS_LO12_NC, CALL26/JUMP26, ADR_GOT_PAGE, LD64_GOT_LO12_NC,
TLSIE GOTTPREL page/lo12, TLSLE TPREL hi12/lo12, plus data values
ABS64/ABS32/PREL32 and dynamic GLOB_DAT/JUMP_SLOT/RELATIVE/
TLS_TPREL. Veneer (ADRP X16 + ADD + BR X16) and PLT entry
(ADRP X16 + LDR X17 + ADD X16 + BR X17) are synthesized through
the encoder + relocation application; image layout is W^X with
64 KiB segment alignment from 0x400000 (static) or 0 (dynamic).

## T678a notes
- Frame SUB_SP imm12: handled in the encoder —
  `a64_enc_sp_adjust` splits amounts above 4095 into shifted-high +
  low encodings and errors above 0xFFFFFF (register materialization
  required); probe simulates the split and checks the total.
- `a64_div_guards` MIN%-1 guard and `a64_select` width/type gating
  live in `compiler/target/aarch64/isel`, outside this task's
  paths — not changed here; left for the isel owner. (SPEC-83
  AXS-A64-027 currently states MIN % -1 yields 0 without overflow;
  the T678a note says it must panic — spec/task reconciliation is
  outside paths.)

## Verification (Linux, -j2)
- Targeted `encode/aarch64` via axtest `--no-cache`: PASS 1/1,
  WEAK-NATIVE 0. Oracle bundles the real modules and runs the
  probe under `--interp`, `-O0 --verify-each`, `-O1 --verify-each`
  byte-identical: 165 reference instruction words (generated with
  clang `--target=aarch64-linux-gnu -march=armv8.1-a+lse`),
  negative cases, SP-adjust simulation, relocation boundaries,
  veneer/PLT target decode + region disjointness, layout overlap
  checks.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 534 files, 0 violations.
- `axiom0_parse_check --root build-snap-T663`: OK.

## Not verified / limits
- Driver wiring (`axiomc build --target aarch64-linux` emitting
  objects/executables/.so end-to-end) is outside `paths:`
  (compiler/driver, tests/selfhost/driver registration); modules
  are not yet imported by the driver, like T662/T678 plans.
- `std/sys/linux_aarch64/syscall.ax` uses AArch64 asm register
  names; the x86-64 host compiler rejects them in `check`, so it
  is unverified until the aarch64 target is wired. Syscall numbers
  are from SPEC-83 AXS-A64-044.
- No QEMU/hardware AArch64 execution; Windows leg is CI's call.
- Full taskgate is QA's gate.

## Files changed
- compiler/target/aarch64/encode/mod.ax
- compiler/obj/elf_aarch64/mod.ax
- compiler/link/elf_aarch64/mod.ax
- std/sys/linux_aarch64/syscall.ax
- tests/encode/aarch64/aarch64_encode.test
- tests/encode/aarch64/aarch64_encode_oracle.py
- tests/encode/aarch64/aarch64_encode_probe.ax.in
- _workspaces/reports/T663-report.md

STATUS: COMPLETE round=0
