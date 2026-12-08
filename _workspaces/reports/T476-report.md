# T476 report — E12.5 TargetDesc feature hierarchy, `@target_feature` checking & call-site legality

## Summary
- **Feature table + DAG** (`compiler/hir/hir.ax`, SPEC-44 AXS-CPU-001/002): the 14 canonical x86-64 bits
  (`X64_FEAT_*`, baseline `sse|sse2` = `0x3`), `x64_expand_implied_features` (forward closure:
  `avx512f→avx2→avx→sse4.2→{sse4.1,popcnt}→ssse3→sse3→sse2→sse`, `fma→avx`, `bmi2→bmi1`),
  `x64_disable_dependent_features` (reverse closure, baseline kept), `x64_effective_features`,
  name lookup, CLI-list and attribute-list parsers, and `x64_intrinsic_required_features` (feature
  requirement of `@intrinsic` `std.arch.x86_64`-style names: `vfm*`→fma, `*512*`→avx512f, `vp*256`/`vperm*`/
  `vgather*`→avx2, `*256*`→avx, `crc32*`→sse4.2, `ptest*`/`pmulld*`→sse4.1, `popcnt*`, `lzcnt*`).
  The table lives in `hir` (the lowest layer every consumer — driver, hir, types, verify — may import); the
  task's `paths:` exclude `compiler/target/`.
- **CLI** (`compiler/driver/opts.ax`, AXS-CPU-003): `--target-feature=<list>` and `--target-features=<list>`;
  tokens `+f`, `-f`, `f` applied left to right from the baseline; an unknown token, an empty token or
  `-sse`/`-sse2` exits 2 with `axiom0: unknown target feature '<tok>' [AX_TARGET_UNKNOWN_FEATURE]`.
  `DriverOptions.target_features_mask` → `PipelineCtx.eff_target_features` → `Thir.session_target_features`.
- **Attribute lowering** (`compiler/hir/lower.ax`, AXS-CPU-010): `@target_feature("a,b")` on a fn item (free
  fn, method, trait method) sets `HirItem.target_features` (forward-closed) and `has_target_feature_attr`;
  unknown names, `-f` negation and `""` → `AX_TARGET_UNKNOWN_FEATURE`; on any non-fn item (struct, enum, const,
  static, type, trait, impl), on statements/fields, with no argument or a non-string argument →
  `AX_TARGET_INVALID_ATTRIBUTE`. An `impl`-level attribute is not propagated to the members.
- **Side table + signature** (`compiler/types/types.ax`, `check/items.ax`, `typeck.ax`; SPEC-04 AXS-EXT-022/032):
  `Thir.item_target_features` (`PtrU64Map`, the `TargetFeature` attribute side table) and
  `AxType.target_features` on `TY_FN` (hashed/compared in the interner, set by `intern_fn_ty_full` from the
  def item), so fn-item types of `@target_feature` fns are distinct types. `coerce` accepts fn-item → fn-pointer
  across differing masks when the signatures unify (legality is decided by the target-feature check);
  `verify_value_flows_into` mirrors that in the verifier.
- **Call-site legality** (`typeck_check_target_features`, AXS-CPU-011/012), run after typeck:
  a direct call / method call whose callee needs `req` (item mask or intrinsic mask, plus the callee fn type's
  mask) is legal when `req ⊆ effective_features(caller)` (session ∪ caller attribute, closed), or inside
  `unsafe { }` / an `unsafe fn`, or when every missing bit is proven by a dominating guard:
  `if is_x86_feature_detected("f") [&& …] { … }` (then-branch only), `if has_f() { … }`
  (`std.arch.detect.has_*` spelling, incl. `has_sse41`/`has_sse42`), a `while` condition, or an early-return
  guard statement `if !is_x86_feature_detected("f") { return …; }` covering the rest of its block.
  Otherwise `AX_TARGET_FEATURE_MISMATCH` at the call. Taking a `@target_feature` fn as a value (fn-pointer
  coercion) outside `unsafe` when its mask exceeds the session mask is `AX_TARGET_FEATURE_MISMATCH`.
  Closures: lexical — they keep the enclosing `unsafe` scope and fn features, but not detection guards (the
  closure may run outside the guarded region). Lifted closure items (`finish_closure_item`, symbols
  `0x40000000..0x50000000`) are skipped at top level because their body is the closure body already checked.
