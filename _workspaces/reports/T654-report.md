# T654 Report — Declarative TargetDesc registry, RegisterFile subregister/alias tables & ABI table engine

## Summary

Implemented SPEC-81 AXS-TGTD-001..023 (REQ-TGT-012..021, REQ-TGT-054..056) as
two new declarative modules plus tests:

- `compiler/target/desc/mod.ax` (`compiler.target.desc`): canonical
  `TargetDesc` registry for the 8 targets in the task scope
  (`x86_64-windows`, `x86_64-linux`, `aarch64-linux`, `aarch64-macos`,
  `aarch64-android`, `aarch64-windows`, `wasm32`, `riscv64-linux`) with
  vendor/ABI alias lookup and unknown-triple rejection, orthogonal
  arch/os/env/call-conv identity, data layout (pointer width, endianness,
  stack alignment, page size, max atomic width), independent
  object/archive/image formats, per-architecture `TargetFeatureSet`
  implication DAG with closure, baseline locks, enable/disable conflict
  detection and a compile-time legality gate (`implicit_dispatch` is false on
  every row; no silent runtime dispatch), hierarchical `RegisterFile` tables
  for x86-64 (173 regs: R/E/AX/AL/AH views, ZMM/YMM/XMM, K masks, RFLAGS),
  AArch64 (226 regs: X/W, SP vs XZR as distinct units, Q/D/S/H/B, NZCV),
  RISC-V 64 (96 regs: x0 zero, sp/gp/tp reserved, F64/F32 views) and Wasm32
  typed locals, with `RegUnit` u128 alias masks, register classes, reserved
  vs allocatable sets and per-target caller/callee-saved unit masks,
  structural validation of every registered table (empty unit masks,
  subregister subset, alias symmetry, allocatable/reserved and
  caller/callee disjointness, class-table consistency, feature DAG
  acyclicity, baseline closure), and a deterministic 128-bit
  `TargetFingerprint` over identity/layout/feature/model fields.
- `compiler/abi/table/mod.ax` (`compiler.abi.table`): declarative
  `CallConvDesc` rows for Win64, SysV64, AAPCS64, AAPCS64-Darwin, WinArm64,
  WasmBasic and RISC-V LP64D (ordered GPR/FPR arg and return registers,
  aggregate strategy, hidden sret register, shadow space, red zone, stack
  alignment, caller/callee-saved masks, scratch registers) and a
  table-driven parameter/return classification engine: Win64 positional
  slots with aggregate-by-pointer, SysV eightbyte classes, AAPCS64 HFA and
  >16-byte composite-by-pointer with X8 sret, RISC-V two-XLEN pairs,
  Wasm scalar-or-indirect, sret register spending, and structural validation
  of the table (duplicate arg regs, allocatability, register class,
  saved-mask partition, X8 not in argument list).
- Tests: `tests/run/target_desc` oracle probe (registry/aliases/unknown,
  validation incl. a negative overlapping-mask case, alias/subregister/
  reserved queries, feature closure/conflict/baseline-lock/legality,
  fingerprint determinism and sensitivity, per-convention classification
  incl. sret shifting and negative unknown-conv/too-many-params) executed
  under `--interp`, `-O0 --verify-each` and `-O1 --verify-each` with
  byte-identical stdout; the oracle picks the host prelude
  (`x86_64-linux`/`x86_64-windows`) so native legs run on Linux instead of
  being windows-only. `tests/selfhost/abi` gains the
  `qa_target_desc_table` bundle.

## Verification (impl, Linux, -j2, snapshot build-snap-T654)

- Targeted axtest `target_desc qa_target_desc_table`: TOTAL 4 PASS 4 FAIL 0
  SKIP 0, WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- `tools/archcheck.py`: 514 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T654`: AXIOM0-PARSE OK.
- `harness_check.py`: only the pre-existing environment problem
  (`core.hooksPath` is `/dev/null` in this VM) plus the optional guard-hook
  warning; nothing from this task.
- Full taskgate / fixed-point stage-3 left to QA per AGENTS.md impl/QA split.
  The new modules are not yet imported by the driver/backend (wiring is
  outside this task's paths), so the self-host build is unchanged by them.

## Not verified / caveats

- Windows native leg of the probe oracle not run here (Linux host); the
  oracle selects the Windows prelude on a Windows host, CI decides.
- `x86_64-uefi` / `x86_64-none` rows from the 2026-12-08 architect log note
  are not included: T699f/T699g have not landed (no such targets in the
  tree), so there is nothing to carry yet.
- `TargetFingerprint` is a deterministic 128-bit hash-combine over the
  AXS-TGTD-003 field set, not a BLAKE3 digest; it is suitable as a cache
  key, not as a cryptographic identity.
- AAPCS64 aggregate classification simplifies float-member composites to the
  HFA/GPR rules above; RISC-V float+int aggregate pairs use GPR pairs.
  Darwin stack-argument natural alignment is implemented; other Darwin
  variadic differences are not modelled.
- No old tests modified, no windows-only entries, goldens, baselines or
  thresholds changed. The generated selfhost bundle
  `qa_target_desc_table.ax` is a build product regenerated in the snapshot
  (164 bundles), not committed.

## Files changed
- compiler/target/desc/mod.ax
- compiler/abi/table/mod.ax
- tests/run/target_desc/target_desc.test
- tests/run/target_desc/target_desc_oracle.py
- tests/run/target_desc/target_desc_probe.ax.in
- tests/selfhost/abi/gen_abi_tests.py
- tests/selfhost/abi/qa_target_desc_table.ax.in
- tests/selfhost/generated-files.txt
- .gitignore
- _workspaces/reports/T654-report.md

## Round 1 fix (QA FAIL round=0)
- Registered `tests/selfhost/abi/qa_target_desc_table.ax` via
  `tools/gen_selfhost_bundles.py` (generated-files.txt) plus the
  matching `.gitignore` bundle entry; generated bundle itself removed
  from the main tree (build product, regenerated in snapshot).
- harness_check.py: 1 problem, only pre-existing core.hooksPath=/dev/null.
- axiom0_parse_check on refreshed snapshot: AXIOM0-PARSE OK.

STATUS: COMPLETE round=1
