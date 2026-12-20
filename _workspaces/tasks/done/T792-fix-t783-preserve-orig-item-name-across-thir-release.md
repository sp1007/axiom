---
id: T792
title: Fix T783 — preserve orig_item_name across thir_release_expr_tables so bare @export on impl methods keeps unmangled name
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T783]
priority: 0
status: done
attempts: 1
paths: [compiler/types/types.ax, compiler/driver/pipeline.ax, compiler/README.md]
spec: [spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md, spec/SPEC-26-windows-artifact-kinds.md, spec/SPEC-76-performance-contract.md]
covers: [REQ-OWNER-012]
started: 2026-12-21 04:19:52
finished: 2026-12-21 04:59:35
---
# T792 — Fix T783 — preserve orig_item_name across thir_release_expr_tables so bare @export on impl methods keeps unmangled name

## Goal
Fix the DLL bare-export regression introduced by T783 (`6dc89229`) where `thir_release_expr_tables` frees `thir.expr_variants` before `build.lir_encode` / `pipe_emit_axmeta_section`, wiping `orig_item_name` entries and causing bare `@export` on disambiguated inherent `impl` methods to export the mangled internal name (`bare_impl_fn_2147483648` instead of `bare_impl_fn`, failing `link/dll/qa_dll_boundary.test`).

## Scope
- Root cause:
  1. `compiler/types/types.ax:2597-2607` stores `orig_item_name` mappings inside `thir.expr_variants` under tagged key `(item as usize) | 1usize`.
  2. T783 (`6dc89229`) calls `thir_release_expr_tables(mut_view(ctx.thir))` at the end of `build.collect` in `driver_emit_objmodel_filtered_ex` (`compiler/driver/pipeline.ax`), which frees `thir.expr_variants`.
  3. Later in `driver_emit_objmodel_filtered_ex`, `build.lir_encode` (`compiler/driver/pipeline.ax:10455`) and `pipe_emit_axmeta_section` (`compiler/driver/pipeline.ax:8740`) call `thir_get_orig_item_name(view(ctx.thir), fn_item as *const HirItem)`. Because `expr_variants` was freed, the lookup returns null, and `orig_fname_sv` falls back to `fname_sv` (`bare_impl_fn_2147483648`, carrying the `fake_sym_counter = 2147483648 == 0x8000_0000` disambiguation suffix from `mb_preserve_orig_item_name`).
- Fix:
  - Move `orig_item_names` out of `thir.expr_variants` into its own dedicated `PtrU32Map` field on `Thir` (initialized in `thir_init`, freed only in `thir_free`, preserved across `thir_release_expr_tables`) so `thir_get_orig_item_name` remains valid through `build.lir_encode` and `build.obj_final` while `thir.expr_variants` is still released after `build.collect`.
  - Audit `thir_set_mono_prepared` / `thir_is_mono_prepared` / `thir_get_mono_engine` (`compiler/types/types.ax:2609-2620`, which also piggyback on key `1usize` in `expr_variants` / `expr_methods`) and either move them to dedicated fields on `Thir` or verify no consumer calls them after `thir_release_expr_tables`.
  - Update the THIR lifetime table in `compiler/README.md` to list `orig_item_names` among the tables kept alive past `build.collect`.

## Acceptance
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache link/dll/qa_dll_boundary.test` passes (sole bare export `['bare_impl_fn']`).
- [ ] `python tools/axtest.py --compiler build/axiomc2.exe -j 1 --no-cache link/dll/ perf/memory/phase_lifetimes` passes.
- [ ] Stage-3 fixed-point build (`tools/build_axiomc.py --stage 3`) and `tools/archcheck.py` pass with 0 violations; `memgate` passes.

## Out of scope
- Disabling `thir_release_expr_tables` or regressing T783's phase-lifetime memory savings.
- Modifying `compiler/syntax/parse.ax` or `compiler/hir/hir.ax` (handled separately in T791).

## Notes
- Discovered during `fullrun-14` (`_workspaces/reports/fullrun-14.md`): `ValidationError: expected sole bare export ['bare_impl_fn'], got [('bare_impl_fn_2147483648', 1, 4480)]`.
- Note: `orig_item_names` only holds disambiguated items (typically a small handful), so keeping it until `thir_free` has negligible memory cost while preserving the full `expr_variants` release win.

## Log
- 2026-12-20 created by architect (fullrun-14 triage, T783 regression)
- 2026-12-21 04:19:52 started (attempt 1) T792-impl
- 2026-12-21 04:59:35 accepted by QA -> done