- **MIR verifier** (`verify_mir_target_features`): every `Call` terminator to a `const fn` whose `TY_FN` mask is
  not within `effective_features(func)` must be a call site typeck decided (recorded in
  `Thir.tf_allowed_spans`: all legal sites plus already-diagnosed ones), else `AX_TARGET_FEATURE_MISMATCH`.
  This keeps the backstop sound for re-verification after optimization passes (`opt/*` re-run `verify_mir`
  with dummy/other fn items).

## Decisions (for the architect)
1. Feature table placed in `compiler/hir/hir.ax` rather than `compiler/target/` (not in this task's paths and
   `target` sits above `types`/`verify`). A later task may move it to a `TargetDesc` in `compiler/target/` and
   re-export; the API names follow SPEC-44 (`expand_implied_features`, `disable_dependent_features`,
   `effective_features`).
2. Detection guards are recognised syntactically by callee name (`is_x86_feature_detected`, `has_<feat>`),
   as SPEC-44 AXS-CPU-011 rule 2 describes; T477 provides the real std functions, any fn with that name
   currently counts (BOOTSTRAP-SHORTCUT until T477 gives them lang-item identity).
3. Closures inherit `unsafe` and the enclosing fn's features but not detection guards (see above).
4. Intrinsic requirements are derived from the intrinsic's name (no per-intrinsic attribute exists yet);
   `std.arch.x86_64` intrinsics carrying an explicit `@target_feature` use the explicit mask.
5. MIR/LIR `target_features` fields (`MirBody`/`LirFunction`) are not added: the effective mask is derived
   from the fn item on demand; T478 (multiversion) / AXS-CPU-014 consumers can add the cache.

## Bootstrap notes
axiom0 (frozen) miscompiled or rejected several straightforward forms in the new typeck code (an
`(unsafe { (*e).f as usize }) == 0` operand inside an `&&` chain → stage-1 ICE `TypeInterner: invalid id 0`
in LIR lowering; a three-level `(*arg).literal.kind` read inside an `&&` chain in a recursive fn → same ICE;
a spurious `AX_MOVE_USE_AFTER_MOVE` on a `u32` local). The new code is written with typed locals and
early returns instead; found with a `-g` build of axiom0 under gdb.

## Tests
- `tests/ui/simd/target_feature/valid_calls_and_implications.ax` — implication closure, baseline, `&&` guard,
  `has_*` guard, early-return guard, `unsafe` block/fn, unsafe fn-ptr coercion, closures in unsafe and in a
  feature fn, guarded method call (accepted, no diagnostics).
- `unguarded_call_mismatch.ax` — unguarded call, partial mismatch, else branch, fn-ptr coercion without
  `unsafe`, unguarded method, guard on the wrong feature, call after the guarded scope, closure under a guard
  (each `AX_TARGET_FEATURE_MISMATCH`).
- `unknown_feature.ax` (`AX_TARGET_UNKNOWN_FEATURE`: unknown, `-avx2`, `""`), `invalid_attribute.ax`
  (`AX_TARGET_INVALID_ATTRIBUTE`: struct, enum, const, type, trait, no args, non-string arg).
- `cli_target_feature_enabled.ax`, `cli_target_feature_disable_dependent.ax` — `// flags: --target-feature=…`.
- `cli_target_feature.test` + `cli_target_feature_oracle.py` — CLI usage errors (exit 2), `--target-features`
  spelling, `+avx2,-avx` / `+avx2,-sse4.1` / `+fma` mismatch, and an end-to-end program run in the interpreter
  and natively at `-O0`/`-O1` with the exact exit code 32 compared.

Results in `build-snap-T476` (axiomc2, fixed point B==C OK): `ui/simd/target_feature` 7/7 PASS;
`archcheck.py`: 260 files, 0 violations. Full-suite numbers: see the Gate section below.

