# T655y report — CI still red at T655z (Windows bootstrap)

## Root cause

The frozen axiom0 has no `i128`/`u128` type at all. Its type kinds
(`bootstrap/axiom0/src/types/types.h`) stop at `u64`/`usize`, and it
resolves the name `u128` to nothing: a minimal program using
`const MASK: u128 = ((0x100u64 as u128) << 64u32) | ...` fails under
axiom0 with `error[AX_NAME_UNRESOLVED]: name not found in scope` pointing
at every `u128`. T655 put `compiler.target.desc`, `compiler.target.isa`
and `compiler.backend.verify_mc` into the compiler bundle
(`FULL_MODULES`) for the first time, and those modules plus the new
verifier wiring in `compiler/backend/session.ax` used `u128` for every
RegUnit mask (bundle scan at HEAD e0f7fb6: desc 603, isa 280,
verify_mc 21, session 12 `u128` mentions; the rest of the bundle uses
none as a type — compiler code historically passes lo/hi `u64` pairs).
So on Windows, axiom0 cannot compile the stage-1 bundle at all and the
bootstrap step fails before stage 1 exists. Linux never sees it: the
seed compiler knows `u128`, and `axiom0_parse_check.py` only parses
(syntax), it does not resolve names — which is why T655z's Linux-visible
fix (scalar lane insert) left CI red. The other candidates are ruled
out: the verifier accepts the Windows-target compiler bundle (below),
and `stage1_stubs.txt` is not stale for correctness (the new modules are
not stub-eligible; the reduced bundle still stubs 2720 functions).

## Fix (in paths)

RegUnit masks are now a lo/hi pair, never the `u128` type, in every
bundle module:

- `compiler/target/desc/mod.ax`: new `@derive(Copy) pub struct Mask128
  { lo: u64, hi: u64 }`, `MASK128_ZERO`, and `mask128_or/and/andnot/eq/
  is_zero/shl` helpers, with a comment recording why bundle modules must
  stay free of i128/u128 types. All mask fields
  (`reg_unit_mask`, `member_unit_mask`, `allocatable_mask`,
  `reserved_mask`, `caller_saved_mask`, `callee_saved_mask`),
  `validate_saved_masks` parameters and the table literals converted.
- `compiler/target/isa/mod.ax`: `InstrDesc` implicit masks and the
  `MASK_*` constants are `Mask128`; each union the table rows need is a
  named combined const (e.g. `MASK_X64_RAX_RDX_RFLAGS`) because const
  initializers cannot call `mask128_or`. `isa_flags_mask` returns
  `Mask128`.
- `compiler/backend/verify_mc/mod.ax`: `clobber_mask`, the
  `VerifyContext` masks and `VerifyResult.defined_mask` are `Mask128`;
  liveness arithmetic goes through the helpers. Verifier rules unchanged.
- `compiler/backend/session.ax`: `VMC_*_MASK` constants and
  `vmc_callee_saved_mask` are `Mask128` (`mask128_shl` for the
  per-register bits).
- Guard test: `tests/mc/isa_table/isa_table_probe.ax.in` now checks
  Mask128 semantics that a truncation/swap would break — RFLAGS/NZCV hi
  bits (72/73), shift across the lo/hi boundary, shift by 72 equals
  `MASK_X64_RFLAGS`, shift by 128 is zero, andnot, and the idiv implicit
  mask equals `mask128_or(MASK_X64_RAX, MASK_X64_RDX)`. No test,
  baseline, golden or CI step was removed or weakened; the two probe
  files below were edited only to use the new mask type.

Value preservation was checked mechanically against HEAD: all 550 desc
table mask fields and all 332 isa implicit masks (unions resolved) have
identical lo/hi values before and after; the 18 single `MASK_*`
constants are unchanged in value.

## Verification (snapshot build-snap-T655y, Linux, python3, -j2)

