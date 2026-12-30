# T655 — E16.1 IsaTable, legalizer hooks & pre-encoding Machine IR verifier

## Summary

Implemented the declarative `IsaTable` and target legalizer in
`compiler/target/isa/mod.ax` and the target-parameterized pre-encoding
Machine IR verifier in `compiler/backend/verify_mc/mod.ax`
(SPEC-81 AXS-TGTD-024..038; REQ-TGT-022..036, REQ-TGT-044..053,
REQ-TGT-057..058, REQ-TGT-108..109), with positive and negative probe
tests in all three test directories named by the task.

### `compiler/target/isa/mod.ax`

- `InstrDesc` schema: opcode, arch, mnemonic, semantic LIR op, up to 4
  `OperandConstraint`s (register class, fixed physical register, tied
  def/use, signed/unsigned/shifted immediate predicates, AArch64 logical
  immediate, memory addressing mode, label, condition code, reloc symbol),
  explicit implicit-use/def `RegUnit` masks, side-effect flags
  (load/store/atomic/volatile/trap/barrier/branch/call/return/flags/stack),
  required `TargetFeature` mask, encoding form, latency/throughput/size,
  `TrapBehavior`, pseudo flag.
- Static `ISA_TABLE` with 82 descriptors: x86-64 core integer/FP/SIMD,
  `idiv`/`div`/`mul` implicit `RAX:RDX`, variable shifts implicit `RCX`
  (`CL`), `cqo`, `syscall` clobbering `RCX`/`R11`/`RFLAGS`, `rep movsb`
  implicit `RDI`/`RSI`/`RCX`, `RFLAGS` def/use on `cmp`/`test`/`jcc`/
  `setcc`/`cmovcc`, `lock xadd`/`lock cmpxchg` atomic + barrier,
  volatile load/store, feature-gated `popcnt`/`lzcnt`/FMA/AVX/AVX-512,
  two pseudo-ops (`pseudo.copy`, `pseudo.abi_arg`) that must never reach
  encoding; AArch64 (`subs`/`b.cond`/`csel` NZCV model, LSE `ldadd`,
  LL/SC `ldaxr`/`stlxr`, `dmb`, `fmadd`, `movz`, logical-immediate `and`,
  `udiv` target-mapped trap); RISC-V flagless compare-and-branch, `amoadd.d`/
  `lr.d`/`sc.d` under `+A`, `fence`, `div` target-mapped trap; WASM
  `i32.add`, `i64.atomic.rmw.add` under `+atomics`, `f64.add`, `i32x4.add`
  under `+simd128`, `unreachable`, `call`, `return`.
- `isa_lookup`, feature-guarded pattern selection `isa_select`
  (AXS-TGTD-028), `isa_table_validate` (duplicate opcode, operand shape,
  fixed-register range, flags-mask agreement), immediate predicates
  including the AArch64 bitmask-immediate check.
- Legalizer `legalize(LegalizeQuery) -> LegalizeResult` classifying
  Legal/Promote/Expand/Scalarize/Reject: narrow-int promotion to 32 bits
  with width-wrap preservation, i128 limb expansion, checked-overflow and
  saturating expansions, checked/exact division pre-check branching to the
  Axiom panic handler (hardware trap never replaces panic), strict
  IEEE-754 (no FMA fusion without `@fast_math`/explicit fma, saturating
  float-to-int clamp expansion, soft-float expansion), atomic preservation
  (unsupported width/feature rejected with `AX_TARGET_UNSUPPORTED_OP`
  codes, never lowered to plain load/store; AArch64 without LSE expands
  to an LL/SC loop), volatile preservation (vector/wider-than-pointer
  volatile rejected), vector splitting by enabled feature.

### `compiler/backend/verify_mc/mod.ax`

- `MachineInstr`/`MachineOperand` model with constructors, `VerifyContext`
  (arch, enabled features, stack alignment, frame size/probe, caller-saved
  clobber mask, callee-saved modified/saved masks, initial defined mask,
  block count).
