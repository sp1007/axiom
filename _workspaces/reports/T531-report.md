# T531 report — E13.7 image overlay HIR/MIR oracle module-map (impl round 1)

## Summary

Implemented `image("name")` / `image_self()` end to end for the oracle path,
building on the existing dynamic-placement machinery (`@at(E)` with a
place-address intrinsic becomes a hidden runtime address function evaluated
per access / at bind time):

- **Types** (`compiler/types`): new builtin kinds `TY_BUILTIN_IMAGE=62`,
  `TY_BUILTIN_IMAGE_SELF=63`; intrinsic table 61 → 63 entries
  (`image: str>usize`, `image_self: >usize`, class TYPE_BUILTIN, unsuffixed),
  `str` token added to `intrinsic_type_matches`. Call checking: `image` takes
  exactly one non-empty string literal, `image_self` takes no arguments;
  violations report `AX_TYPE_INVALID_IMAGE_ARG` (352).
- **Diagnostics** (`compiler/diag/code.ax`, round 1 after architect unblock):
  allocated `AX_TYPE_INVALID_IMAGE_ARG = 352` and
  `AX_UNSAFE_AT_FOREIGN_PLACEMENT = 353` with `diag_code_name` entries and
  default messages; `compiler/types/check/calls.ax` and
  `compiler/types/check/items.ax` now emit the named constants instead of
  raw numbers.
- **HIR** (`compiler/hir/lower.ax`): `image`/`image_self` recognised as
  place-address intrinsics, so module-relative `@at(E)` becomes a dynamic
  placement (hidden runtime address fn), giving indirect overlay access in
  MIR + interp. Native `.data` slot emission stays T532.
- **Placement validation** (`compiler/types/check/items.ax`): static
  image-relative overlay with an initializer, or fn image-relative overlay
  with a body, reports `AX_UNSAFE_AT_FOREIGN_PLACEMENT` (353); constant RVA offset misaligned for the declared type reports the
  existing `AX_UNSAFE_MISALIGNED_AT`; defined-layout check already ran via
  `tc_check_addr_object_ex` (`AX_UNSAFE_INVALID_AT_LAYOUT`).
- **MIR** (`compiler/mir`): new rvalue `MIR_RVALUE_IMAGE_BASE=16`;
  `use_op` is a `MIR_CONST_STR` module name for `image("name")`, integer
  const 0 for `image_self()`; result `usize`.
- **Interp** (`compiler/interp`): `ProcessModuleMap` (arena-backed
  name/base triples in `InterpCtx`); `image_self()` resolves to
  `INTERP_FNCODE_BASE` so `fn_addr(f) - image_self()` is the deterministic
  RVA `INTERP_FNCODE_STRIDE * sym` (deliberate deviation from the spec
  default `0x140000000`, preserving the RVA identity). Foreign modules are
  registered pre-entry from the `AXIOM_INTERP_MODULES` environment
  (`name=0xBASE;name2=0xBASE`, hex with optional `0x`/`_` separators,
  malformed entries ignored, base 0 rejected, duplicates ignored). A
  pre-entry resolver scans every item's `addr_src` expression for
  `image("name")` and fails deterministically before placement binding /
  user code when a module is unregistered:
  `panic: AX_UNSAFE_MODULE_NOT_LOADED: module '<name>' is not loaded`,
  exit 101. Runtime `image("missing")` in a body fails the same way.
- **Tests**: `tests/ui/module_rel/{module_rel_positive,module_rel_negative}.ax`,
  `tests/run/module_rel_oracle/{module_rel_oracle,module_rel_missing}.ax`
  (interp mode, `// env: AXIOM_INTERP_MODULES=game.exe=0x180000000`).
  Tests declare `@intrinsic fn image(name: Str) -> usize { 0 }` /
  `@intrinsic fn image_self() -> usize { 0 }` locally, matching the
  `fn_addr`/`addr_of` precedent (no std declaration yet; `std/core/mem.ax`
  is outside paths).

Every new pointer binding carries an explicit type annotation (CI #318
lesson).

## Verification (snapshot `build-snap-T531`, Linux, python3, -j2)

- Round 0: `taskctl snapshot T531`; stage-3 build exit 0, FIXED-POINT OK
  sha256 `6666bebead60ebf7…`; `axtest --filter module_rel` TOTAL 4 PASS 3
  FAIL 1, the only failure being the five new-code diagnostics printing as
  `ERROR <unknown>` (the round-0 block).
