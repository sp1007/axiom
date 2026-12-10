# T514m report: nested closure re-capture miscompile

## Summary
- **Root cause (MIR builder).** Closures are lifted to fn items whose leading parameters are the captures, with the
  captured variable's symbol. Inside such a body, a by-view or by-mut_view capture is a local `_v: view<T>` /
  `mut_view<T>`. The capture-operand loop of `mir_build_expr` (closure construction, `compiler/mir/builder.ax`)
  looked the symbol up and used the local `_v` as the source place. So a nested closure got:
  - `&_v` / `&mut _v` for view and mut_view re-captures: a pointer to the slot that holds the pointer;
  - `copy _v` for a copy re-capture of a Copy variable that the enclosing closure captured by `mut_view`: the
    pointer bits passed as the value. This third case was found during the task and was not in the QA report.
    Base gives garbage for `nested_copy_of_mut_capture.ax`.
- **Fix.** The new helper `mb_capture_source_is_view_param` recognises the case. The source local's type is
  `view<T>` / `mut_view<T>`, where `T` is the captured variable's type: the pointee of `ClosureCapture.ty` for
  by-view modes, `ClosureCapture.ty` itself for copy and move. The interner never collapses `view<view<T>>`, so a
  user local whose own type is `view<T>` (pointee ≠ `T`) is not matched. When the helper matches, the source place
  gets a `Deref` projection, and the operand becomes `&(*_v)`, `&mut (*_v)` or `copy (*_v)`. Plain (non-nested)
  captures are unchanged.
- **Capture mode (typeck): no code change needed.** `scan_expr_captures` already walks nested closure bodies with
  the same `in_mut` / `in_move` propagation. The MIR golden shows the outer closure capturing `x` by `&mut`, and a
  nested move makes the outer capture a move (`nested_move_makes_outer_move.ax`). The QA observation "outer
  captures by copy, result 1" came from the `&mut _v` miscompile, not from the capture mode:
  `outer_mode_from_nested_write.ax` now gives 11 in all three modes. `compiler/types/typeck.ax` is untouched.
- **Workarounds deleted.**
  - In `compiler/own/cap.ax`: `cap_ref_is_reborrow`, `cap_ref_is_mut_recapture`, their two branches in
    `cap_fast_visit_stmt`, and the `FastCapCtx.deref_proj` field with its allocation and free.
  - In `compiler/own/init.ax`: the re-capture case in `rv_ref_prov`, plus the `dest_l` parameter that T514g threaded
    through `rv_ref_prov` / `rv_stmt_prov` only for that case.
  - The checker now reaches the same verdicts through its ordinary handling of `&(*_v)` / `&mut (*_v)`:
    - reborrow capability on the place `(*_v)`;
    - provenance through the deref in `rv_place_has_deref`;
    - the deref exemption in `cap_store_outlives`.
  - Every `qagate_*` / `qagate_r1_*` guard passes unchanged.
  - `grep -n "cap_ref_is_reborrow\|cap_ref_is_mut_recapture" compiler/` finds nothing.

## Tests added
`tests/run/closure_nested_capture/`: every test is checked in interp, native and native-O1, with exact non-zero
`exit:` and/or exact `stdout:`; WEAK-NATIVE 0.
- `nested_view_struct_fields.ax`: QA repro 1, `exit: 43`.
- `nested_mut_recapture_write.ax`: QA repro 2, `exit: 12`.
- `outer_mode_from_nested_write.ax`: QA repro 3, `exit: 11`.
- `three_levels_view_and_mut.ax`: three levels (mut_view → mut_view re-capture → view re-capture), the value
  printed at every level, exact `stdout:` and `exit: 22`.
- `field_and_view_param_recapture.ax`, `exit: 77`. It covers:
  - field projection read (`s1.y`) and write (`s2.y`) through nested re-captures;
  - a closure parameter `view<S>` re-captured;
  - a fn parameter `view<S>` captured at two levels;
  - a `view` local re-captured.
- `nested_copy_of_mut_capture.ax`: `copy (*_v)` case, `exit: 47`.
- `nested_move_makes_outer_move.ax`: a nested move makes the outer capture a move, `exit: 43`.

`tests/ui/closure_nested_capture/recapture_operand_mir.ax` + `.mir` is a MIR golden (`// test: golden`,
`emit: mir`). It pins `_3 = &mut (*_1)`, `_3 = &(*_1)` and `aggregate(.., copy (*_1))` in the nested
closure-construction sites.

## Verification
All runs use `build-T514m/axiomc2.exe`, `-j 2`, `--no-cache`, `--exclude-requires axiom0-internal`.
- `python tools/build_axiomc.py --root . --out build-T514m` reached:
  - `FIXED-POINT (O1) OK` (seeded B==C, sha256 `9a440f93…`);
  - `STAGE0-GUARD OK` (incl. Xin chào thế giới);
  - `BUILD-AXIOMC OK`.
- Results by group:

| Group | Result |
|---|---|
| `closure_nested_capture` (all task tests) | 19/19 + 3/3 PASS, WEAK-NATIVE 0 |
| `run/closure` | 79/79 PASS (includes the new run tests); WEAK-NATIVE 18, the pre-existing ones from T514g QA |
| `ui/closure` | 9/9 |
| `ui/cap*` | 87/87, includes all `cap_return_view_closure/qagate_*` and `qagate_r1_*`, unchanged |
| `run/cap*` | 33/33 |
| `ui/own` | 55/55 |
| `run/own` | 54/54 |
| `verify/` | 48/48 |
| `mir/` (tests/mir + selfhost/mir) | 297 PASS, 1 SKIP, 0 FAIL |
| selfhost `mir` | 7/7 |
| selfhost `own` | 4/4 |
| selfhost `own_mir_verify` | 6/6 |
| selfhost `cap` | 4/4 |
| selfhost `types` | 7/7 |
| `--smoke` | 59/59 |

## Notes / follow-up (pre-existing, not changed)
- A view-capturing closure followed by a mut-capturing closure of the same owner in one function is rejected with
  `AX_CAP_CONFLICT_MUT`. This happens even when the first closure is in an inner block that has ended, or when its
  result is unused, and the base compiler gives the same verdict. It is independent of nesting. Repro:
  `let rd = || -> u32 { s.y }; rd(); let mut wr = || { s.y = s.y + 5u32 }; wr()`.
  - This is likely related to T514o (closure capability liveness).
  - The new run tests use a separate owner per scenario to stay clear of it.

## Files changed
- compiler/mir/builder.ax
- compiler/own/cap.ax
- compiler/own/init.ax
- tests/run/closure_nested_capture/nested_view_struct_fields.ax
- tests/run/closure_nested_capture/nested_mut_recapture_write.ax
- tests/run/closure_nested_capture/outer_mode_from_nested_write.ax
- tests/run/closure_nested_capture/three_levels_view_and_mut.ax
- tests/run/closure_nested_capture/field_and_view_param_recapture.ax
- tests/run/closure_nested_capture/nested_copy_of_mut_capture.ax
- tests/run/closure_nested_capture/nested_move_makes_outer_move.ax
- tests/ui/closure_nested_capture/recapture_operand_mir.ax
- tests/ui/closure_nested_capture/recapture_operand_mir.mir

STATUS: COMPLETE round=0