- `verify_mc` enforces the ten AXS-TGTD-037 invariants in program order
  with a deterministic first-error `VerifyResult` (error code, rule,
  instruction index, opcode, detail): (1) no unallocated virtual registers
  in operands or memory addresses, (2) opcode exists in `IsaTable` with
  exact arity and operand kinds, (3) register class / fixed register /
  tied-operand legality, (4) reserved and flags registers never written
  illegally (stack-effect instructions may write the stack pointer),
  (5) immediate predicates and addressing modes (scale in {1,2,4,8}, no
  RSP index on x86-64, SP-relative base discipline, disp32 range),
  (6) required target features enabled, (7) no unexpanded pseudo-ops,
  (8) implicit-register and condition-code liveness (a call clobbers
  flags and caller-saved registers), (9) call-site stack alignment,
  explicit call clobber mask equal to the CallConvDesc caller-saved mask,
  callee-saved save completeness, (10) CFG terminator/target range and
  stack-probe completeness for frames >= 4096 bytes.
- `verify_mc_may_encode` is the encoding-seam gate: encoding proceeds only
  when it returns true. `verify_mc_error_name` gives deterministic
  diagnostic text (`AX_VERIFY_MC_ILLEGAL` detail for hand-written IR; the
  driver maps compiler-generated failures to `AX_ICE_INTERNAL`
  stage=mc_verify per AXS-TGTD-038).

### Known integration gap (round 0, since addressed in round 1 below)

Round 0 left the pre-encoding call site unwired because
`compiler/backend/session.ax` was outside the task `paths`. The architect
extended `paths` with `compiler/backend/session.ax` for round 1.

## Tests

- `tests/mc/isa_table/isa_table.test` — oracle assembling the real
  `compiler.target.desc` + `compiler.target.isa` +
  `compiler.backend.verify_mc` modules with `isa_table_probe.ax.in`:
  table shape/implicit masks/flags models/feature-guarded selection,
  legalizer cases, verify positive (x86-64, AArch64 NZCV, RISC-V
  flagless) and verify negative (vreg, wrong class, pseudo-op, missing
  feature, immediate range, reserved RSP/X18, tied operand, flags and
  implicit liveness, call alignment/clobber, unknown opcode, arity,
  addressing mode, CFG, stack probe, callee-saved, WASM atomic feature).
- `tests/selfhost/backend/verify_mc.test` — backend-seam probe: fixed-RSP
  frame form, atomic/volatile effect flags, misaligned call, vreg,
  error-name diagnostics.
- `tests/selfhost/isel/legalizer.test` — legalizer/ISel probe: promotion,
  wide-on-narrow expansion, saturating clamp, RISC-V M gating, FMA
  authorization, soft-float, vector split, atomic/volatile rejection and
  preservation, feature-guarded pattern selection.

- `tests/selfhost/backend/session_verify_mc.test` (round 1) — session-seam
  probe building real `X64MIBody` values and running them through
  `backend_verify_mc_checked`: valid `mov`/`shl rax, cl`/`ret` pass;
  `shl rax, rdx` (fixed CL), `mov xmm0, imm` (operand kind), `jmp` to a
  nonexistent block (CFG), `popcnt` without the feature, an unknown
  opcode, and `call; jcc` (flags liveness) are each rejected with the
  exact `BACKEND_VERIFY_MC_BASE + VERIFY_ERR_*` code. The oracle assembles
  the transitive closure of the real `compiler.backend.session` module and
  runs interp / `-O0 --verify-each` / `-O1 --verify-each` for parity.

No existing tests, baselines, goldens or thresholds were modified. The
working tree also contains uncommitted T599f work outside this task's
paths; it was not touched, and the snapshot/gate for T655 is based on
T655 paths only (snapshot copies only dirty files under the task paths).

## Round 1 — session wiring, and why it is BLOCKED on paths

Wiring (in `compiler/backend/session.ax`, +872 lines): an adapter
translates each session `X64MI` into the verifier's `MachineInstr` model,
choosing the `IsaTable` descriptor for the operand form the encoder
actually consumes (the table grew from 82 to 163 descriptors to cover the
session forms); a form with no descriptor translates so `verify_mc`
rejects it deterministically. `backend_verify_all_checked` runs
`x64_verify_checked` first, then `verify_mc` per basic block in chunks of
64 carrying defined-register/flags state; all four
`backend_lower_fn_to_mc_checked*` / placed-helper entry points now return
its result, so encoding proceeds only when it returns `X64_VERIFY_OK`
(failures report as mverify ICE with `verify_mc_error_name` text, codes
offset by `BACKEND_VERIFY_MC_BASE = 200`).
`tests/selfhost/backend/gen_backend_tests.py` gained the three modules
(`compiler.target.desc`, `compiler.target.isa`,
`compiler.backend.verify_mc`) before `compiler.backend.session`.

