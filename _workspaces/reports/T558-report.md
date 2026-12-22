# T558 Report — E14.2: `@derive` provenance tracking, field/conflict/cycle checks & semantic re-verification

## Summary
Scope after unblock cycle 2 (ADR-0066): provenance on generated items, `AX_DERIVE_CONFLICT`, `AX_DERIVE_CYCLE` and
`AX_DERIVE_FIELD_BOUND` with the field rule of SPEC-61 AXS-RFL-021 §3. Derived bodies (T558b), conditional `Copy` of generic
instances (T558a), retiring the bootstrap POD shortcut (T558c) and std impls for primitives (T559a) are not part of it.

Delivered in rounds 0-2 and kept unchanged (details in the sections below):
- Diagnostic codes `AX_DERIVE_FIELD_BOUND` (344), `AX_DERIVE_CONFLICT` (345), `AX_DERIVE_CYCLE` (346) in `compiler/diag/code.ax`.
- `GenProvenanceId` / `GenProvenance` on `HirItem` (`compiler/hir/hir.ax`), attached by `compiler/hir/derive.ax` to every generated
  `impl` and its methods (wired in `compiler/hir/lower.ax`).
- `compiler/types/derive_check.ax`, called in Pass 1c (`compiler/types/check/items.ax`): conflicts, cycles, field bounds, with the
  primary span at the `@derive` argument and a secondary label at the member. One resolved-type walk for struct fields, tuple
  fields and enum payloads.
- Selfhost generators list the two new modules; `gen_verify_tests.py` keeps the T789 `stmt_cap` fix.

This attempt (all in `compiler/types/derive_check.ax` and `tests/ui/derive`), see "Attempt after unblock cycle 2":
1. The field rule is the fixed table of AXS-RFL-021 §3, widened by explicit impls except for `Copy`.
2. Generic instances are decided by their resolved members only; one set of checked types per derive argument; no depth limit.
   The exponential time is gone (71.5 s -> 0.13 s at depth 26).
3. `qa_copy_generic_instance_move_err.ax` carries `// xfail: T558a ...`; `type_is_copy` is untouched.
4. `dc_is_bootstrap_copy_pod` is marked `BOOTSTRAP-SHORTCUT (T558 -> retired by T558c)`.

## Attempt after unblock cycle 2 (round=0 of the new scope)

### 1. Field rule (`dc_table`, `dc_type_satisfies_trait`)
- `dc_table` gives, per trait class (`Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash`) and resolved type kind, the answer of the
  table: integers 8-128 bits (`i128`/`u128` included), `isize`/`usize`, `bool`, `char`, `()`, `never`: all six. `f16`/`f32`/`f64`:
  `Copy`, `Clone`, `PartialEq` only. `Str`: all six (ADR-0066 D1 note a for `Copy`). Raw pointers: all but `Ord`, `Hash`. Function
  pointers, `view<T>`, `view<[T]>`: `Copy`, `Clone` only. `Vector`/`Mask`: `Copy`, `Clone`, `PartialEq`; `Eq`/`Hash` for masks and
  integer lanes; never `Ord`. Type parameters, error types and inference variables: accepted. Arrays, tuples, structs, enums:
  walked. Every other kind (`mut_view`, closures, coroutines, a bare slice, built-in function kinds) answers no: the old
  fall-through that accepted everything that is not a struct or enum is gone.
- Where the table says no and the trait is not `Copy`, `dc_explicit_impl_ok` looks for an explicit (not generated, not negative)
  impl of the derived trait whose self type matches the resolved type, and checks its generic bounds and `where` clause. A matching
  negative impl answers no.
- Struct/enum: deriving the trait without type arguments -> yes (checked at its own `@derive`); a generic instance of a deriving
  type -> its resolved members (`fields` / `variant_fields`), the type arguments are not checked on their own; otherwise an
  explicit impl including its bounds (this also counts for `Copy`, as the table row "derived or manual impl" says); then the
  bootstrap POD names and `@repr(C)` unions for `Copy` as before.

