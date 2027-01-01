# T678 — E16.7 RISC-V 64 (RV64GC) TargetDesc, LP64D psABI lowering & flagless instruction selection

## Summary

Implemented the RISC-V LP64D calling convention in `compiler/abi/riscv64`
and flagless RV64GC instruction selection, frame lowering and atomic
planning in `compiler/target/riscv64/isel`, against SPEC-87
AXS-RV64-005..032. The `riscv64-linux` TargetDesc, register file,
feature bits and the declarative LP64D row already existed in
`compiler/target/desc` and `compiler/abi/table`; this task adds the
classification and selection layers on top of them. Binary encoding,
ELF64 `EM_RISCV` linking and `std.sys.linux_riscv64` remain T679, so
forms the IsaTable does not yet carry are deterministic plans with an
explicit plan kind (`RV_SEL_NO_OPCODE`), never a substitute opcode.

## Design

- `compiler/abi/riscv64/mod.ax`: a0..a7 / fa0..fa7 argument registers,
  hardware FP struct flattening (`{FP}`, `{FP,FP}`, `{INT,FP}`,
  `{FP,INT}`) with no partial split (falls back to the general
  composite rules), named FP scalar overflow into GPRs before the
  stack, composites up to 16 bytes in two GPRs with the split-a7 rule,
  larger composites by caller-copy reference, hidden sret pointer in
  a0 consuming it, i32/u32 sign-extension and f32 NaN-boxing helpers,
  variadic rules (no FPRs, f32 promoted to f64, even GPR pairs for
  16-byte-aligned values with a7 skipped to a 16-aligned stack slot,
  va_list is one 8-byte pointer), callee-saved s0..s11 + fs0..fs11.
  Illegal shapes (vector parameters, bad float widths, zero-sized
  scalars) are `ABI_BAD_PARAM`, never a guessed location.
- `compiler/target/riscv64/isel/mod.ax`: register views with
  x0/sp/gp/tp reserved and never allocated; flagless comparison plans
  (SLT/SLTU/XOR+SEQZ/SNEZ/XORI) and compare-branch fusion
  (BEQ/BNE/BLT/BGE/BLTU/BGEU with operand swap for `>`/`<=`);
  checked-overflow check kinds, division zero/MIN/-1 guards and shift
  amount guards; 32-bit word forms; constant materialization in at
  most 8 instructions (ADDI simm12, LUI+ADDIW with +0x800 compensation
  for signed 32-bit, scratch-based 64-bit form); `[rs1+simm12]`
  addressing with displacement split and indexed scale forms; frame
  plans (outgoing at `[sp+0]`, locals above, callee-saved slots above
  locals, s0 at `[sp+frame-16]`, ra at `[sp+frame-8]`, 16-byte SP
  alignment, zero red zone, probe when the frame exceeds 4096 bytes,
  pure-leaf elision, oversized requests rejected); RVWMO atomic plans
  carrying operation kind and acquire/release parts (AMO kinds, sub
  negated into AMOADD, sub-word/NAND masked LR/SC loop, CAS always
  LR/SC, fence pred/succ mapping, MMIO fences); FP NaN->0 cast steps
  and FMV.W.X/FMV.D.X forms; selection through the legalizer and
  IsaTable so an emitted opcode always exists for the enabled
  features. Unknown comparison/RMW/ordering kinds are rejected, never
  silently relaxed.
- Save-slot offsets in very large frames can exceed simm12; the T679
  encoder must materialize those addresses (the plan simulation checks
  region overlap, not displacement range).

## Verification

- Snapshot `build-snap-T678`: `build_axiomc.py --stage 3` OK,
  FIXED-POINT OK (sha256 9159b3301330f48b, 8519320 bytes). The new
  modules are standalone like the AArch64 ones (not yet imported by
  the driver), so the compiler binary is unchanged in size.
- Targeted: `axtest.py -j 2 mc/riscv64_isel` PASS (oracle runs the
  probe under interp, -O0 `--verify-each` and -O1 `--verify-each`
  with byte-identical output). Neighbouring `mc/aarch64_isel` and
  `mc/isa_table` also PASS.
- The probe simulates every frame plan step by step over
  locals/outgoing/callee-mask combinations: SP movement, probe
  placement, each save slot unique and clear of the outgoing and
  locals regions, ra/s0 top slots, epilogue restoring exactly the
  saved set and returning SP to entry. Immediate plans are replayed
  with hardware semantics for 14 values including simm12 edges,
  0x7FFFF800 and full 64-bit patterns. Emitted add/addi/slt/beq/div/
  fadd.d/amoadd.d/lr.d/sc.d/fence/jal sequences pass `verify_mc`;
  writing gp/tp/sp is rejected as reserved, AMO without +A and
  FADD.D without +D as missing feature.
- Smoke: `axtest.py -j 2 --smoke` TOTAL 56 PASS 51 FAIL 0 SKIP 5
  (windows-only skips are not PASS).
- `tools/archcheck.py`: 527 files scanned, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T678`: OK.

## Not verified / caveats

- No RISC-V hardware or QEMU run; no binary encoding or ELF linking
  (T679). Windows not run (Linux host only).
- Full taskgate is QA's step, not run here.
- No selfhost bundle was added under `tests/selfhost/abi` or
  `tests/selfhost/isel`: registering one needs edits to `.gitignore`
  and `tests/selfhost/generated-files.txt`, which are outside this
  task's paths. The `tests/mc/riscv64_isel` oracle covers the same
  modules the way `mc/aarch64_isel` does.
- Old tests changed: none. Golden/baseline/threshold changes: none.
  Windows-only list additions: none.

## Files changed

- compiler/abi/riscv64/mod.ax
- compiler/target/riscv64/isel/mod.ax
- tests/mc/riscv64_isel/riscv64_isel.test
- tests/mc/riscv64_isel/riscv64_isel_oracle.py
- tests/mc/riscv64_isel/riscv64_isel_probe.ax.in

STATUS: COMPLETE round=0