Two integration facts round 0 could not see, both outside the current
`paths`, block completion in the main tree:

1. The compiler bundle is NOT all of `compiler/**`: it is the explicit
   `FULL_MODULES` list in `tests/selfhost/driver/gen_driver_tests.py`
   (used by `tools/bootstrap.py` and the axiomc e2e oracle). Without the
   three modules above added there, `session.ax`'s imports are unresolved
   and the seeded bootstrap fails (`AX_NAME_UNRESOLVED_IMPORT` for
   `compiler.target.desc` / `.isa` / `compiler.backend.verify_mc`,
   reproduced with the seed compiler on the snapshot bundle).
2. Once those modules enter the bundle, the frozen axiom0 must parse
   them on Windows. axiom0 cannot lex a `u128` literal suffix
   (`AX_LEX_INVALID_SUFFIX`). Round 1 rewrote all 270 such literals in
   the in-paths files (`compiler/target/isa/mod.ax`,
   `compiler/backend/verify_mc/mod.ax`, `compiler/backend/session.ax`)
   to `(xu64 as u128)` form (hi/lo split above 64 bits; the `u64`
   suffix is required, an unsuffixed literal defaults to i32 range).
   But `compiler/target/desc/mod.ax` — a dependency of both new modules,
   outside `paths` — still holds 561 `u128`-suffixed literals, so
   `axiom0_parse_check` fails on it. Decoupling isa/verify_mc from desc
   would duplicate the RegisterFile, so the correct fix is extending
   `paths` to `compiler/target/desc` (mechanical literal rewrite) and
   `tests/selfhost/driver` (3 lines in `FULL_MODULES`).

Proof that those two out-of-paths changes are sufficient: in the
disposable snapshot `build-snap-T655` only (main tree untouched there),
applying exactly the 3-line `FULL_MODULES` addition and the mechanical
desc literal rewrite gives, on Linux with `-j 2`:

- `python3 tools/build_axiomc.py --stage 3`: exit 0, FIXED-POINT OK
  (axiomc2 == axiomc3, sha256 `0e266c1d…`, 8395912 bytes) — stage 2/3
  are compiled by a compiler whose session gate runs `verify_mc` on
  every function, so the gate accepts the whole compiler's Machine IR.
- Targeted tests `--no-cache`: `mc/isa_table/isa_table.test`,
  `selfhost/backend/session_verify_mc.test`,
  `selfhost/backend/verify_mc.test`, `selfhost/isel/legalizer.test`
  — TOTAL 4 PASS 4 FAIL 0.
- `--smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 518 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T655`:
  `AXIOM0-PARSE OK`.
- `harness_check.py` on the main tree: only the pre-existing
  `core.hooksPath is '/dev/null'` environment problem.

Not verified: Windows bootstrap/CI (no Windows host here; the axiom0
parse check above is the local proxy), and the full taskgate (QA runs
it). In the main tree as it stands, the seeded build fails at the
unresolved imports in (1), so this round is BLOCKED until the architect
extends `paths` as described; no file outside `paths` was edited.

## Round 2 — the two out-of-paths changes applied in the main tree

Architect extended `paths` with `tests/selfhost/driver` and
`compiler/target/desc`. Applied exactly the two mechanical changes
proven in the round-1 snapshot, nothing else:

1. `tests/selfhost/driver/gen_driver_tests.py`: `FULL_MODULES` gained
   `compiler.target.desc`, `compiler.target.isa`,
   `compiler.backend.verify_mc` (in that order) immediately before
   `compiler.backend.session` (+3 lines).
