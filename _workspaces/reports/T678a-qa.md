# T678a QA — round 0

Gate in snapshot `build-snap-T678a` (Linux, `-j 2`; compiler = main tree
`build/axiomc2`, snapshot has no built compiler; the probe assembles the
real modules from the snapshot, so the code under test is this change).

- Targeted `mc/riscv64_isel mc/aarch64_isel mc/isa_table
  mc/wasm32_stackify`: PASS 5/5 `--no-cache`, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only, not PASS).
- Archcheck: 528 files, 0 violations.
- `axiom0_parse_check --root build-snap-T678a`: OK. (`axiom0 build` on
  the bundle not run here — see impl report; the RISC-V modules are not
  in the Windows bundle and no new pointer bindings were added.)
- `taskctl changes T678a`: exit 0, exactly the 3 impl files + report.
- Harness: 9 problems, all pre-existing/other tasks (T559y/T559z
  Acceptance, T564y/T564z front-matter, hooksPath), none T678a.
- Taskgate: TOTAL 292 PASS 250 FAIL 2 SKIP 40; memgate PASS 5
  workloads (inside taskgate). The 2 FAILs are
  `run/linux_c_abi/weak_common.test` and
  `ui/linux_c_abi/output_names.test` — stale-compiler artifacts:
  `build/axiomc2` is from 2026-12-30 and predates the T659 Linux
  output-name changes the tests now expect (`.obj`/`.lib` produced,
  `.o`/`lib*.a` wanted). T678a touches only `compiler/abi/riscv64`,
  `compiler/target/riscv64/isel` and its probe; it cannot cause these.
  Same 2 fails were recorded in T658/T662a QA. Not hidden, not waived
  for T678a's own scope.

Adversarial checks against the five review items:

1. Variadic pairs: probe table 0..8 registers used before a variadic
   `i128` + following integer; independently cross-checked with
   `clang --target=riscv64-linux-gnu -S` (clang 23.1.8): with 1 named
   register the va_list area advances past a1 (`addi a0, a1, 16`), i.e.
   the i128 starts at the even pair a2:a3, matching the table.
2. `MIN % -1`: assertion 73 corrected to require
   `RV_DIV_GUARD_MIN_NEG_ONE` for remainder; signed div/rem both carry
   zero + MIN/-1 guards.
3. 32-bit add: selection sweep over all 30 LIR ops × 8/16/32/64 bits ×
   int/float — status OK only for ADD/DIV/CMP/COND_BRANCH int-64,
   FADD float-64, AMOADD.D int-64, FENCE, CALL, each with exactly the
   right opcode; ADD32/float ADD are `RV_SEL_NO_OPCODE`.
4. Float compare: FEQ/FLT/FLE plans with swap/negate/nan_result;
   `!=` negates FEQ (true on NaN), `<=`/`>=` use FLE directly, never
   negated FLT; float CMP `NO_OPCODE`, float branch `EXPAND`; unknown
   kinds rejected, not silently passed.
5. Large frames: step-by-step SP simulation checks every immediate is
   simm12-encodable (register-form otherwise), save slots unique and
   clear of outgoing/locals, epilogue restores exactly the saved set
   and returns SP to entry; locals swept 0..1 MiB × outgoing
   0/16/256 × full/partial masks × fp on/off.

Mutation: flipping assertion 73 to expect no MIN/-1 guard on remainder
makes `mc/riscv64_isel` FAIL (rc=1); restored byte-identical.

Not verified: Windows leg, RISC-V hardware/QEMU, encoder (T679),
`axiom0 build` on the bundle, SPEC-87 AXS-RV64-030 sentence (spec/
outside paths; architect to add the suggested text from the report).
AArch64 same-five-questions answered in the impl report (items 2–4
share the defects; needs its own task).

VERDICT: PASS round=0
