# T682 report — round 2

## Summary
`@cfg(...)` conditional compilation is implemented end to end: recursive
attribute grammar for combinators, closed-set predicate validation of every
arm (inactive included), pruning of items/members/fields/variants/statements
before name resolution, `--target` routing for every registered target,
`--sysroot`/`--target-sdk` routing into std discovery, target-parameterised
layout (`size_of<usize>()` is 4 under `--target wasm32`), and target
fingerprinting in the comptime cache key.

## What changed
- `compiler/syntax/ast.ax` / `parse.ax`: `AstAttrArg.args` nested list;
  `@cfg` arguments parse recursively (`all/any/not(key = "val")`) instead of
  as expressions, where `key = "val"` would be an assignment. Other
  attributes keep the existing grammar.
- `compiler/hir/cfg/mod.ax` (new): `CfgEnv`, evaluator for
  `target_arch/os/env/abi/endian/pointer_width/vendor/family/feature`,
  `profile`, `safety_profile`, `panic`, bare `debug_assertions`/`test`,
  `feature` (undeclared = invalid), and `all/any/not`. Every nested
  predicate is always visited, so an invalid predicate inside an inactive
  arm is reported (`AX_NAME_INVALID_CFG_PREDICATE`). Pruning filters items,
  impl/trait/extern members, struct fields, enum variants (and their struct
  fields) and block statements; children of a pruned node are still walked
  for validation.
- `compiler/diag/code.ax`: registered `AX_NAME_INVALID_CFG_PREDICATE` (216)
  in the frontend catalogue (name + default message).
- `compiler/driver/opts.ax`: canonical target-id table for all registered
  targets and aliases (`wasm32`, `aarch64-*`, `riscv64-linux`, …),
  `driver_target_pointer_bits`, `driver_target_canonical`; `--sysroot` and
  `--target-sdk` options. Native code generation for a non-x86-64 target is
  refused loudly (`AX_TARGET_UNSUPPORTED_OP`) instead of emitting x86-64
  code; check/inspect/interp accept every registered target.
- `compiler/driver/cross/mod.ax` (new): AXS-XCMP-014 valuation matrix
  (target id → `CfgEnv`) and the cache-key fingerprint. Computed locally
  rather than via `compiler.target.desc`, whose `u128` register tables the
  frozen axiom0 cannot lex (found by `axiom0_parse_check`).
- `compiler/driver/pipeline.ax`: ctx carries the `--target` name and
  debug-assertions flag; `run --interp` with a foreign target runs under
  the target-parameterised oracle instead of being refused.
- `compiler/driver/stages/frontend.ax`: prune at the end of the parse stage
  (before resolve); pointer width synced into the type interner;
  `--sysroot`/`--target-sdk` fall back as the std root; comptime cache key
  carries the canonical triple and target fingerprint.
- `compiler/types/types.ax` / `layout.ax` / `typeck.ax`:
  `TypeInterner.pointer_width_bits` (default 64); `usize`/`isize`/pointer/
  view/fn size+align, `str`/slice-view (2×pointer) and closure layout follow
  it; the width is carried across `thir_init` in `typeck_into`.
- Bundle generators: `compiler.hir.cfg` and `compiler.driver.cross` added
  to the driver FULL_MODULES (the complete axiomc bundle) and `hir.cfg` to
  the hir bundle.

## Tests
- `tests/run/cfg_target/select_os_linux.ax` — mutually exclusive definitions
  select the Linux arm (interp/native/native-O1).
- `tests/run/cfg_target/select_os_windows.ax` — same source, Windows arm
  under `--target x86_64-windows` (interp).
- `tests/run/cfg_target/combinators_fields_variants.ax` — all/any/not,
  gated field/variant/impl member/statement.
