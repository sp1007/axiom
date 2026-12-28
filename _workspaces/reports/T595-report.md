# T595 Report — E14.6: The own stage is exponential on nested generic instances

STATUS: COMPLETE round=0

## Summary

Fixed the exponential blow-up in the `own` stage on nested generic instances (`@derive(Copy) struct D<A> { l: A, r: A }`, `@derive(Copy) enum E<A> { L(A), R(A) }`, and two-parameter `struct P<A, B> { a: A, b: B }`), named the untimed `own_rest` work with its own `time-own: mark_copy` sub-timer, and memoized `type_contains_view` in `own_mir_verify/session.ax`.

- **`own_rest` identified & timed:** In `pipeline_stage_own` (`compiler/driver/stages/frontend.ax`), `session_mark_body_copy_locals(...)` ran untimed between `verify_mir` and `own_cap`. Added `OT_MARK_COPY` (`mark_copy `) to `compiler/driver/pipeline.ax` and wrapped both call sites (regular functions and trait method defaults) in `compiler/driver/stages/frontend.ax`.
- **`own_init` exponential path-tree fixed:** `path_ctx_init` eagerly called `populate_path_tree`, allocating $O(2^d)$ `PathNode`s for nested structs/enums even when no fields are projected in the MIR body (`0.9514s` in `own_init` at depth 18, ~60s at depth 24). Added projection-guided lazy one-level expansion helpers (`path_ctx_init_roots`, `path_ctx_expand_struct_fields`, `path_ctx_expand_enum_variants`, `path_ctx_expand_variant_fields`) in `compiler/own/move.ax` (no new imports so `tests/selfhost/bundle_common.py`'s existing import injection on `compiler.own.move` does not collide) and `path_ctx_init_lazy` in `compiler/own/init.ax`. Every projected node still expands its complete sibling set at that level, preserving exact `update_parent`, `own_resolve_node`, and `mark_state` semantics.
- **`type_contains_view` memoized:** `type_contains_view` in `compiler/own_mir_verify/session.ax` had no visited set. Added `type_contains_view_vis` using `SmallU32List` so each `TypeId` is visited at most once per call.
- **Confirmed already memoized / bounded:** `type_copy_facts` (`compiler/types/types.ax`, T558a) caches per `AxType.copy_state`. `rv_type_has_view_ext_vis` and `rv_type_has_mut_view_container_vis` (`compiler/own/init.ax`) keep visited keys in `SmallU32List` without popping. `own_drop_reads_view_in` (`compiler/own/init.ax`) bounds `seen.ids` at 256. `mir_type_needs_drop_cached` (`compiler/mir/drop.ax`) caches per `TypeId`.

## Before / After timings (`check --time-passes`)

Before (`build/axiomc2.exe`):

| Case | Depth | wall (s) | `own_init` (s) | `own_rest` (s) |
|---|---:|---:|---:|---:|
| `D<D<...i32...>>` (`struct_direct`) | 12 | 0.066 | 0.0152 | 0.0001 |
| `D<D<...i32...>>` (`struct_direct`) | 13 | 0.084 | 0.0379 | 0.0001 |
| `D<D<...i32...>>` (`struct_direct`) | 14 | 0.105 | 0.0601 | 0.0001 |
| `D<D<...i32...>>` (`struct_direct`) | 15 | 0.273 | 0.1418 | 0.0001 |
| `D<D<...i32...>>` (`struct_direct`) | 16 | 0.329 | 0.2691 | 0.0001 |
| `D<D<...i32...>>` (`struct_direct`) | 17 | 0.592 | 0.5397 | 0.0002 |
| `D<D<...i32...>>` (`struct_direct`) | 18 | 1.001 | 0.9514 | 0.0001 |
| `D<D<...i32...>>` (`struct_alias`) | 12 | 0.056 | 0.0137 | 0.0001 |
| `D<D<...i32...>>` (`struct_alias`) | 14 | 0.103 | 0.0619 | 0.0001 |
| `D<D<...i32...>>` (`struct_alias`) | 16 | 0.277 | 0.2316 | 0.0001 |

After (`build-snap-T595/build/axiomc2.exe`, sha256 `34a9504b507ab0c9395750e21432b41254d40cc47fb174503b80ad7a480a5fcd`):

| Case | Depth | wall (s) | `own_init` (s) | `mark_copy` (s) | `own_rest` (s) |
|---|---:|---:|---:|---:|---:|
| `struct_direct` | 12 | 0.043 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 13 | 0.042 | 0.0001 | 0.0000 | 0.0001 |
| `struct_direct` | 14 | 0.040 | 0.0001 | 0.0000 | 0.0001 |
| `struct_direct` | 15 | 0.037 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 16 | 0.042 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 17 | 0.037 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 18 | 0.039 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 20 | 0.039 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 22 | 0.041 | 0.0001 | 0.0001 | 0.0001 |
| `struct_direct` | 24 | 0.040 | 0.0001 | 0.0001 | 0.0001 |
| `struct_alias` | 12 | 0.041 | 0.0001 | 0.0000 | 0.0001 |
| `struct_alias` | 16 | 0.038 | 0.0001 | 0.0001 | 0.0001 |
| `struct_alias` | 20 | 0.039 | 0.0001 | 0.0001 | 0.0001 |
| `struct_alias` | 24 | 0.037 | 0.0001 | 0.0001 | 0.0001 |
| `enum_alias` | 12 | 0.039 | 0.0001 | 0.0001 | 0.0001 |
| `enum_alias` | 16 | 0.036 | 0.0001 | 0.0001 | 0.0001 |
| `enum_alias` | 20 | 0.038 | 0.0001 | 0.0001 | 0.0001 |
| `enum_alias` | 24 | 0.038 | 0.0001 | 0.0001 | 0.0001 |
| `pair_linear` (`P<P{i-1}, i32>`) | 16 | — | 0.0001 | 0.0001 | — |
| `pair_linear` (`P<P{i-1}, i32>`) | 20 | — | 0.0001 | 0.0001 | — |
| `pair_linear` (`P<P{i-1}, i32>`) | 24 | — | 0.0001 | 0.0001 | — |

`build --time-passes` after fix:
- `struct_d16_ok.ax`: `time-own: mir_build 0.0010s`, total `3.219s` (`lir 1.3725s`, `abi 1.5293s`, `frame 0.2751s`)
- `enum_d16_ok.ax`: `time-own: mir_build 0.0008s`, total `6.565s` (`lir 3.0422s`, `abi 2.9268s`, `frame 0.5514s`)
- `pair_d16_ok.ax`: `time-own: mir_build 0.0008s`, total `0.066s`
- `pair_d24_ok.ax`: `time-own: mir_build 0.0009s`, total `0.063s`

## Out-of-scope follow-ups discovered

The following exponential walks lie outside T595's `paths:` and were left untouched:

1. `compiler/mir/builder.ax:683` (`mb_bind_closure_mono_in_ty`): walks `TY_STRUCT`/`TY_ENUM` generic `args` recursively without a visited set. On `type P{i} = P<P{i-1}, P{i-1}>;`, `mir_build` takes `0.3671s` at d=16 and `1.3664s` at d=18 (~4x per +2 depth).
2. `compiler/traits/mono.ax:134` (`type_contains_param`): walks `TY_STRUCT`/`TY_ENUM` generic `args` recursively without a visited set (called from `rv_type_has_param` inside `own/init.ax`, showing `mark_copy 0.0226s` at d=16 and `0.0825s` at d=18 on `type P{i} = P<P{i-1}, P{i-1}>;`).
3. Backend `lir`/`abi`/`frame` on `build` of `struct_d24_ok.ax` and `enum_d24_ok.ax`: `check` finishes in `0.037s–0.040s`, whereas `build` times out (>10s) in `lir`, `abi`, and `frame` (`struct_d16_ok.ax` `build` is `3.219s`, `enum_d16_ok.ax` `build` is `6.565s`). `nested_generic_build_oracle.py` therefore runs `check` on all 6 cases and `build` on `struct_d16_ok.ax`, `enum_d16_ok.ax`, `pair_d16_ok.ax`, `pair_d24_ok.ax`.
4. `compiler/mir/drop.ax` inline drop expansion on non-Copy Drop structs (`struct D<A> { l: A, r: A }` with `D0 = R` where `impl Drop for R`): `mir_drop` takes `0.8523s` at d=10 and `12.0536s` at d=12 due to inline expansion of $2^d$ field drop basic blocks (not `mir_type_needs_drop_cached`, which is already cached).

## Verification

- Stage-3 build (`build-snap-T595/`): `FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 34a9504b507ab0c9395750e21432b41254d40cc47fb174503b80ad7a480a5fcd`, `STAGE0-GUARD OK`
- `python tools/axtest.py --compiler build-snap-T595/build/axiomc2.exe ui/nested_generic_time`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/axtest.py --compiler build-snap-T595/build/axiomc2.exe selfhost/own_mir_verify verify/drop`: `TOTAL 20 PASS 20 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/axtest.py --compiler build-snap-T595/build/axiomc2.exe --smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/memgate.py --compiler build-snap-T595/build/axiomc2.exe --corpus small --milestone M2`: `MEMGATE PASS (5 workload(s))` (`b1_hello_O0` rss 9.7 MB -15.7%, heap_peak +0.1%; `b1_hello_O1` rss 9.9 MB -15.4%, heap_peak +0.1%)
- `python tools/archcheck.py`: `294 files scanned, 0 violations`
- Full `taskgate.py` deferred to QA stage per AGENTS.md.

## Files changed

- compiler/driver/pipeline.ax
- compiler/driver/stages/frontend.ax
- compiler/own/init.ax
- compiler/own/move.ax
- compiler/own_mir_verify/session.ax
- tests/ui/nested_generic_time/enum_d16_ok.ax
- tests/ui/nested_generic_time/enum_d24_ok.ax
- tests/ui/nested_generic_time/nested_generic_build.test
- tests/ui/nested_generic_time/nested_generic_build_oracle.py
- tests/ui/nested_generic_time/pair_d16_ok.ax
- tests/ui/nested_generic_time/pair_d24_ok.ax
- tests/ui/nested_generic_time/struct_d16_ok.ax
- tests/ui/nested_generic_time/struct_d24_ok.ax
