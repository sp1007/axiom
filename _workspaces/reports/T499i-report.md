# T499i report

## Summary

Completed the behaviour-neutral Part 2 split of `compiler/types/typeck.ax` along its existing seams into `compiler/types/check/` (ADR-0054 D3), reusing `tools/refactor_equiv.py` (T499h) unchanged:

1. **Verbatim split of `compiler/types/typeck.ax` into 5 new modules under `compiler/types/check/`**:
   - `compiler/types/check/calls.ax` (4,032 lines; 3,753 verbatim body lines + 279 header/imports/`@intrinsic`): SIMD type/call checking (`tc_simd_*`, `tc_check_simd_call`, `tc_check_simd_binary`), call resolution (`check_call_expected`, `check_call`, `check_call_rest`), method call resolution (`check_expr_method_call`), call/method generic/future/callable trait bound checking (`resolve_future_output_ty`, `check_future_bound_outputs_for_call`, `check_callable_bound_outputs_for_call`, `tc_check_generic_trait_bounds_for_call`), and recursive async/generator checking (`check_recursive_async_fns`, `check_recursive_gen_fns`).
   - `compiler/types/check/exprs.ax` (4,310 lines; 4,029 verbatim body lines + 281 header/imports/`@intrinsic`): expression checking (`check_if`, `check_expr_kind`, `check_expr_struct`, `check_expr_field_or_tuple_idx`, `check_expr_flow_or_cast`, `check_expr_array_or_index`, `check_expr_match_or_view`, `check_expr_closure`, `finish_closure_item`, `check_expr_try_or_await`, `check_expr`), capture scanning, place mutability (`tc_check_place_mutable`), statement/block checking (`check_stmt_assign`, `check_block`), and closure/spawn boundary verification (`classify_spawn_call`, `verify_closures_and_spawns`).
   - `compiler/types/check/unsafe_check.ax` (3,489 lines; 3,314 verbatim body lines + 175 header/imports/`@intrinsic`): unsafe validation (`UnsafeCtx`, `unsafe_check`), safety profiles / `@forbid_unsafe` / ambient-authority / capability forgery / comptime-only (`tc_try_report_capability_forgery`, `typeck_check_safety_profile`, `typeck_dedup_unsafe_diags_under_forbid`), and target-feature validation (`typeck_check_target_features`). Named `unsafe_check.ax` (not `unsafe.ax`) because `unsafe` is a reserved keyword in Axiom module paths.
   - `compiler/types/check/profiles.ax` (2,354 lines; 2,206 verbatim body lines + 148 header/imports/`@intrinsic`): freestanding profiles, entry/naked/section/interrupt validation, and compile-time call-graph runtime capability verifier (`CapEdge`, `CapNode`, `CapGraph`, `check_freestanding_attrs_and_interrupts`, `fre_is_forbidden_std_layer3_seg`, `typeck_check_profile`). Split out from `unsafe_check.ax` so every resulting file remains well below the ~6k-line guide.
   - `compiler/types/check/thir_emit.ax` (1,150 lines; 998 verbatim body lines + 152 header/imports/`@intrinsic`): THIR S-expression emitter (`ThirDumpState`, `td_*`, `emit_thir`).
   - `compiler/types/typeck.ax` (3,259 lines, down from 17,800 lines): stays the entry module (shared state types `TypeckCtx`/`LitCheck`/`NegCheck`/`VarState`/`LoopEnv`/`RawCapture`/`TcPendSel`, shared helpers, const evaluation & atomic ordering helpers, and entry dispatch `typeck_into`/`typeck_with_evaluator`/`typeck`). Re-exports all 45 moved `pub` items via `pub use compiler.types.check.<seam>.<name>` so `compiler/types/mod.ax`, `compiler/types/check/{coercion,items,patterns}.ax`, and all external importers compile untouched.
   - Zero logic edits, zero diagnostic code/message changes, zero renames; 25 cross-seam helpers/structs (`CapEdge` + its 3 fields) gained `pub` visibility modifiers only.