- `tests/run/cfg_target/wasm32_pointer_width.ax` — `size_of<usize>() == 4`
  and `@cfg(target_pointer_width = "32")` under `--target wasm32` (interp;
  no println: the oracle's `str` layout is host-shaped, noted below).
- `tests/ui/cfg/{unknown_key,bad_value,bare_shorthand,not_arity,inactive_invalid}_err.ax`
  — `AX_NAME_INVALID_CFG_PREDICATE`, including inside an inactive arm.

## Verification (snapshot build-snap-T682, Linux, -j2)
- Stage-3 build: FIXED-POINT (O1) OK.
- Targeted `axtest cfg_target ui/cfg`: TOTAL 24 PASS 24 FAIL 0.
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5.
- `tools/archcheck.py`: 516 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T682`: OK.
- `taskctl changes T682`: exit 0. Harness: only the pre-existing
  `core.hooksPath=/dev/null` environment problem.

## Round 2 (QA FAIL round=1: two stale driver tests)
- `tests/driver/default_target/default_target.py`: `run --target
  aarch64-linux` now expects `AX_TARGET_UNSUPPORTED_OP` (registered target,
  native codegen refused, program not started) instead of
  `AX_DRIVER_UNKNOWN_TARGET`. Intent kept: a target the host cannot run is
  refused loudly.
- `tests/selfhost/driver/gen_driver_tests.py`: the unknown-target cases in
  `qa_driver_cli_and_project` and `qa_driver_boundary_edges` used
  `aarch64-unknown-linux-gnu`, which is now a registered alias of
  `aarch64-linux`; they now use `sparc64-unknown-linux-gnu` (not registered)
  and the boundary case expects the new supported-target list verbatim.
  Intent kept: unknown targets are rejected with the exact message.
- Verification (snapshot, Linux, -j2): targeted
  `default_target qa_driver_light cfg_target ui/cfg` TOTAL 29 PASS 27
  FAIL 0 SKIP 2; `--no-cache qa_driver_light default_target/default_target`
  PASS 2 FAIL 0 SKIP 2; smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5;
  archcheck 516 files 0 violations; axiom0_parse_check OK.

## Not verified / limits
- Windows legs and the full taskgate are QA's gate; nothing here ran on
  Windows.
- Native code generation for non-x86-64 targets does not exist yet and is
  refused; hermetic sysroot contents are T683.
- The interpreter's value layout for `str`/slices is still host-shaped, so
  a wasm32 interp program printing a string trips `AX_UNSAFE_INTERP_UB` in
  std.io; const/layout evaluation is target-correct. Recorded here rather
  than hidden.
- `feature = "x"` has no declared-feature set wired from the manifest yet,
  so every package feature is currently invalid (per AXS-XCMP-013 an
  undeclared feature must be an error, never silently false).
- Match-arm and struct-literal field `@cfg` placement (AXS-XCMP-016 sites
  4/6) is not parsed yet; items, members, fields, variants, use decls and
  statements are.

## Files changed
- compiler/diag/code.ax
- compiler/driver/cross/mod.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/driver/stages/frontend.ax
- compiler/hir/cfg/mod.ax
- compiler/syntax/ast.ax
- compiler/syntax/parse.ax
- compiler/types/layout.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- tests/run/cfg_target/combinators_fields_variants.ax
- tests/run/cfg_target/select_os_linux.ax
- tests/run/cfg_target/select_os_windows.ax
- tests/run/cfg_target/wasm32_pointer_width.ax
- tests/driver/default_target/default_target.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/hir/gen_hir_tests.py
- tests/ui/cfg/bad_value_err.ax
- tests/ui/cfg/bare_shorthand_err.ax
- tests/ui/cfg/inactive_invalid_err.ax
- tests/ui/cfg/not_arity_err.ax
- tests/ui/cfg/unknown_key_err.ax
- _workspaces/reports/T682-report.md
- _workspaces/tasks/doing/T682-e16-8-cfg-predicate-evaluator-hir-pruning-cross-driver.md

STATUS: COMPLETE round=2