## Files changed
- compiler/diag/code.ax
- compiler/driver/mod.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/hir/mod.ax
- compiler/types/check/coercion.ax
- compiler/types/check/items.ax
- compiler/types/mod.ax
- compiler/types/typeck.ax
- compiler/types/types.ax
- compiler/verify/verifier.ax
- tests/ui/simd/target_feature/cli_target_feature.test
- tests/ui/simd/target_feature/cli_target_feature_oracle.py
- tests/ui/simd/target_feature/cli_target_feature_disable_dependent.ax
- tests/ui/simd/target_feature/cli_target_feature_enabled.ax
- tests/ui/simd/target_feature/invalid_attribute.ax
- tests/ui/simd/target_feature/unguarded_call_mismatch.ax
- tests/ui/simd/target_feature/unknown_feature.ax
- tests/ui/simd/target_feature/valid_calls_and_implications.ax
- tests/ui/simd/target_feature/qa_guard_soundness.ax
- tests/ui/simd/target_feature/qa_attr_forms_and_scopes.ax
- tests/ui/simd/target_feature/qa_invalid_positions.ax
- tests/ui/simd/target_feature/qa_generic_and_trait_callers.ax
- tests/ui/simd/target_feature/qa_trait_default_method_once.ax

## Gate
Run in `build-snap-T476` with `build/axiomc2.exe` (Stage-2 fixed point B==C OK, STAGE0-GUARD OK):
- `ui/simd/target_feature`: TOTAL 7 PASS 7 FAIL 0.
- Smoke set (`--smoke -j 2 --exclude-requires axiom0-internal`): TOTAL 58 PASS 58 FAIL 0.
- `archcheck.py`: 260 files scanned, 0 violations.
- The full suite was started but stopped on the coordinator's instruction (180-minute limit); it is left to
  the QA gate / periodic full run. Selfhost bundles were regenerated by `taskctl snapshot` and the Stage-1/2/3
  bootstrap over them succeeded.
- Note: while stopping the interrupted full-suite run, a `taskkill /IM python.exe` was issued in this
  session; if another agent's python process ended unexpectedly around that time, this is the cause.


## Round 1

Fixes for `_workspaces/reports/T476-qa.md` (round 0):

- **F1 (light driver bundle)** — `compiler/driver/opts.ax` no longer imports `compiler.hir`: it keeps only the raw
  `--target-feature(s)=<list>` string (`DriverOptions.target_features_str`, `has_explicit_target_features`; the
  `target_features_mask` field and `err_unknown_target_feature` are removed, including the `driver/mod.ax`
  re-export). `compiler/driver/pipeline.ax` (which already imports `compiler.hir`) parses it in
  `pipe_apply_target_features` at the start of `pipeline_stage_source`; a bad token sets the existing
  usage-error flag (`ctx.invalid_profile`, exit 2 on every command) and reports `AX_TARGET_UNKNOWN_FEATURE` with
  `unknown target feature '<tok>'`. No change to `tests/selfhost/driver/gen_driver_tests.py` is needed.
  Regression: `selfhost/driver/qa_driver_light.ax` (interp, native, native-O1) and `cli_target_feature.test`
  (exit 2 + code + token in the message).
- **F2 (trait default methods)** — `typeck_check_target_features` skips `tc_is_default_inst` items both at top
  level and among impl members; the default body is checked once as a member of its trait.
  Regression: `qa_trait_default_method_once.ax`.
- **N2 (data payload)** — not added: the driver/typeck diagnostic helpers used here carry no `data` entries; left
  as the follow-up QA proposed (T477/T478). N1 (name-based intrinsic requirements) stays a recorded decision for
  the architect.

Runs in `build-snap-T476` (refreshed snapshot, `axiomc2.exe` rebuilt, fixed point B==C OK):
- `ui/simd/target_feature` (12 tests incl. all `qa_*.ax`) + `selfhost/driver/qa_driver_light.ax` (3 modes):
  TOTAL 15 PASS 15 FAIL 0.
- Smoke set: TOTAL 57 PASS 57 FAIL 0.
- `selfhost/driver` group: TOTAL 9 PASS 9 FAIL 0.
- `archcheck.py`: 260 files scanned, 0 violations.

STATUS: COMPLETE round=1
