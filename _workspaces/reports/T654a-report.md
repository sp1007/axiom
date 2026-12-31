# T654a — ABI table: arguments that do not fit in registers

All six rows from the review were real bugs in `call_conv_classify`
(`compiler/abi/table/mod.ax`); none was already right. Each row was
compared with clang caller-side output first (prototyped callees, so no
default promotion): source `tests/run/target_desc/abi_clang_probe.c`,
commands and the decisive asm lines stored in
`tests/run/target_desc/abi_clang_oracle.txt`. The probe checks assert
the clang values; `target_desc_oracle.py` also verifies every
`expect <name>` row in the stored oracle is a check the probe runs.

Fixes:
1. AAPCS64 aggregate <= 8 bytes now takes X7, the only free register
   (register need is 1 or 2 by size, not always a pair).
2. A stacked AAPCS64 argument closes its register file (NGRN/NSRN = 8)
   for integer, aggregate, float/vector and HFA arguments; a 16-byte
   aligned integer/aggregate pair starts at an even register, except
   on Darwin.
3. RISC-V LP64D: a 16-byte value with one GPR left splits between a7
   and the stack (new `LOC_SPLIT`); float-member structs
   (`class0`/`class1` = `EIGHTBYTE_SSE`) travel in FPRs when every
   needed register is free (`{float,float}` fa0/fa1, `{double,long}`
   fa0/a0), else as integer bits in a GPR (one FPR left case).
4. SysV and AAPCS64: a 16-byte vector on the stack is 16-aligned and
   takes 16 bytes; SysV memory aggregates keep type alignment.
5. Win64 C ABI: a 16-byte vector is passed by reference (pointer in
   the position GPR or at the stack slot after shadow space); the
   return stays in XMM0 (clang `movaps (%rcx), %xmm0`), unchanged.
6. Darwin packs small stack arguments at natural alignment (int and
   float/HFA branches); non-Darwin AAPCS64 keeps 8-byte slots.

Verification (snapshot `build-snap-T654a`, Linux, python3, -j 2):
- Stage-3 build: `FIXED-POINT (O1) OK`
  sha256 `bcad73c06c8bf559a13d7d581b6745c653710c0043dfa80fc10d340ef0e75e45`.
- Targeted `run/target_desc`: TOTAL 1 PASS 1 FAIL 0, WEAK-NATIVE 0
  (interp + native-O0/O1 parity inside the oracle).
- Wider targeted `target_desc abi`: TOTAL 212 PASS 183 FAIL 4 SKIP 25
  windows-only, WEAK-NATIVE 0. The 4 FAIL are
  `mc/isel/cdriver_abi{,_edge,_qa,_qa2}.test` — missing C-driver
  binaries in the snapshot, pre-existing and unrelated (also seen in
  T655z); not in this task's paths.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only, WEAK-NATIVE 0.
- archcheck: 519 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T654a`: OK.
- `taskctl changes T654a`: OK (see Files changed).

Not verified: full taskgate (QA stage), native Windows/macOS/RISC-V
execution — those ABIs are verified against stored clang output only.
No old test expectations changed; the probe gained the T654a section
and one new stdout line (`probe[abi-rows] ok`). No golden, baseline,
threshold or windows-only list changes.

Round 1 (QA FAIL round=0): RISC-V mixed float/int struct <= 8 bytes
now classifies to two LOCs — `{float,int}` LOC_PAIR FPR+GPR and
`{int,float}` LOC_PAIR GPR+FPR, in member order, when both registers
are free; with no FPR free it falls back to integer bits in a GPR
(new probe checks `riscv-fi-no-fpr-*`); the single-float-member
branch now requires class1 == EIGHTBYTE_NONE so it cannot swallow
the int member. QA checks `qa-riscv-fi/if-*` pass.

Round-1 verification (snapshot `build-snap-T654a`, Linux, python3,
-j 2): stage-3 `FIXED-POINT (O1) OK` sha256 `bcad73c0…` (unchanged:
the ABI table is test-read only, not linked into axiomc);
`axiom0_parse_check.py --root build-snap-T654a` OK; targeted
`run/target_desc` TOTAL 1 PASS 1 FAIL 0, WEAK-NATIVE 0; smoke
TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only (WEAK-NATIVE 1 in the
smoke draw, not in this task's tests); archcheck 519 files,
0 violations.


## Files changed
- compiler/abi/table/mod.ax
- tests/run/target_desc/abi_clang_oracle.txt
- tests/run/target_desc/abi_clang_probe.c
- tests/run/target_desc/target_desc_oracle.py
- tests/run/target_desc/target_desc_probe.ax.in
- _workspaces/reports/T654a-report.md (this report)

STATUS: COMPLETE round=1
