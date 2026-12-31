# E16.1 — TargetDesc / IsaTable / Legalizer / verify_mc conformance suite (T656)

Certifies epic E16.1 against `spec/SPEC-81-target-desc-isa-conformance.md`:
declarative `TargetDesc`/`RegisterFile` completeness, independent stage
testability (LIR/Machine IR dumps, legalizer, verifier), pre-encoding
Machine IR verification, and target-independent LIR semantics preservation
across optimization profiles.

## How to run

```bash
python3 tools/axtest.py --filter conformance/p16/e16_1_target_desc
```

The oracle is also runnable directly:
`python3 e16_1_conformance_oracle.py <compiler> <build> <tmp> <root>`.

## Legs

| Leg | Scope |
|---|---|
| Table probe (`e16_1_probe.ax.in`) | Real `compiler.target.desc`, `compiler.abi.table`, `compiler.target.isa`, `compiler.backend.verify_mc` modules bundled and run under `--interp`, `-O0`, `-O1`: register overlap symmetry/reflexivity, subregister implication, reserved registers per arch, caller/callee-saved disjointness for every convention row, registry round-trip, `TargetFingerprint` stability and sensitivity, feature closure/baseline-lock/conflict/unknown rejection, legalizer classification (checked-div pre-check panic, strict-FP FMA split, wasm atomic reject, over-wide volatile reject, unknown-op reject), verifier negatives (missing feature, wrong register class, reserved register, unallocated vreg, immediate range, unsupported wasm atomic) with `verify_mc_may_encode` agreeing |
| Differential programs (`programs/`) | `--interp` against native `-O0`/`-O1`/`-O2`/`-Oz`, exit code and stdout bytes identical: scalar/128-bit/float semantics under regalloc pressure, atomics + strict FP, and a checked-overflow panic that stays a panic in every profile |
| Stage serialization | `inspect --emit=lir` and `--emit=mc` deterministic (two runs byte-identical) and non-empty |
| Clean rejections | Unknown `--target` and unknown `--target-feature` fail with a diagnostic and leave no output artifact |

## Rule map: AXS-TGTD-001..053

"Suite" = checked by a leg above. "Delivered by" = the task/suite that
carries the proof where this suite does not repeat it.

| Rule | Covered by |
|---|---|
| 001 declarative TargetDesc | Suite: table probe (registry, validation); delivered by T654 `tests/run/target_desc` |
| 002 TargetId matrix | Suite: registry round-trip, unknown rejection; alias matrix delivered by T654 |
| 003 fingerprint | Suite: stability + target/feature sensitivity |
| 004 orthogonal identity | Suite: win/linux shared regfile, distinct fingerprint |
| 005 data layout | Delivered by T654 probe (pointer width, alignment fields) |
| 006 object/archive/image formats | Delivered by T654 probe, T652 ELF suite |
| 007 feature DAG | Suite: closure legality; full DAG delivered by T654 |
| 008 feature conflicts/locks | Suite: baseline-lock, conflict, unknown codes |
| 009 feature legality gate | Suite: verifier missing-feature negative; no implicit dispatch delivered by T654 |
| 010 cpu vs tuning | Delivered by T654 (fingerprint inputs) |
| 011 CallConvDesc tables | Suite: caller/callee disjointness all rows; classification delivered by T654/T654a |
| 012 static tables | Delivered by construction (probe bundles the tables); archcheck |
| 013 vreg vs physreg | Suite: unallocated-vreg verifier negative |
| 014 RegUnit overlap | Suite: alias symmetry/reflexivity/disjointness |
| 015 subregister hierarchy | Suite: AL/AX/EAX/RAX implication, AArch64 X0/W0 |
| 016–023 regfile detail | Suite: reserved sets x64/AArch64/RISC-V; classes/allocatable delivered by T654 |
| 024 IsaTable schema | Suite: `isa_table_validate`; descriptor detail delivered by T655 `tests/mc/isa_table` |
| 025 operand constraints | Suite: immediate-range negative; tied operands delivered by T655 |
| 026 implicit regs/clobbers | Delivered by T655 (IDIV/SHL/call masks) |
| 027 condition codes | Delivered by T655 (RFLAGS/NZCV/flagless) |
| 028 pattern ISel | Delivered by T655 `isa_select` feature guard; e15_8 suite |
| 029 legalizer actions | Suite: legal/expand/reject classification |
| 030 overflow legalization | Suite: checked-div pre-check, panic program; i128 limbs delivered by T655 |
| 031 strict FP | Suite: FMA split vs explicit, effects program |
| 032 atomic/volatile | Suite: wasm atomic reject, volatile width reject, effect flags |
| 033 trap vs panic | Suite: panic program all profiles, div pre-check rule |
| 034 phi/scheduling | Delivered by e15_8 suite |
| 035 encode/decode consistency | Delivered by T655/session verifier suites; NOT-CHECKED here |
| 036 mandatory verify_mc | Suite: negatives + `may_encode` agreement |
| 037 verifier invariants | Suite: feature/class/reserved/vreg/immediate; full matrix delivered by T655 |
| 038 diagnostics split | Suite: CLI rejections with diagnostic, no artifact |
| 039 LIR portability boundary | Suite: differential programs vs `--interp` |
| 040 backend pipeline | Delivered by T654/T655 stage suites |
| 041 operation contract | Suite: differential semantics/effects |
| 042 stage serialization | Suite: `--emit=lir`/`--emit=mc` determinism |
| 043 asm golden not authority | By construction: no golden text is judged here |
| 044 differential conformance | Suite: interp vs native all profiles |
| 045 profile invariance | Suite: `-O0`/`-O1`/`-O2` identical observable behaviour; `-Oz` NOT-CHECKED (driver rejects the flag, printed by the oracle) |
| 046 mc-explain | NOT-CHECKED here (no `--emit=mc-explain` leg) |
| 047 deterministic backend | Suite: dump determinism; object determinism delivered by T652 |
| 048 adding targets | Delivered by construction/archcheck; not directly observable |
| 049 pure-Axiom backend | Delivered by construction (probe bundles pure Axiom modules) |
| 050–053 diagnostics/examples/traceability | Suite: rejection leg; this README |

## Not verified in this suite

- Windows-host execution of the oracle and native Windows differential
  legs: need a Windows host (the probe bundle builds for the host target).
- Cross-target native execution (AArch64/RISC-V/Wasm): table-level checks
  only; no emulator leg.
- `--emit=mc-explain` (046) and encode/decode round-trip (035).
- `-Oz` profile invariance: the driver currently rejects `-Oz` as an
  unknown option, so the oracle prints NOT-CHECKED for that leg instead
  of silently substituting another profile.