2. **Line-Move Counts (`git diff --diff-algorithm=histogram --numstat`)**:
   - `compiler/types/typeck.ax`: **17,800 → 3,259 lines** (`-14,612` lines removed [14,300 verbatim body lines + 312 unused header/import lines], `+71` lines added [cross-seam `use`/`pub use` lines + `pub` visibility modifiers]; net `-14,541` lines).
   - Added under `compiler/types/check/`: **15,335 lines total** (**14,300 verbatim body lines** + 1,035 header/import/`@intrinsic` lines):
     - `compiler/types/check/calls.ax`: 4,032 lines (3,753 body + 279 header/imports)
     - `compiler/types/check/exprs.ax`: 4,310 lines (4,029 body + 281 header/imports)
     - `compiler/types/check/unsafe_check.ax`: 3,489 lines (3,314 body + 175 header/imports)
     - `compiler/types/check/profiles.ax`: 2,354 lines (2,206 body + 148 header/imports)
     - `compiler/types/check/thir_emit.ax`: 1,150 lines (998 body + 152 header/imports)
   - Exact body balance: `14,300` body lines removed from `typeck.ax` == `3,753 + 4,029 + 3,314 + 2,206 + 998 = 14,300` body lines added under `compiler/types/check/`.

3. **Documentation & maps**:
   - `compiler/README.md`: added module map rows for `compiler/types/check/{calls,exprs,profiles,thir_emit,unsafe_check}.ax`.
   - `tools/archcheck_rules.txt` & `tools/affected_map.txt`: updated T499h+T499i comments confirming `compiler/types/check/` stays in the `types` layer and inherits the `compiler/types` affected-map row.

## Files changed

- compiler/README.md
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- compiler/types/check/profiles.ax
- compiler/types/check/thir_emit.ax
- compiler/types/check/unsafe_check.ax
- compiler/types/typeck.ax
- tools/affected_map.txt
- tools/archcheck_rules.txt

## Tests

All compiler builds, equivalence checks, and `axtest.py` runs were executed in the isolated snapshot `build-snap-T499i/` (based on HEAD `1a3afac5` + only T499i changes, with all 47 selfhost bundle generators / 163 files regenerated cleanly):

- **Stage-3 fixed point** (`python tools/build_axiomc.py --root build-snap-T499i --out build-snap-T499i/build --stage0 build/axiom0.exe --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`):
  - `STAGE1 OK`: `axiomc1.exe` (43,038,720 bytes, sha256 `bc4d64132b86d6c8`)
  - `STAGE2 (O1) OK` & `STAGE3 (O1) OK`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 3a132a70351096e6db5614ba0055d388f1f05c733f0d5c7e88d3fa1d60c83fc6` (11,427,840 bytes)
  - Note on `stage0-guard`: `axiomc1` exited `rc=3221225477` on `tests/run/str/hello.ax` identically on pure HEAD (`824b9f6e`, zero T499i changes) and on T499i (pre-existing `axiom0`-built stage-1 issue unrelated to T499i); Stage-2 == Stage-3 fixed-point succeeded byte-identically.
- **Full-corpus refactor equivalence** (`python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_1b863eb3b5a44979.exe --after build-snap-T499i/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499i --jobs 2`):
  - `REFACTOR-EQUIV OK: 1457 files checked (1457 MIR, 1364 exe, 3 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 385.3s`
- **Targeted `axtest.py`** (`typeck ui/typeck selfhost/typeck selfhost/bundles_current.test`):
  - `TOTAL 82 PASS 78 FAIL 0 SKIP 4 XFAIL 0` (`WEAK-NATIVE 0`)
- **Additional `compiler/types` affected targets** (`run/unsafe ui/unsafe run/closure ui/closure unit/types selfhost/types`):
  - `TOTAL 399 PASS 399 FAIL 0 SKIP 0 XFAIL 0`
- **Smoke `axtest.py`** (`--smoke --seed 0`):
  - `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`
- **Static checks**:
  - `python tools/archcheck.py`: `archcheck: 272 files scanned, 0 violations`
  - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499i`: verified clean (0 `REFUSED`).

## Spec deviations

none

## Follow-ups

none (Part 2 completes the `compiler/types/typeck.ax` split under ADR-0054 D3; every file in `compiler/types/` and `compiler/types/check/` is now at or below ~6k lines).

STATUS: COMPLETE round=0
