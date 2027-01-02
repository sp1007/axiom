# T558h QA

## Round 0

### Environment & Snapshot
- Snapshot: `build-snap-T558h` on HEAD `8301481cd416` (`T799v`) + exactly T558h's 18 changed files (`git status --short`: 6 modified compiler files, 1 new compiler file `compiler/types/check/impl_bounds.ax`, 1 report, 2 `tests/run/impl_bounds/` files, 8 `tests/ui/impl_bounds/` files).
- Main working tree was NOT built or tested. No files committed, pushed, or moved; `docs/` and `bootstrap/axiom0/` untouched.
- Compiler under test: `D:/projects/compiler/axiom/build-snap-T558h/build/axiomc2.exe` (`sha256=5ea27b170f6274051822cddaff6212ef92dd3b356a076e67663e04ef0d9199dc`, 8506368 bytes).

### Gate Checks & Evidence
1. **`taskctl.py changes T558h`**: exit 0; clean, 18 staged files (17 implementation/test files + `_workspaces/reports/T558h-report.md`), no `REFUSED`.
2. **`harness_check.py`**: 0 problems for T558h (2 pre-existing unrelated problems: `T559y: no Acceptance section`, `T559z: no Acceptance section`).
3. **`tools/axiom0_parse_check.py --root build-snap-T558h`**: exit 0 — `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`.
4. **Stage-3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3` in `build-snap-T558h`)**: exit 0 — `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 5ea27b170f6274051822cddaff6212ef92dd3b356a076e67663e04ef0d9199dc` (8506368 bytes). (Used main checkout's lock script because snapshot does not contain `_workspaces/artifacts/BUILD-LOCK` parent dir.)
5. **`tools/taskgate.py --task T558h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir d:\projects\compiler\axiom\.axtest-cache --json-out d:\projects\compiler\axiom\_workspaces\artifacts\taskgate-T558h.json`**:
   - **`TASKGATE T558h exit=0`** (wall time `152.7 s`, axtest `128.8 s`)
   - **`axtest`**: `TOTAL 589 PASS 584 FAIL 0 SKIP 5 XFAIL 0` (354 ids deduplicated: `own 10` -> 14/14 PASS, `affected 319` -> 528/533 PASS with 5 SKIP, `smoke 37` -> 58/58 PASS; 21 under `selfhost/`, 19 deferred to periodic full run)
   - Skips (5): `selfhost/drop/drop_oracle.test` (requires `axiom0-internal`); `typeck/simd/const_selector/{const_array_selector,folded_expr_selector}.ax` `[native, native-O1]` (`native after T472`)
   - **`WEAK-NATIVE`**: 30 in the run; **0** in the task's own/changed tests (`tests/run/impl_bounds`, `tests/ui/impl_bounds`)
   - **Baseline** (`build-snap-T558h/_workspaces/baseline-failures.txt`): `BASELINE OK`; failing ids: none
   - **Cache**: `CACHED 0, miss 217, uncacheable 137, stored 202, dep_source=exact, mismatch none, rejected {}`
   - **Smoke**: `seed=2459451896`; `smoke-check (tests/smoke.list): OK; est. worst-case draw 64 s`
   - **`archcheck`**: clean (exit 0), `535 files scanned, 0 violations`
   - **Unmatched changed files**: none (`_workspaces/reports/T558h-report.md` is no-op)
   - **`memgate` (`tools/memgate.py`, corpus small, milestone M2, platform `windows-x86_64`)**: `MEMGATE PASS` (exit 0, 6.7 s)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.0 (-13.0 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.2 (-12.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 11.19 (-14.0 %) | 18.92 (-23.0 %) | 28.2 (-26.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.30 (-1.7 %) | 45.40 (-0.7 %) | 56.8 (-3.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.20 (-0.2 %) | 27.05 (+0.4 %) | 50.1 (-16.9 %) | rss_mb<=192 | PASS |

### Code Audit
Audited `compiler/traits/mod.ax`, `compiler/traits/solver.ax`, `compiler/types/check/impl_bounds.ax`, `items.ax`, `calls.ax`, `exprs.ax`, and `coercion.ax`:
- **`expr_methods` sentinel convention**: keys `1usize`/`3usize` and `(expr | 1usize)`/`(expr | 3usize)` match the existing convention in `items.ax:3651-3673` and `solver.ax:3703,3718`. Pre-inserting keys `1usize` and `3usize` before iterating avoids table rehash during the loop.
- **No secondary error on `*x`**: `coercion.ax:1886-1888` now returns `op_ty` immediately when `is_error(op_ty)` is true, eliminating the misleading `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`.
- **Derivable trait list**: `ib_trait_is_derivable` matches `compiler/hir/derive.ax` (`PartialEq`, `Eq`, `Ord`, `Hash`, `Clone`, `Default`, `Debug`, `Serialize`, `Deserialize`); `PartialOrd` is correctly not marked derivable (`implement PartialOrd for N`).
- **Cycle / depth safety**: `satisfies_bound_depth` caps at `depth > 256`; `find_unsatisfied_bound_root` and `check_impl_use_bounds_depth` cap at `depth >= 32` (preventing stack overflow / infinite recursion).
- **Supertrait handling**: verified `std/core/cmp.ax` (`Eq: PartialEq`, `Ord` has no supertrait) and `std/core/partial_ord.ax` (`PartialOrd: PartialEq`); `bound_implies_trait_vis` handles transitive supertraits with a visited set.
- **Exact UI diagnostics verified** for all 8 `tests/ui/impl_bounds/*.ax` files:
  - `derive_eq_op_err.ax`: 1 error at `x == y`, names `N`, `PartialEq`, `PartialEq` impl for `W<T>`, help ``add `@derive(PartialEq)` to `N` ``.
  - `derive_eq_array_err.ax`: 1 error at `x == y`, names `[3]i32`, `PartialEq`, `PartialEq` impl for `W<T>` (no `@derive` help for non-package/array type).
  - `derive_eq_method_err.ax`: 2 errors (`x.eq(view(y))` and default trait method `x.def_val()`), naming `N`, `PartialEq`, respective impls, and `@derive(PartialEq)` help.
  - `derive_nested_err.ax`: 2 errors (`x.clone()` and `x == y` on `W<W<N>>`), naming deepest leaf `N` and suggesting `@derive(Clone)` / `@derive(PartialEq)`.
  - `manual_where_impl_err.ax`: 2 errors (`b.report()` and `b.total()`), naming `N`, `Measure`, `Report` impl / `impl` for `Boxed<T>`, help ``implement `Measure` for `N` ``.
  - `generic_fn_missing_bound_err.ax`: 1 error at `a == b`, naming `T`, `PartialEq`, help ``consider restricting type parameter `T` with `T: PartialEq` ``.
  - `std_traits_err.ax`: 8 errors covering `PartialEq`, `Eq`, `PartialOrd`, `Ord`, `Hash`, `Clone`, `Default`, and user trait `Tag`.
  - `deref_error_operand_err.ax`: 2 errors (`AX_TYPE_UNKNOWN_FIELD` on `s.missing`, `AX_TYPE_OPERATOR` on `true + false`); 0 `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`.

### Adversarial & Mutation Checks
Scratch adversarial programs run directly with `build-snap-T558h/build/axiomc2.exe` (outside repo, in artifact scratch dir):
- `adv_deep_nest.ax` (`W<W<W<W<N>>>>` with `==`): EXIT=1, reports deepest leaf `N`, `PartialEq`, help ``add `@derive(PartialEq)` to `N` ``.
- `adv_nest36.ax` (36 levels via type aliases `T0..T36`): EXIT=1, terminates cleanly (no stack overflow/hang) with `AX_TRAIT_UNSATISFIED_BOUND` (minor depth-cap note below).
- `adv_cycle.ax` (mutually recursive `impl<T: B> A for W<T>` / `impl<T: A> B for W<T>`): EXIT=1, terminates cleanly, reports `N` does not implement `B`, required by `A` impl for `W<T>`, help ``implement `B` for `N` ``.
- `adv_self_ref.ax` (`impl<T> SelfBound for W<T> where W<T>: SelfBound`): terminates cleanly (no hang; see note below).
- `adv_pair_b_missing.ax` (`Pair<OkType, BadType>` with `==`): EXIT=1, names only `BadType` (not `OkType`), `PartialEq`, help ``add `@derive(PartialEq)` to `BadType` ``.
- `adv_generic_supertraits2.ax` (generic fns `T: Eq` -> `==`, `T: PartialOrd` -> `!=`, `T: Ord` -> `<, <=, >, >=`, `T: Default` -> `W<T>.default()`, user supertrait `T: Sub` -> `NeedBase<T>.get_base()` where `Sub: Base`): zero false positives; with `impl PartialOrd for S`, both `run --interp` and native `build` + execute exit 0 and print exact `48\n`.
- `adv_ops_unsatisfied.ax` (`!=`, `<`, `<=`, `>`, `>=`, `.clone()`, `W<N>.default()`, `.hash()`, `.eq()` on `W<N>`): EXIT=1, 9 exact `AX_TRAIT_UNSATISFIED_BOUND` diagnostics with accurate types, traits, and `@derive(...)` helps.
- `adv_static_method_missing_bound.ax` (`fn bad_default<T>() -> W<T> { W<T>.default() }`): EXIT=1, names `T`, `Default`, help ``consider restricting type parameter `T` with `T: Default` ``.
- `adv_qual_trait_call.ax` (`PartialEq.eq(view(x), view(y))` on `W<N>`): EXIT=1, names `N`, `PartialEq`, help ``add `@derive(PartialEq)` to `N` ``.
- `adv_user_where_unsatisfied.ax` (`impl<A, B> Store for Pair<A, B> where B: Key`): EXIT=1, names `NoKey`, `Key`, `Store` impl for `Pair<A, B>`, help ``implement `Key` for `NoKey` ``.
- `adv_hash_only.ax` / `adv_hash_param_bound.ax` (2-level nested user traits without `Copy`): EXIT=1, names `NoCopyNoHash`, `MyHash`, `MyEq` impl for `Inner<U>`, help ``implement `MyHash` for `NoCopyNoHash` ``.
- **Native mutation proof**: mutated `stdout: eq=10` -> `stdout: eq=99` in `build-snap-T558h/tests/run/impl_bounds/satisfied_bounds.ax` and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter run/impl_bounds/satisfied_bounds.ax --verbose`:
  - `MUTATED_EXIT=1`, `TOTAL 3 PASS 0 FAIL 3 SKIP 0 XFAIL 0` (`interp`, `native`, `native-O1` all failed at byte 3: expected `eq=99`, got `eq=10`).
  - Restored byte-identical (`sha256=fdb3be3013ae928d` match verified).

### Findings
None (blocking).

### Non-blocking Notes / Follow-ups
- **Extreme nesting diagnostic (`depth >= 32`)**: for 36-level nesting (`adv_nest36.ax`), `find_unsatisfied_bound_root` terminates cleanly with `AX_TRAIT_UNSATISFIED_BOUND`, but stops recursing at depth 32 and reports `W<W<W<W<N>>>>` with help ``add `@derive(PartialEq)` to `W` `` (which already has `@derive(PartialEq)`).
- **`where U: Copy + MyHash` diagnostic wording**: in `adv_copy_plus_hash.ax` and `adv_copy_ok_hash_missing.ax`, the compiler still rejects the program with `AX_TRAIT_UNSATISFIED_BOUND`, but emits the generic message `"the trait bound is not satisfied"` instead of naming `MyHash` (because `check_impl_use_bounds` defers `Copy` failures to T558a / `where` predicate interaction).
- **Complex `where` predicates (`where W<T>: Trait`)**: `impl_bounds_satisfied` / `check_impl_use_bounds_depth` only match simple parameter predicates (`where T: Trait`), not instantiated-type predicates (`where W<T>: Trait`), so `adv_self_ref.ax` exits 0 (pre-existing limitation in `solver.ax`, does not hang).
- **Pre-existing `harness_check.py` issues**: `T559y` and `T559z` lack an `Acceptance` section (unrelated to T558h).

VERDICT: PASS round=0