- Stage-1 reproduction with the real frozen compiler: axiom0's C sources
  were built on Linux with a POSIX port of `interp/host.c` kept in /tmp
  (not in the repo; the shipped parse-check build stubs the host calls
  with `abort()`, which is why it cannot compile). That axiom0 compiled
  the reduced Windows bundle (2720 functions stubbed, same as CI) to a
  PE stage-1 compiler: exit 0, `0 errors, 95 warnings`, 39,939,072
  bytes, ~230 s. Before the fix the same axiom0 rejects any `u128` type
  use with `AX_NAME_UNRESOLVED` (minimal repro above); the regenerated
  Windows bundle now contains zero `u128` type uses.
- `python3 tools/build_axiomc.py --stage 3` in the snapshot: exit 0,
  FIXED-POINT (O1) OK, axiomc2 == axiomc3 sha256
  `b1c92bd7ae981a62a460e7b60bd6ffdabe9c362e01c13e0d063575f63ca3d60b`
  (8,388,272 bytes).
- Windows-target bundle compiled by the new axiomc2
  (`build --target x86_64-windows -O1`, the stage-2/3 equivalent):
  exit 0, `0 errors`, 8,044,544-byte PE — the verifier accepts the
  Windows-only code paths, ruling out a second verifier-form rejection
  at O1.
- Targeted tests `--no-cache -j 2`
  (`isa_table verify_mc session_verify_mc legalizer member_kinds`):
  TOTAL 7 PASS 7 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- `--smoke --no-cache -j 2`: TOTAL 59 PASS 54 FAIL 0 SKIP 5
  (windows-only, not PASS), WEAK-NATIVE 1.
- `tools/archcheck.py`: 518 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T655y`:
  `AXIOM0-PARSE OK`.

## Round 1 (paths extended: compiler/abi/table + tests/run/target_desc)

- `compiler/abi/table/mod.ax`: `CallConvDesc.caller_saved_mask` /
  `callee_saved_mask` are `Mask128` (imported from
  `compiler.target.desc`, with `MASK128_ZERO` for the wasm row); all 14
  table literals split lo/hi mechanically, values preserved (the AAPCS64
  rows keep hi=1). No `u128` remains in the file.
- `tests/run/target_desc/target_desc_probe.ax.in`: the negative
  `validate_saved_masks` call passes `Mask128 { lo, hi }` /
  `MASK128_ZERO` values; imports added. No `u128` remains.
- Regenerated selfhost bundles in the snapshot carry the converted
  abi/table (574 `Mask128` mentions in `qa_target_desc_table.ax`).

Verification round 1 (snapshot build-snap-T655y refreshed with the two
files, Linux, python3, -j2):

- `python3 tools/axiom0_parse_check.py --root build-snap-T655y`:
  `AXIOM0-PARSE OK` — axiom0 reads the Windows compiler bundle.
- Targeted `--no-cache -j 2`
  (`target_desc isa_table verify_mc session_verify_mc legalizer
  member_kinds`): TOTAL 11 PASS 11 FAIL 0 SKIP 0, WEAK-NATIVE 0 —
  `run/target_desc` now passes (round 0: AX_TYPE_MISMATCH).
- `--smoke --no-cache -j 2`: TOTAL 59 PASS 54 FAIL 0 SKIP 5
  (windows-only, not PASS), WEAK-NATIVE 0.
- `tools/archcheck.py`: 518 files, 0 violations.

## Not verified locally

- The real Windows CI leg (no Windows host here). The stage-1 PE built
  by axiom0-posix in round 0 was not executed (no Wine), so stage-1
  compiling stage 2 on Windows, the Windows fixed point and the Linux
  cross compiler remain for CI to prove. Round 1 only touched
  abi/table + a test probe, neither in the stage-1 bundle path that
  failed; the Windows bundle still contains zero `u128` type uses.
- Full taskgate (QA runs it) and the full hosted subset.

## Files changed

- compiler/target/desc/mod.ax
- compiler/target/isa/mod.ax
- compiler/backend/verify_mc/mod.ax
- compiler/backend/session.ax
- compiler/abi/table/mod.ax
- tests/mc/isa_table/isa_table_probe.ax.in
- tests/selfhost/backend/verify_mc_probe.ax.in
- tests/run/target_desc/target_desc_probe.ax.in
- _workspaces/reports/T655y-report.md

STATUS: COMPLETE round=1
