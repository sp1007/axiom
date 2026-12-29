# T589z report — assignment through mut_view slice

## Root cause
`own_place_through_view_from` in `compiler/own/init.ax` marked any index into a
slice/str place as "through a view", without regard to how the slice was reached.
For `v: mut_view<[S]>`, `v[i] = x` lowers to `drop((*v)[i]); (*v)[i] = move x`;
the drop of the old element was reported as a move out of a `view`
(`AX_MOVE_OUT_OF_PLACE`), even though the write goes through the `mut_view`
capability the caller holds. The array form `(*a)[i] = x` was unaffected because
the index prefix type is an array, not a slice.

## Fix
Track `via_mut_or_raw` alongside `through` in `own_place_through_view_from`:
- Deref of `view`: through a view (clears the flag).
- Deref of `mut_view`: sets the flag only when not already through a view, so a
  `mut_view` obtained through a `view` keeps the view-ness (same rule as
  `own_operand_leaves_view`).
- Deref of a raw pointer: ends the check and sets the flag.
- Index into slice/str: marks through-a-view only when the flag is clear.
A genuine move out of a `mut_view` slice element remains governed by T590's hole
rule; a move out of a `view` slice element is still `AX_MOVE_OUT_OF_PLACE`.

## Verification (snapshot build-snap-T589z, Linux, -j2)
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK,
  sha256 `54c70ac740edb673…`, peak ~866 MB.
- `check` on both CI tests: exit 0
  (`elem_store_through_view_drop.ax`, `qa_mir_builder_edges.ax`).
- Negative probes: `v[i]` move out of `view<[S]>` still rejected
  `AX_MOVE_OUT_OF_PLACE`; move out of `mut_view<[S]>` without reassign still
  rejected by the T590 hole rule.
- Targeted `elem_store_through_view_drop qa_mir_builder_edges move_out_view
  mut_view_hole`: TOTAL 48 PASS 44 FAIL 0 SKIP 4, WEAK-NATIVE 0.
- Affected `ui/move_out_view ui/match_view run/read_only_writes
  ui/read_only_writes own_mut_view`: TOTAL 69 PASS 69 FAIL 0.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5.
- Archcheck: 511 files, 0 violations.
- Windows CI leg pending after push.

## Files changed
- compiler/own/init.ax
- _workspaces/reports/T589z-report.md

STATUS: COMPLETE round=0
