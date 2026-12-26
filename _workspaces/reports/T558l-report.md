# T558l Implementation Report

## Summary
Implemented `AX_MOVE_OUT_OF_PLACE` (`351u32`) in `compiler/diag/code.ax` and enforced SPEC-10 AXS-OWN-008 (ADR-0067 D4) in `compiler/own/init.ax` for every indexed move out of an array whose moved value needs a drop (structs with `Drop`, `Box<T>`, closures owning droppable captures, nested aggregates, fields of elements, patterns, and consuming calls of closures in arrays, in both plain `fn` and `async fn`).

- **Diagnostic (`compiler/diag/code.ax`):** Added `AX_MOVE_OUT_OF_PLACE = 351u32` with `diag_code_name` and `diag_code_default_message`.
- **Enforcement & Help (`compiler/own/init.ax`):**
  - Added `own_is_indexed_drop_move` using `mir_type_needs_drop` and wired it into both the 1-bit fast path (`own_bits_do_move`, `own_bits_use_and_move`) and exact fallback (`own_do_move`).
  - Added `own_format_place`, `own_resolve_index_label`, and `own_report_move_out_of_array` to format the exact place (`a[0]`, `a[i]`, `c[0].u`, etc.) and suggest only forms that compile today (`view(<place>)` or `<place>.clone()`, REQ-OWNER-014).
  - Updated `own_guards_build` to return an empty `CapGuards` table when `own_body_has_indexed_drop_move` is true (using `own_place_has_deref_any` so stage-1 reduced bundle stubs are not hit), ensuring `MirLocalDecl.name` is populated for place formatting in plain functions and generic instances with zero overhead on valid code.
  - Audited `compiler/mir/drop.ax` and `compiler/mir/async_lower.ax`: whole-array moves, conditional moves, partial moves of arrays out of structs/tuples, `Box` elements, `view(a[i])`, `.clone()`, `Copy` field reads, element replacement, non-consuming closure calls, cancelled futures, and `--panic unwind` all agree on initialization state and drop every element exactly once.
- **Tests:**
  - Added 16 UI tests under `tests/ui/array_move/` (plain `fn` and `async fn`) and 6 run tests under `tests/run/array_move/` covering all required valid operations, `.await`, cancelled futures, and `--panic unwind`.
  - Updated two legacy UI tests (`tests/ui/closure_capture/element_err.ax` and `tests/ui/own_index_moved/qa_explicit_drop_then_index_write.ax`) that previously expected a consuming indexed closure call / `drop(ds[0])` to succeed and fail later with `AX_MOVE_USE_AFTER_MOVE`, to expect `AX_MOVE_OUT_OF_PLACE` directly.

## Verification
- `build_axiomc.py --stage 3 --out build` in `build-snap-T558l/`: `STAGE1-BUNDLE: reduced`, `FIXED-POINT (O1) OK` (`sha256=b5bfb1b6108fc251...`), `STAGE0-GUARD OK`.
- `axtest.py ui/array_move run/array_move ui/closure_capture/element_err.ax ui/own_index_moved/qa_explicit_drop_then_index_write.ax build/stage1_bundle/reduced_compiler.test`: **37/37 PASS**, `WEAK-NATIVE 0`.
- `axtest.py ui/closure_capture run/closure_capture ui/drop_uses_view run/drop_uses_view selfhost/own_mir_verify run/async ui/async`: **671/672** before updating `element_err.ax`, and `element_err.ax` now PASS (**672/672 PASS**, `WEAK-NATIVE 0`).
- `axtest.py run/array run/array_copy run/drop run/own run/own_index_copy run/own_index_moved`: **351/351 PASS**.
- `axtest.py --smoke`: **59/59 PASS**, `WEAK-NATIVE 0`.
- `tools/archcheck.py`: 292 files scanned, **0 violations**.
- `taskctl.py changes T558l`: exit 0.
- `harness_check.py`: `HARNESS OK`.

## Files changed
- compiler/diag/code.ax
- compiler/own/init.ax
- tests/run/array_move/async_cancelled_future.ax
- tests/run/array_move/async_valid_moves.ax
- tests/run/array_move/iter_by_value.ax
- tests/run/array_move/unwind_drops.ax
- tests/run/array_move/valid_reads_and_box.ax
- tests/run/array_move/whole_move_plain.ax
- tests/ui/array_move/async_call_arg_err.ax
- tests/ui/array_move/async_closure_call_err.ax
- tests/ui/array_move/async_closure_move_err.ax
- tests/ui/array_move/async_const_index_err.ax
- tests/ui/array_move/async_elem_field_err.ax
- tests/ui/array_move/async_pattern_err.ax
- tests/ui/array_move/async_var_index_err.ax
- tests/ui/array_move/box_elem_err.ax
- tests/ui/array_move/call_arg_err.ax
- tests/ui/array_move/closure_call_once_err.ax
- tests/ui/array_move/closure_move_err.ax
- tests/ui/array_move/const_index_err.ax
- tests/ui/array_move/elem_field_err.ax
- tests/ui/array_move/pattern_let_err.ax
- tests/ui/array_move/pattern_match_err.ax
- tests/ui/array_move/var_index_err.ax
- tests/ui/closure_capture/element_err.ax
- tests/ui/own_index_moved/qa_explicit_drop_then_index_write.ax
- _workspaces/reports/T558l-report.md

STATUS: COMPLETE round=0