Decisions taken (recorded here as the task asked):
- **Trait identity.** The derived trait is the trait path of the generated impl of the definition being checked
  (`dc_generated_trait_sym`). An impl or bound names it when both symbols are resolved and equal; when either symbol is 0 the
  names are compared (as the solver and the conflict check do). So a local `trait Eq` and std's `Eq` are no longer mixed up.
- **Bounds on the derived trait use this same rule, not the solver.** `impl<T: Eq> Eq for Holder<T>` with `T = Wrap<NoEq>`
  checks `Wrap<NoEq>` by the field rule. Reason: the generated impls have no `T: Trait` bound yet (`impl Eq for Wrap`, T558b), so
  the solver accepts every instance of a deriving generic. Calling `satisfies_bound` for the widening would have accepted
  `(Wrap<NoEq>, i32)` through std's `impl<A: Eq, B: Eq> Eq for (A, B)`, which round 2 rejected. Bounds on any other trait go to
  `satisfies_bound` with the bound's own path. The task text suggested `satisfies_bound` with the generated impl's `trait_path`;
  that path is used to identify the trait, and the solver only for the other bounds, for the reason above.
- **Impl matching and argument deduction** are done by `dc_match_impl_self`, the same structural rule as the solver's private
  `pattern_ty_matches_target` (that function and `get_impl_deduced_generic_arg` are not exported and `compiler/traits` is outside
  this task's paths). Unlike the solver it also binds a parameter at the top (`impl<T: X> Eq for T`). When an impl has no
  resolved self type, `type_matches_impl_self_exact` (exported) decides the match and the bounds of undeducible parameters are not
  constrained, as in the solver.
- **Arrays and tuples** satisfy the trait when every element does; if an element fails and the trait is not `Copy`, an explicit
  impl for the whole array/tuple type is the widening (e.g. `impl Eq for (f32, i32)`).
- **Known consequence (T559a):** a bound on a trait *other* than the derived one is decided by the solver, which still lacks std
  impls for floats, `i128`/`u128` and `Str`. Example: a manual `impl<T: Ord> Eq for H<T>` with `T = i128` is not accepted although
  the table accepts `i128` for `Ord`. T559a adds those impls (ADR-0066 D1 rule 5). No existing program is affected (sweep below).

### 2. Linear walk, no depth limit
- `DcCx.seen` (heap buffer reused across derive arguments, freed at the end of `typeck_check_derives`) holds the
  struct/enum/array/tuple type ids already checked or in progress for the current derive argument. A type found there answers yes
  (in progress = by-value recursion, which is `AX_DERIVE_CYCLE`, or recursion behind a pointer, which adds no requirement).
- Soundness with widening: a failure no longer always ends the walk (an explicit impl may rescue an array/tuple, or the next impl
  is tried, or the next member is checked). Every such place first truncates `seen` back to its length before the failed
  sub-walk, so no type whose answer depended on the failure stays marked. Test `table_explicit_impl_ok.ax`
  (`((f32, i32), f32)` with `impl Eq for (f32, i32)`: the second `f32` is still rejected) covers this.
- `DC_MAX_TYPE_DEPTH` (which accepted silently at depth 64), the `DcTypePath` list and the "arguments first, then members"
  double check are removed.
- The cycle walk in the same file had the same shape (a path stack of 32 entries, depth limit 16, exponential on DAGs of
  deriving types, and it accepted longer cycles silently). It now uses the same set as an explored-definitions set: a definition
  explored from the root either is on the current walk or did not lead back to the root, so it is explored once. A 20-definition
  by-value cycle was accepted with no diagnostic before and is now `AX_DERIVE_CYCLE` on each definition (`cycle_long_err.ax`).

Timings, `axiomc2 check` (no other heavy process running; before = round-2 compiler sha256 `5de1dc33bb0c0614`, after = this build
`bf978be7ca48177c`; files: `enum X { A, B(W<W<...NC>>) }` with `@derive(Copy) struct W<T> { v: T }`, and
`P<T> { a: T, b: T }`):

| program | before | after |
|---|---|---|
| `W` depth 16, invalid | 0.23 s | 0.12 s |
| `W` depth 20, invalid | 1.25 s | 0.12 s |
| `W` depth 24, invalid | 18.28 s | 0.11 s |
| `W` depth 26, invalid | 71.47 s | 0.13 s |
| `W` depth 40, invalid | > 120 s (killed) | 0.11 s |
| `W` depth 40, valid | 0.12 s | 0.11 s |
| `P` depth 20, invalid | 1.22 s | 0.14 s |
| `P` depth 24, invalid | 17.97 s | 0.11 s |
| `P` depth 24, valid | 0.12 s | 0.11 s |
| chain of 24 deriving structs `Dn { a: Dn-1, b: Dn-1 }` (cycle walk) | 1.64 s | 0.12 s |
| `tests/ui/derive/perf_nested_{w40,p24}_{ok,err}.ax` (Copy and Eq) | - | 0.09-0.33 s |

The four `perf_nested_*` tests are committed with `timeout: 10`, so an exponential regression fails the suite.

### 3-4. xfail and shortcut comment
- `tests/ui/derive/qa_copy_generic_instance_move_err.ax`: second line `// xfail: T558a derive(Copy) generic instance holding a
  non-Copy value is Copy`. It runs as XFAIL. `compiler/types/types.ax` is not edited.
- `dc_is_bootstrap_copy_pod`: `// BOOTSTRAP-SHORTCUT (T558 -> retired by T558c): ...`.

### Tests added in this attempt (`tests/ui/derive/`)
- `table_copy_clone_err.ax`: `mut_view` under `Copy` (field, payload) and `Clone` (field, payload, nested); a local `Copy` marker.
- `table_partial_eq_err.ax`: fn pointer, `view<T>`, `view<[T]>`, `mut_view` under `PartialEq`, each as field and payload.
- `table_eq_err.ax`: `f16`, `f32`, `f64`, fn pointer, `view<T>`, `view<[T]>`, `mut_view`, float `Vector` as field and payload, plus
  a float through `Wrap<f64>` and through a tuple field.
- `table_ord_err.ax`: floats, `*const`, `*mut`, fn pointer, views, `mut_view`, integer `Vector`, `Mask` (enum payloads).
- `table_hash_err.ax`: floats, both raw pointers, fn pointer, views, `mut_view`, float `Vector` (payloads); integer `Vector` and
  `Mask` accepted.
- `table_yes_ok.ax`: every "yes" class for each trait, including `i128`/`u128`, `Str`, `PartialEq` over floats (struct form for
  `Copy`, `Eq` and float `PartialEq`, enum form for the others).
- `table_explicit_impl_ok.ax`: the explicit-impl exception (`impl Eq for f64`, for a fn pointer, for `(f32, i32)`), its limits
  (another float, a float next to the rescued tuple) and `Copy` not widened by `impl Copy for mut_view<i32>`.
- `generic_instance_members_err.ax`: instances decided by members through a bounded tuple impl and through `impl<T: Eq> Eq for
  Holder<T>`; `Ptr<NoEq>` with `T` behind a pointer accepted.
- `cycle_long_err.ax`: 20-definition by-value cycle.
- `perf_nested_w40_ok.ax`, `perf_nested_w40_err.ax`, `perf_nested_p24_ok.ax`, `perf_nested_p24_err.ax`: the linear-cost shapes of
  the acceptance list, valid and invalid.

Extra codes in the new tests that come from the generated bodies and disappear with T558b: `AX_TYPE_RETURN` (`Clone` on an enum or
on a `mut_view` field), `AX_TYPE_UNKNOWN_FIELD` (`Clone` struct with a `mut_view` field), `AX_TYPE_OPERATOR` (`PartialEq` struct
with a fn-pointer or `view<[T]>` field). Where no body can compile yet (`Ord`, `Hash`, `Clone`) the enum form is used, as the task
allows. `Copy` and `Eq` tests use local marker traits, so the `Clone` / `PartialEq` supertrait obligations do not add
`AX_TRAIT_UNSATISFIED_BOUND`.

### Found, not changed
- A polymorphically recursive type (`enum L<T> { Nil, Cons(T, *const L<(T, T)>) }`) hangs `check` with or without `@derive`, on
  HEAD as well (killed after 30 s). Not in the derive check: the derive walk only reads types that already exist.

### Verification (snapshot `build-snap-T558/`, HEAD `f809491` + T558)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T558`: 47 generators, 163 bundle files, refreshed after the last
  source edit and again after the last test edit.
- `python tools/build_axiomc.py --out build` (log `_workspaces/T558_r3_build.log`): `STAGE1 OK` (peak commit 4261.8 MB),
  `SEED-A (O1) OK`, `STAGE2 (O1) OK`, `STAGE3 (O1) OK`, `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) ==
  bf978be7ca48177c...`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. The first attempt failed in stage 1 on a struct literal inside an
  `if` condition, which the frozen axiom0 parser does not accept; rewritten with a `let`.
- `axtest --no-cache -j 2 ui/derive mir/derive`: `TOTAL 38 PASS 37 FAIL 0 SKIP 0 XFAIL 1` (the XFAIL is the T558a repro).
- `axtest --no-cache -j 2` on `ui/derive mir/derive run/trait2 ui/copy_drop ui/reflect ui/typeck typeck/ run/parity/traits
  run/enum_payload_mixed run/enum_struct_variant run/agg_self_assign run/comptime_native run/native_const conformance/p13
  link/objdump_validate run/simd typeck/simd` (log `_workspaces/T558_r3_suite.log`): `TOTAL 630 PASS 625 FAIL 0 SKIP 4 XFAIL 1`,
  `WEAK-NATIVE 10`. The 4 SKIPs are the `native-after: T472` SIMD selector tests; the 10 WEAK-NATIVE are the same
  `run/trait2` files as in round 2.
- `axtest --smoke --no-cache -j 2`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 1` (log `_workspaces/T558_r3_smoke.log`).
- `axtest --no-cache -j 2` on `selfhost/{typeck,typeck_traits,hir,resolve_hir,lir,mir,opt,verify,drop,own_mir_verify,interp_opt}`
  (bundles include `compiler/types/derive_check.ax`): `TOTAL 63 PASS 62 FAIL 0 SKIP 1 XFAIL 0`, `WEAK-NATIVE 0`; the SKIP is
  `selfhost/drop/drop_oracle.test` (`requires: axiom0-internal`). Log `_workspaces/T558_r3_selfhost.log`.
- False-positive sweep (`axiomc2 check` on every `.ax` file under `tests/` (selfhost excluded), `examples/` and `std/` that contains
  `@derive(`, comparing the `AX_DERIVE_*` diagnostics with the file's `//~` annotations): `FILES 463 MISMATCH 0`, no crash, no
  timeout; 28 files expect `AX_DERIVE_*` and get exactly those (log `_workspaces/T558_r3_sweep.log`). Slowest file
  `tests/encode/axiom/gnu_as_vectors.ax` (35,886 lines): 10.8 s, 14.4 s with the round-2 compiler.
- `python tools/archcheck.py`: `279 files scanned, 0 violations`.
- `taskctl.py changes T558`: every changed file under the task's paths is listed below.
- Not run here: the complete `taskgate.py` selection, `memgate`, `selfhost/backend`, `selfhost/driver`, `selfhost/stage1` (the
  gate runs them).

# History of the earlier rounds (scope before ADR-0066)

## Round 0: design notes & decisions
- **Preserved existing parse-time synthesis (`compiler/syntax/parse.ax`):** `parse.ax` is outside T558's `paths:` and already synthesizes `impl <Trait> for <Type>` items with `span == derive_span`. `hir_attach_derive_provenance` matches those items deterministically by target definition, trait name, and span containment, attaching `GenProvenanceId` / `GenProvenance` before impl members are cloned to the top-level list so they undergo full Pass 1b/1c/2 type checking, ownership/capability checking, drop elaboration, and MIR verification.
- **`BOOTSTRAP-SHORTCUT` in `compiler/types/derive_check.ax`:** Three legacy compiler-internal POD structs outside T558's `paths:` (`compiler.source.span.Span`, `compiler.kernel.id.TypeId`, `compiler.mir.mir.MirBbId`) are embedded inside `@derive(Copy)` compiler structs without carrying `@derive(Copy)` themselves. `dc_is_bootstrap_copy_pod` recognizes them by exact `(module_path, name)` so user structs with the same names remain strictly rejected with `AX_DERIVE_FIELD_BOUND`.
- **`TY_STR` in `derive_check.ax`:** Note that `type_is_copy` in `compiler/types/types.ax:1365` actually returns `false` for `TY_STR`. Per coordinator direction, `dc_type_is_copy_strict` in `compiler/types/derive_check.ax` now allows `TY_STR` for `@derive(Copy)` so existing tests (`tests/run/native_const/qa_table_str_empty_and_multitables.ax` and `link/objdump_validate.test`) continue to pass, and `tests/ui/derive/field_bound_copy_err.ax` tests `BadWrapper { inner: NonCopy }`. (`dc_type_satisfies_trait` also allows `TY_STR` for `Clone`/`Eq`/`PartialEq`/`Ord`/`Hash`/`Debug`.)
- **No duplication of T454c:** `@derive(Copy)` + language `impl Drop` -> `AX_DERIVE_UNSUPPORTED_ITEM` remains solely in `tc_check_derive_copy_with_drop`.

## Round 0 verification (snapshot `build-snap-T558/`)
- **Selfhost bundles:** `47 generator(s), 163 file(s)` regenerated cleanly.
- **Stage-3 build (`python tools/build_axiomc.py --stage 3 --out build`):**
  - `STAGE1 OK: axiomc1.exe` (`sha256=8cb152bdcf4e6de7`)
  - `SEED-A (O1) OK: axiomc_A.exe` (`sha256=f2305cb98e41aa9f`)
  - `STAGE2 (O1) OK: axiomc2.exe` (`sha256=f2305cb98e41aa9f`)
  - `STAGE3 (O1) OK: axiomc3.exe` (`sha256=f2305cb98e41aa9f`)
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == f2305cb98e41aa9f139951a6f46409c9fa592d5a732d195a7cba755c74addb25`
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical)
  - `BUILD-AXIOMC OK: build-snap-T558\build\axiomc2.exe`
- **Targeted `axtest.py` (`--compiler build/axiomc2.exe --exclude-requires axiom0-internal`):**
  - `ui/derive`, `mir/derive`, `run/native_const/qa_table_str_empty_and_multitables.ax`, `link/objdump_validate.test`: `TOTAL 12 PASS 12 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
  - `run/parity/traits`: `13/13 PASS` (including `derive_two_types.ax` `[interp]`, `[native]`, `[native-O1]`, `0 WEAK-NATIVE`).
  - `run/trait2`: `27/27 PASS` (including `test_derive.ax` `[interp]`, `[native]`, `[native-O1]`, `0 WEAK-NATIVE`).
  - `ui/copy_drop`: `7/7 PASS` (including `derive_copy_with_drop.ax`).
  - `ui/reflect`: `3/3 PASS`.
- **Smoke suite (`--smoke`):** `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 1`).
- **`tools/archcheck.py`:** `archcheck: 279 files scanned, 0 violations`.
- **`harness_check.py`:** `HARNESS OK`.
- Full `taskgate.py` intentionally deferred to QA per `AGENTS.md` `impl` vs `qa` rule.

## Round 1 (QA Round 0 fixes)
Addressed all 3 QA Round 0 findings cleanly:
1. **Finding 1 — CRLF line endings in 14 modified Python selfhost generator files:** Converted `tests/selfhost/bundle_common.py` and all 13 modified `tests/selfhost/*/gen_*_tests.py` files from CRLF to LF (`0` CR bytes remaining in all 14). Verified `selfhost/stage1/qa_stage1_oracle_diff_diag.test` and `selfhost/interp_opt/qa_t441_hermetic_prelude_mir_bounds.test` both PASS.
2. **Finding 2 — `AX_DERIVE_FIELD_BOUND` false positive on `compiler.kernel.id.*`:** Audited `compiler/kernel/id.ax` and extended `dc_is_bootstrap_copy_pod` in `compiler/types/derive_check.ax` to recognize all 5 POD ID newtypes in `compiler.kernel.id` (`StrId`, `FileId`, `NodeId`, `SymbolId`, `TypeId`) alongside `compiler.source.span.Span` and `compiler.mir.mir.MirBbId`. Verified `selfhost/opt/qa_opt_pipeline.ax` and `selfhost/opt/qa_opt_unit.ax` PASS in `interp`, `native`, and `native-O1`.
3. **Finding 3 — `selfhost/verify/qa_verify_mir.ax` exit 508:** Root cause was a stale cached `st1_ptr` in `tests/selfhost/verify/harness_verify_mir.ax.in:934`: after T789 lowered `mir_bb_push_stmt`'s initial `stmt_cap` from `8` to `2` in `compiler/mir/mir.ax`, regenerating the bundle caused test 5f's pushes (`lines 906-907`) to reallocate `bb0.stmts`, so `(*st1_ptr).place.drop_flag = 1u32` wrote to the abandoned buffer instead of `(*bb0).stmts[1]`. Because `harness_verify_mir.ax.in` is outside T558's `paths:` and `compiler/mir/mir.ax` must keep T789's optimization, patched the template substitution inside `tests/selfhost/verify/gen_verify_tests.py` to write `(*mir_stmt_at((*bb0).stmts, 1)).place.drop_flag = 1u32;`. Verified `selfhost/verify/qa_verify_mir.ax` PASSes in `interp`, `native`, and `native-O1`.

### Round 1 Verification (snapshot `build-snap-T558/`)
- **Snapshot refresh:** `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T558` → `47 generator(s), 163 file(s)` regenerated cleanly.
- **Stage-3 rebuild (`python tools/build_axiomc.py --stage 3 --out build`):**
  - `STAGE1 OK: axiomc1.exe` (`sha256=11e5b2ab46b28ad0`)
  - `SEED-A (O1) OK: axiomc_A.exe` (`sha256=72fe6cc40acb0865`)
  - `STAGE2 (O1) OK: axiomc2.exe` (`sha256=72fe6cc40acb0865`)
  - `STAGE3 (O1) OK: axiomc3.exe` (`sha256=72fe6cc40acb0865`)
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 72fe6cc40acb0865b00bcf6363c69689e587a3a52e5adee38f48d5f96e75f938`
  - `STAGE0-GUARD OK` (6 smoke programs byte-identical)
- **Targeted `axtest.py` (`--compiler build/axiomc2.exe --exclude-requires axiom0-internal`):**
  - `selfhost/stage1/qa_stage1_oracle_diff_diag.test`, `selfhost/interp_opt/qa_t441_hermetic_prelude_mir_bounds.test`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/opt/qa_opt_unit.ax`, `selfhost/verify/qa_verify_mir.ax`, `ui/derive`, `mir/derive`: `TOTAL 19 PASS 19 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
  - `selfhost/stage1/stage1_bootstrap.test` (`--timeout-scale 6`): `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (`8m23s`, `WEAK-NATIVE 0`).
- **`tools/archcheck.py`:** `archcheck: 279 files scanned, 0 violations`.
- **`taskctl.py changes T558`:** exit 0, 0 `REFUSED` lines.
- **`harness_check.py`:** `HARNESS OK`.

## Round 2 (QA Round 1 fix)
**Finding 1 (blocking): enum payloads that are not a plainly named struct/enum were never checked.** Fixed at the cause in `compiler/types/derive_check.ax`:
- The enum branch no longer looks payloads up by HIR name. Struct fields, tuple-struct fields and variant payloads (tuple and named) all go through one path, `dc_check_member_list` -> `dc_type_satisfies_trait`, on the resolved `TypeId`s (`AxType.fields` / `AxType.variant_fields`). There is no array or tuple special case; type aliases are covered for the same reason.
- The separate Copy predicate (`dc_type_is_copy_strict`) was merged into `dc_type_satisfies_trait`, so all checked traits (`Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash`: every trait `parse.ax` can synthesize) share one walk.

Same-class gaps closed by the shared path:
- Tuple structs (`struct S(i32, [2]NonCopy)`) were not checked at all, because only `struct_fields` was walked. They are now, for both field bounds and `AX_DERIVE_CYCLE`.
- Generic instances: `Wrap<NonCopy>` of a derived `Wrap<T>` is rejected when a type argument that fails the trait is stored by value. `Handle<T> { raw: *const T }` stays valid for any `T`. For a manual conditional impl (`impl<T: Eq> Eq for Holder<T>`) the trait solver (`satisfies_bound`) decides, including the impl's bounds.
- `mut_view<T>` is not `Copy` (it was accepted by a fall-through; `type_is_copy` already says no).

Diagnostics: primary span at the `@derive` argument as before. The secondary label is at the field name for named members, and at the payload type itself for unnamed members (it was the whole variant), so the failing one of several payloads is identified.

`typeck_check_derives` takes one more parameter, `db` (needed by `satisfies_bound`); its only caller is in `check/items.ax`.

### QA non-blocking notes
- **`Str` accepted by `@derive(Copy)`:** kept. `Str` is a pointer/length pair without `Drop`, and existing passing tests derive `Copy` on structs and enums holding it. Changing `type_is_copy` for `TY_STR` affects ownership of every program, so it belongs in its own task.
- **`BOOTSTRAP-SHORTCUT` without a retiring task:** still open. The fix is adding `@derive(Copy)` in `compiler/source/span.ax`, `compiler/kernel/id.ax` and in `compiler/mir/mir.ax`; the first two are outside this task's `paths:`, and I cannot create board tasks. The orchestrator should file it; the code comment then needs that task id.
- **Own UI tests did not assert the label:** addressed by `provenance_enum_payload.test` and `provenance_enum_named_field.test`.

### Found, not changed (exist without this task's code; now owned by T558a and T558b, ADR-0066)
- `type_is_copy` (`compiler/types/types.ax`) treats any instance of a `@derive(Copy)` generic as Copy, so for `@derive(Copy) struct W<T> { v: T }` a `W<NonCopy>` value can be used twice without `AX_MOVE_USE_AFTER_MOVE` (reproduced with `check`, exit 0). This is an ownership soundness gap and needs its own task.
- `parse.ax` synthesizes field-less bodies for enums and tuple structs: a derived `PartialEq` on `enum E { A, B }` returns `true` for `A` vs `B` (reproduced natively), and a derived `Clone` on an enum fails with `AX_TYPE_RETURN`. `parse.ax` is outside `paths:`; T559 is the task that replaces these bodies. `enum_payload_all_traits_err.ax` expects that extra `AX_TYPE_RETURN`, so T559 must drop the annotation when it fixes the body.

### Tests added
- `enum_payload_compound_err.ax`: tuple, nested array/tuple, second payload, named array/tuple field, `mut_view`, tuple struct, generic instances, generic owner.
- `enum_payload_all_traits_err.ax`: `Eq`, `PartialEq`, `Hash`, `Ord`, `Clone`.
- `enum_payload_generic_impl_err.ax`: conditional manual impl, accepted and rejected.
- `enum_payload_ok.ax`: 16 valid payload shapes plus generic and tuple-struct cases, no diagnostics expected.
- `cycle_tuple_err.ax`, and the two provenance `.test` files. All six QA tests are kept.

### Round 2 verification (snapshot `build-snap-T558/`, HEAD `24346ae5` + T558)
- `build_axiomc.py --out build`: `FIXED-POINT (O1) OK`, sha256 `5de1dc33bb0c0614` (B == C), `STAGE0-GUARD OK`. Log `_workspaces/T558_r2_build.log`. The first attempt failed in stage 1 on a moved `str` in my new code; that was fixed and rebuilt. Only test files changed after the successful build.
- False-positive sweep: `axiomc2 check` on all 446 non-selfhost `.ax` files under `tests/`, `examples/` and `std/` that contain `@derive(`: `AX_DERIVE_*` appears only in the 15 files that expect it, no timeouts. Log `_workspaces/T558_r2_sweep.log`.
- `axtest --no-cache -j 2` on `ui/derive mir/derive run/trait2 ui/copy_drop ui/reflect ui/typeck typeck/ run/parity/traits run/enum_payload_mixed run/enum_struct_variant run/agg_self_assign run/comptime_native run/native_const conformance/p13 link/objdump_validate`: `TOTAL 459 PASS 455 FAIL 0 SKIP 4 XFAIL 0`, `WEAK-NATIVE 10`. Log `_workspaces/T558_r2_suite.log`.
- `axtest --smoke --no-cache`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0`, `WEAK-NATIVE 0`.
- `axtest --no-cache -j 2` on `selfhost/{typeck,typeck_traits,hir,resolve_hir,lir,mir,opt,verify,drop,own_mir_verify,interp_opt}`: `TOTAL 63 PASS 62 FAIL 0 SKIP 1 XFAIL 0`, `WEAK-NATIVE 0`. Log `_workspaces/T558_r2_selfhost.log`. (`qa_opt_unit`, `qa_opt_pipeline` and `qa_verify_mir`, the Round 0 findings, are in this set.)
- `archcheck`: 279 files scanned, 0 violations.
- Not run: the full `taskgate.py` selection and `memgate` (left to the gate), and the `selfhost/backend`, `selfhost/driver` and `selfhost/stage1` groups.

## Files changed
- compiler/diag/code.ax
- compiler/hir/derive.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/hir/mod.ax
- compiler/types/check/items.ax
- compiler/types/derive_check.ax
- compiler/types/mod.ax
- tests/mir/derive/derive_mir_verify.ax
- tests/mir/derive/derive_mir_verify.test
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/bundle_common.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/drop/gen_drop_tests.py
- tests/selfhost/hir/gen_hir_tests.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/selfhost/lir/gen_lir_tests.py
- tests/selfhost/mir/gen_mir_tests.py
- tests/selfhost/opt/gen_opt_tests.py
- tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py
- tests/selfhost/resolve_hir/gen_resolve_hir_tests.py
- tests/selfhost/typeck/gen_typeck_tests.py
- tests/selfhost/typeck_traits/gen_typeck_traits_tests.py
- tests/selfhost/verify/gen_verify_tests.py
- tests/ui/derive/conflict_dup_err.ax
- tests/ui/derive/conflict_manual_impl_err.ax
- tests/ui/derive/cycle_err.ax
- tests/ui/derive/cycle_long_err.ax
- tests/ui/derive/cycle_tuple_err.ax
- tests/ui/derive/derive_ok.ax
- tests/ui/derive/enum_payload_all_traits_err.ax
- tests/ui/derive/enum_payload_compound_err.ax
- tests/ui/derive/enum_payload_generic_impl_err.ax
- tests/ui/derive/enum_payload_ok.ax
- tests/ui/derive/field_bound_copy_err.ax
- tests/ui/derive/field_bound_enum_err.ax
- tests/ui/derive/field_bound_eq_err.ax
- tests/ui/derive/generic_instance_members_err.ax
- tests/ui/derive/perf_nested_p24_err.ax
- tests/ui/derive/perf_nested_p24_ok.ax
- tests/ui/derive/perf_nested_w40_err.ax
- tests/ui/derive/perf_nested_w40_ok.ax
- tests/ui/derive/provenance_enum_named_field.test
- tests/ui/derive/provenance_enum_payload.test
- tests/ui/derive/qa_copy_generic_instance_move_err.ax
- tests/ui/derive/qa_cycle_array_err.ax
- tests/ui/derive/qa_enum_alias_multi_payload_err.ax
- tests/ui/derive/qa_enum_array_payload_err.ax
- tests/ui/derive/qa_float_not_eq_err.ax
- tests/ui/derive/qa_float_not_ord_enum_err.ax
- tests/ui/derive/qa_provenance_label.test
- tests/ui/derive/qa_provenance_label_enum.test
- tests/ui/derive/qa_tuple_field_bound_err.ax
- tests/ui/derive/qa_user_pod_name_err.ax
- tests/ui/derive/table_copy_clone_err.ax
- tests/ui/derive/table_eq_err.ax
- tests/ui/derive/table_explicit_impl_ok.ax
- tests/ui/derive/table_hash_err.ax
- tests/ui/derive/table_ord_err.ax
- tests/ui/derive/table_partial_eq_err.ax
- tests/ui/derive/table_yes_ok.ax

STATUS: COMPLETE round=0
