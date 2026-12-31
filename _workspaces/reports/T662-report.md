# T662 — E16.3 AArch64 TargetDesc, AAPCS64 ABI lowering, STP/LDP frame layout & instruction selection

## Summary
New `compiler/abi/aapcs64` and `compiler/target/aarch64/isel` modules on
top of the existing declarative TargetDesc/RegisterFile (T654), IsaTable +
legalizer (T655) and `verify_mc` gate, with an oracle probe in
`tests/mc/aarch64_isel` that runs the real modules under `--interp`,
`-O0 --verify-each` and `-O1 --verify-each`.

`compiler/abi/aapcs64` (SPEC-83 AXS-A64-013..023): AAPCS64 parameter and
return classification through the CallConvDesc table engine with
AAPCS64-specific input validation — HFA/HVA shape (1..4 identical FP or
short-vector members), composite size classes (<=8 one GPR, <=16 GPR
pair, >16 caller-allocated copy by pointer), i128 even-register pairing,
fat-pointer pairs, zero-sized aggregates consuming nothing, indirect
result in X8 without consuming X0, callee-saved X19..X28 + low-64
D8..D15 predicates, reserved X18/SP/XZR, variadic f32->f64 promotion
and the 32-byte `va_list` layout with initial `__gr_offs`/`__vr_offs`.
Illegal shapes return `ABI_BAD_PARAM`, never a guessed location.

`compiler/target/aarch64/isel` (AXS-A64-004..011, 019..021, 024..037):
X/W and Q/D/S register views, condition codes and inversion, checked
overflow branch conditions (unsigned sub underflow is B.CC), MOVZ/MOVN/
MOVK immediate materialization plans (replay-tested), 12-bit shifted
add/sub immediates with sign flip, logical bitmask legality via the
IsaTable helper, ADRP page-delta range checking with `:lo12:` fold
legality, scaled/unscaled/pair offset legality, deterministic STP/LDP
frame plans (leaf elision, one-STP frames up to 504 bytes, save-area
first plus SUB SP and 4 KiB probes for larger frames, odd callee-saved
count via STR, reverse-order epilogue, 16-byte SP alignment by
construction), atomic form selection (plain / LDAR-STLR / LDAPR only
for acquire+rcpc / LL-SC / LSE), DMB barrier options, NEON lane
arrangements and 256/512-bit split counts, division guard masks
(zero and INT_MIN/-1, since SDIV/UDIV never trap), tail-call legality,
and `a64_select` over the legalizer + IsaTable. Emitted MachineInstr
sequences (add/cmp/b.cond/csel/ldr/str/movz/fadd/LL-SC/DMB/ret) are
verify_mc-shaped and probe-verified positive and negative (flags-less
b.cond and reserved-X18 writes rejected).

## Scope limits (not verified / not in this task)
- The IsaTable carries 18 AArch64 opcodes; STP/LDP, MOVK, NEON vector
  ops and LDAR/STLR have no opcode row yet, so those forms are returned
  as deterministic plans (`A64_SEL_NO_OPCODE` / frame steps / immediate
  steps), never as substitute opcodes. Adding the rows and the 32-bit
  encoder is T663; `compiler/target/isa` is outside this task's paths.
- The new modules are not yet wired into the driver pipeline (same
  state as `compiler.abi.table` after T654); the stage-3 self-build is
  byte-identical to the seed, so no `stage1_stubs.txt` retry with
  `--stage1-bundle full` occurred in the build log and the stubs file
  was not re-recorded.
- No AArch64 code was executed on AArch64 hardware or QEMU; selection
  and frame plans are verified as data plus verify_mc acceptance on
  x86_64 Linux. Windows legs were not run (6 windows-only skips in the
  targeted run are skips, not passes).
- MIR/HIR shapes were not changed, so `tests/conformance/p15` was not
  required by the shape-change rule.
- No old tests, goldens, baselines, thresholds or windows-only entries
  were changed. The new test is host-independent (no `// target:`).

## Verification (snapshot build-snap-T662, Linux, -j2)
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `22f7a205b74e7022...` (seed-identical; see scope limits).
- Targeted `axtest.py -j 2 --no-cache mc/aarch64_isel mc/isa_table
  selfhost/abi selfhost/isel`: TOTAL 17 PASS 11 FAIL 0 SKIP 6
  (windows-only), WEAK-NATIVE 0. The new oracle itself runs the probe
  under interp/O0/O1 with identical stdout.
- Smoke `axtest.py -j 2 --smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5,
  WEAK-NATIVE 1 (a pre-existing smoke pick, not in the targeted set).
- `tools/archcheck.py`: 521 files scanned, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T662`: OK.
- Full taskgate is left to QA per AGENTS.md impl/QA split.

## Files changed
- compiler/abi/aapcs64/mod.ax
- compiler/target/aarch64/isel/mod.ax
- tests/mc/aarch64_isel/aarch64_isel.test
- tests/mc/aarch64_isel/aarch64_isel_oracle.py
- tests/mc/aarch64_isel/aarch64_isel_probe.ax.in
- _workspaces/reports/T662-report.md

STATUS: COMPLETE round=0