- Round 1: snapshot refreshed (15 changed files incl. `compiler/diag/code.ax`,
  bundles regenerated); `AXIOM_AVAILABLE_RAM_MB=1200 python3
  tools/build_axiomc.py --stage 3 --out build` in `build-snap-T531` → exit 0,
  FIXED-POINT (O1) OK sha256 `d97b9756d3615121…` (7,962,776 bytes).
- Round 1 `axtest --compiler build/axiomc2 --exclude-requires
  axiom0-internal -j 2 --filter module_rel`: TOTAL 4 PASS 4 FAIL 0 — the
  negative UI test now matches `AX_TYPE_INVALID_IMAGE_ARG` ×3 and
  `AX_UNSAFE_AT_FOREIGN_PLACEMENT` ×2 by name.
- Oracle probe: `AXIOM_INTERP_MODULES=game.exe=0x180000000 axiomc2 run
  --interp tests/run/module_rel_oracle/module_rel_oracle.ax` →
  `1 1 1 1 1 | 42 7 100`, exit 0 (host fn call through overlay, @repr(C)
  static read/write across simulated module, self overlay,
  `fn_addr(main) - image_self()` RVA identity).
- Missing module: `axiomc2 run --interp
  tests/run/module_rel_oracle/module_rel_missing.ax` →
  `panic: AX_UNSAFE_MODULE_NOT_LOADED: module 'missing_mod.dll' is not loaded`,
  exit 101, user output never appears.
- `axtest --filter extern_overlay`: TOTAL 18 PASS 12 FAIL 0 SKIP 6
  (re-run round 1, same result).
- Round 1 `axtest --filter extern_overlay --filter diag`: TOTAL 102 PASS 81
  FAIL 8 SKIP 13; all 8 failures are selfhost diag bundles' native legs
  (`@link("kernel32")` unsupported on x86_64-linux), reproduced identically
  with the pre-T531 HEAD compiler — pre-existing platform failures, not
  caused by this change.
- `axtest --filter fixed_addr`: 4 FAIL, all link/conformance tests
  (`freestanding_fw`, `fixed_addr_coff_link`, `pinned_zero_with_others`,
  `link_hygiene`); `freestanding_fw` also fails with the pre-T531 main-tree
  compiler on Linux — pre-existing, not caused by this change.
- `axtest --smoke`: round 0 TOTAL 58 PASS 53 FAIL 0 SKIP 5; round 1
  TOTAL 59 PASS 54 FAIL 0 SKIP 5.
- `tools/archcheck.py`: 511 files scanned, 0 violations.
- `harness_check.py`: HARNESS OK.

## Notes / pre-existing issue found

- Overlay call dispatch in the oracle is name-dependent: a dynamic overlay
  named e.g. `game_add` over a target `host_add` fails with
  `AX_FFI_NOT_IN_ORACLE`, while short names (`tgt`/`ovl`, existing
  `overlay_dynamic_call` test) work. Reproduced with the pre-T531 compiler
  (`@addr(fn_addr(host_add))` probe), so it is not a T531 regression. The
  oracle test uses `tgt`/`ovl` names; the underlying bug deserves its own
  task.
- Struct-literal initializers of `@at` statics are not written by
  `interp_write_placed_init` (scalar/array/tuple only); the oracle test
  initialises host state in `main` instead. Pre-existing.

## Round 1 unblock

Round 0 was BLOCKED because codes 352/353 were not named in
`compiler/diag/code.ax`, outside the original task paths, so
`diag_code_name` returned `<unknown>` and the negative UI test could not
pass. The architect extended paths with `compiler/diag/code.ax` only; round 1
allocated both codes there with names/messages and replaced the raw numbers
at all five emission sites (three in `calls.ax`, two in `items.ax`). The
optional follow-ups from round 0 (`std/core/mem.ax` canonical declarations,
`compiler/driver/opts.ax` `--interp-module`, `compiler/own/unsafe.ax`
safe-to-observe) remain follow-ups; none blocks the current tests.

## Files changed

- compiler/diag/code.ax
- compiler/hir/lower.ax
- compiler/interp/exec/stmt.ax
- compiler/interp/interp.ax
- compiler/interp/value.ax
- compiler/mir/lower/control.ax
- compiler/mir/mir.ax
- compiler/types/check/calls.ax
- compiler/types/check/items.ax
- compiler/types/types.ax
- tests/run/module_rel_oracle/module_rel_missing.ax
- tests/run/module_rel_oracle/module_rel_oracle.ax
- tests/ui/module_rel/module_rel_negative.ax
- tests/ui/module_rel/module_rel_positive.ax

STATUS: COMPLETE round=1