2. `compiler/target/desc/mod.ax`: all 561 `u128`-suffixed literals
   (549 lines; 31 values above 64 bits) rewritten to `(xu64 as u128)`
   form, hi/lo split above 64 bits:
   `(((0xHIu64 as u128) << 64u32) | (0xLOu64 as u128))`. Verified
   mechanically against HEAD: the 561 values in order are identical
   and the non-literal text skeleton is byte-identical, so no semantic
   or value change. No `[0-9]u128` remains in the file.

Verification (Linux, `python3`, `-j 2`; fresh `taskctl snapshot T655`
from the main tree: HEAD d64f0a5 + 19 changed files of T655, T599f
working-tree files excluded — snapshot `compiler/diag/code.ax` matches
HEAD; snapshot copies of the two round-2 files are byte-identical to
the main tree):

- `python3 tools/build_axiomc.py --stage 3` in `build-snap-T655`:
  exit 0, FIXED-POINT (O1) OK, axiomc2 == axiomc3, sha256
  `0e266c1d10b7b60518a6fa2b11e93521c05ab5393b5f2dd558403d1cd4f00f09`,
  8395912 bytes — the same binary hash as the round-1 snapshot proof.
- Targeted tests `--no-cache -j 2`: `mc/isa_table/isa_table`,
  `selfhost/backend/session_verify_mc`, `selfhost/backend/verify_mc`,
  `selfhost/isel/legalizer` — TOTAL 4 PASS 4 FAIL 0 SKIP 0,
  WEAK-NATIVE 0.
- `--smoke --no-cache -j 2`: TOTAL 61 PASS 56 FAIL 0 SKIP 5
  (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 518 files scanned, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T655`:
  `AXIOM0-PARSE OK`.
- `taskctl changes T655` on the main tree: exit 0, 18 files staged
  (the 16 round-0/1 files + the 2 round-2 files).
- `harness_check.py` on the main tree: only the pre-existing
  `core.hooksPath is '/dev/null'` environment problem (plus the
  optional guard-hook WARN); no new problem.

Not verified: Windows bootstrap/CI (no Windows host here; the axiom0
parse check is the local proxy) and the full taskgate (QA runs it;
round 1's snapshot taskgate numbers are under ## Gate below).

## Gate

- `taskctl snapshot T655`: HEAD d64f0a5 + 12 changed files of T655
  (T599f working-tree files excluded).
- `python3 tools/axiom0_parse_check.py --root build-snap-T655`:
  `AXIOM0-PARSE OK`.
- `python3 tools/build_axiomc.py --stage 3` in the snapshot:
  FIXED-POINT OK (axiomc2 == axiomc3).
- `python3 tools/taskgate.py --task T655 --compiler build/axiomc2
  --build-dir build --exclude-requires axiom0-internal -j 2` in the
  snapshot: exit 0, `TOTAL 539 PASS 425 FAIL 0 SKIP 114 XFAIL 0`,
  archcheck clean, memgate PASS, WEAK-NATIVE 0, baseline OK.

## Files changed

- `compiler/target/isa/mod.ax` (new)
- `compiler/backend/verify_mc/mod.ax` (new)
- `compiler/backend/session.ax` (modified, round 1 wiring)
- `tests/mc/isa_table/isa_table_probe.ax.in` (new)
- `tests/mc/isa_table/isa_table_oracle.py` (new)
- `tests/mc/isa_table/isa_table.test` (new)
- `tests/selfhost/backend/verify_mc_probe.ax.in` (new)
- `tests/selfhost/backend/verify_mc_oracle.py` (new)
- `tests/selfhost/backend/verify_mc.test` (new)
- `tests/selfhost/backend/session_verify_mc_probe.ax.in` (new, round 1)
- `tests/selfhost/backend/session_verify_mc_oracle.py` (new, round 1)
- `tests/selfhost/backend/session_verify_mc.test` (new, round 1)
- `tests/selfhost/backend/gen_backend_tests.py` (modified, round 1)
- `tests/selfhost/isel/legalizer_probe.ax.in` (new)
- `tests/selfhost/isel/legalizer_oracle.py` (new)
- `tests/selfhost/isel/legalizer.test` (new)
- `compiler/target/desc/mod.ax` (modified, round 2)
- `tests/selfhost/driver/gen_driver_tests.py` (modified, round 2)
- `_workspaces/reports/T655-report.md` (new)

STATUS: COMPLETE round=2
