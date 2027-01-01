# T678a report — RISC-V 64 review fixes (round 0)

All five SPEC-87 deviations from the T678 review are fixed in
`compiler/abi/riscv64` and `compiler/target/riscv64/isel`, with probe
coverage in `tests/mc/riscv64_isel`.

## Fixes

1. **Variadic 16-byte-aligned pairs (AXS-RV64-027).** The three
   parallel decisions (`rv64_general_loc`, `_gpr_next`, `_stack`) are
   replaced by one `rv64_general_decide` returning location, next GPR
   and next stack offset together. An odd next register is skipped to
   the next even pair (1, 3, 5 used -> a2:a3, a4:a5, a6:a7); only a7
   alone (or none) sends the value to a 16-aligned stack slot with a7
   unused and later arguments on the stack.
2. **`MIN % -1` guard (AXS-RV64-014).** `rv_div_guards` now returns
   `RV_DIV_GUARD_MIN_NEG_ONE` for every signed division/remainder.
   Probe assertion 73 corrected (it expected no guard for remainder);
   two more guard assertions added.
3. **32-bit wrapping add.** `rv_select` answers `LIR_OP_ADD` with
   `RV_SEL_NO_OPCODE` unless integer 64-bit (ADDW is not in the
   IsaTable yet); a float ADD is likewise never answered with ADD.
   The same width/type gate now covers CMP/COND_BRANCH (BEQ/SLT are
   64-bit forms), DIV (signed integer 64 only), FADD (float 64 only)
   and atomic RMW/CAS (float rejected).
4. **Float compare/branch.** New `rv_float_cmp_plan` (FEQ/FLT/FLE,
   swapped, negate, explicit `nan_result`) and `float_cmp` /
   `float_negate` / `float_nan_result` fields on `RvSelectResult`.
   NaN rule: every ordered predicate is false on NaN, `!=` is true.
   That is what the plan computes — FEQ/FLT/FLE yield 0 on NaN and
   `!=` negates FEQ; `<=`/`>=` use FLE directly (swapped for `>=`),
   never a negated FLT. Float CMP is `RV_SEL_NO_OPCODE` (FEQ/FLT/FLE
   have no IsaTable rows yet), float COND_BRANCH is `RV_SEL_EXPAND`
   (compare plus BNE against x0). Unsigned/unknown kinds and widths
   other than 32/64 are rejected.
5. **Frames over 2048 bytes.** Choice: **allocate the save area
   first, store, then allocate the rest; the epilogue reverses it**
   (release body, reload, release save area). Save offsets are
   relative to the save-area allocation (ra at save_size-8, s0 at
   save_size-16, at most 26 slots, always simm12); fp is set from
   that SP (`ADDI s0, sp, save_size`) before the body is allocated.
   Body allocation/release is a direct ADDI when it fits simm12 and
   a new register-form step (`RV_FRAME_STEP_SUB_SP_REG` /
   `ADD_SP_REG`, materialized amount) otherwise. The finished layout
   is unchanged: ra at frame-8, s0 at frame-16, locals/outgoing at
   the bottom. `spec/` is outside this task's paths, so the
   AXS-RV64-030 sentence stating this choice still needs to be added
   by the architect; suggested text: "The save area is allocated
   first and the saved registers are stored at offsets relative to
   that allocation (all simm12); the frame pointer is set from that
   SP; the rest of the frame is then allocated (ADDI when it fits
   simm12, a materialized amount otherwise). The epilogue reverses
   this order."

## Tests

- Variadic classification table for 0..8 registers used before a
  variadic `i128`, each followed by one integer, written from the
  psABI. Cross-checked with `clang --target=riscv64-linux-gnu -S`
  (clang 23.1.8) for 1..8 named registers: i128 lands in
  a2:a3/a2:a3/a4:a5/a4:a5/a6:a7/a6:a7/stack/stack and the following
  integer in a4/a4/a6/a6/stack/stack/stack+16/stack+16, matching
  the table. k=0 has no C spelling (`...` needs a named parameter);
  its row (a0:a1, then a2) is from the psABI text.
- Selection sweep over all 30 LIR operations at 8/16/32/64 bits,
  integer and float: status OK only for ADD/DIV/CMP/COND_BRANCH
  integer-64, FADD float-64, AMOADD.D integer-64, FENCE and CALL
  (JAL, no operand width), each with exactly that opcode.
- Frame simulation rewritten to track SP step by step and check
  every immediate is encodable (simm12 stores/loads and direct SP
  adjustments, register-form otherwise), save slots unique and
  clear of outgoing/locals, epilogue restores exactly the saved set
  and returns SP to entry. Swept locals 0..1 MiB (0, 16, 2032,
  2048, 2064, 4080, 16384, 65536, 262144, 1048576) with outgoing
  0/16/256, full and partial callee-saved masks, fp on/off.
- Targeted `mc/riscv64_isel` PASS 1/1 `--no-cache`, WEAK-NATIVE 0
  (interp/-O0/-O1 parity in the oracle). Related
  `mc/aarch64_isel mc/isa_table mc/wasm32_stackify` PASS 4/4.
  Smoke TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only).
  Archcheck 528 files, 0 violations. `axiom0_parse_check` OK.
- Compiler used for the gates: the main tree `build/axiomc2`
  (snapshot has no built compiler); the probe assembles the real
  modules from the snapshot, so the code under test is this change.

## Not verified

- `axiom0 build` on the bundle: the parse-check axiom0 build aborts
  in its POSIX host stub on any `build`/`check` invocation (rc 134,
  also on the unmodified bundle), and the Windows compiler bundle
  does not contain the RISC-V modules. A real axiom0 build needs
  the POSIX host shim (T564y) or the Windows CI leg. The new code
  adds no pointer bindings. Windows leg, RISC-V hardware/QEMU and
  the encoder (T679) are likewise unverified here.
- Full taskgate/memgate: QA.

## The same five questions for `compiler/target/aarch64`

Read-only inspection; no AArch64 code was changed (outside paths).

1. **Variadic pairs:** AAPCS64 uses the same assignment for named and
   variadic arguments on Linux; `compiler/abi/aapcs64` delegates to
   the table engine and documents 16-byte-aligned values starting
   at an even register. No odd-register-to-stack deviation found by
   inspection, but there is no 0..8 table test like the one added
   here.
2. **`MIN % -1`:** same defect. `a64_div_guards` returns the
   MIN_NEG_ONE guard only when `is_signed && !is_remainder`.
3. **32-bit add:** same defect. `a64_select` has no width/type gate
   before `isa_select`, so a 32-bit ADD is answered with the 64-bit
   `OP_A64_ADD_RRR` (and a float ADD likewise).
4. **Float compare:** same defect. `a64_select` does not check
   `is_float` for CMP/COND_BRANCH, so a float compare falls through
   to the integer SUBS/B.cond rows; there is no FCMP plan or NaN
   rule.
5. **Large frames:** already save-area-first for frames over 504
   bytes or with outgoing arguments, with STP/LDP save offsets
   small. The remaining body allocation/release is a single
   SUB_SP/ADD_SP step whose immediate can exceed the A64 imm12
   range for large frames; whether the encoder splits it is not
   decided in the plan.

Items 2-4 (and the imm12 question in 5) need their own task; they
are not fixed here.

## Files changed

- compiler/abi/riscv64/mod.ax
- compiler/target/riscv64/isel/mod.ax
- tests/mc/riscv64_isel/riscv64_isel_probe.ax.in
- _workspaces/reports/T678a-report.md

STATUS: COMPLETE round=0
