---
id: T514n
title: E13.3 sema fix — views stored into a container through a mut_view argument keep their owners borrowed (ADR-0059 A4)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514l]
priority: 162
status: done
attempts: 1
paths: [compiler/own, tests/ui/cap_store_via_mut_view, tests/run/cap_store_via_mut_view, tests/std/tensor_matrix/soa_bundles.ax, tests/std/tensor_matrix/tensor_views.ax]
locks: []
spec: [spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, 0124, 0126, tasks/0486]
covers: [REQ-CAP-049, REQ-CAP-026, REQ-CAP-042]
started: 2026-12-13 21:00:32
unblocks: 1
finished: 2026-12-13 22:28:05
---
# T514n — Views stored through `mut_view` arguments

## Goal
`vec_push(mut_view(v), view(s.x))` makes `v` hold `s`'s read capability, so `v` (and anything later taken out of
it) cannot outlive `s`, plainly and when the pushed value is a closure whose environment holds a view. This is
SPEC-11 AXS-CAP-010 "Views stored through a `mut_view` argument", ADR-0059 amendment A4. Today the view escapes its
owner (T514g QA Follow-up 4, present at HEAD).

## Scope
- `compiler/own` (the call-site root pass and capability table, next to the A3 weak update of T514l):
  - **(i) Write-back.** At every call, for each argument whose instantiated type is (or contains)
    `mut_view<C>` with `C` containing a view type (a closure type counts when its environment holds a view), the
    argument's base local gains, as a weak update, the capabilities of every other view-containing argument. This
    covers fn items, generic instances, `self: mut_view<Self>` receivers, function values and closures.
  - **(ii) Transitivity.** `view(L)` / `mut_view(L)` / projections and reborrows of a local `L` that holds
    capabilities carry `L`'s held capabilities, so a result rooted in `L` (`vec_pop(mut_view(v))`) keeps them.
  - Held capabilities follow the holder's live range (AXS-CAP-009). Dropping a container whose element type
    contains a view is not a use of the viewed owners.
- Keep the analysis within the A2 widening rule (never drop a capability); `perf/own_scaling` must stay green.
- Existing Axiom sources: if the rule rejects a site under `compiler/` or `std/`, do not relax the rule and do not
  edit the site. Stop and report every site (file:line, code) as a blocker. The architect files fix tasks.
- Unblock (2026-12-13, architect — `_workspaces/reports/unblock-T514n.md`): ADR-0059 A4 is kept unchanged (0
  rejections in `compiler/` and `std/`; 771/777 in `tests/std/`). Update the 2 affected test sites atomically with
  T514n (preserving every assertion):
  - `tests/std/tensor_matrix/soa_bundles.ax`: in section 4, `d3` (declared line 61 for section 2) is reused in
    `soa3_from_aos_f32(view(aos_in), mut_view(d3))` after `aos_in` (line 86). Declare `aos_in` before `d3` (or use a
    fresh `Soa3MutView` declared after `aos_in`) so the destination holder does not outlive `aos_in`.
  - `tests/std/tensor_matrix/tensor_views.ax`: `flat.reshape_into_3d(mut_view(cube), ...)` (line 68) genuinely stores
    `out.data = self.data`, so `cube` holds a capability on `flat` while live (lines 68–74). Move the negative check
    `assert(!tt.reshape_into_1d(mut_view(flat), [6usize]))` (line 70) before `cube` is created (after line 66) or
    after `cube`/`p`'s last use (after line 78) so `mut_view(flat)` does not conflict with live `cube`.

## Acceptance
- [ ] `tests/ui/cap_store_via_mut_view/` (expected diagnostics; one per case):
  - `let mut v = vec_new(); { let s = S { x: 1u32 }; vec_push(mut_view(v), view(s.x)) } let r = vec_pop(mut_view(v)); use(r)` → `AX_CAP_OUTLIVES_OWNER`.
  - `vec_push(mut_view(v), view(s.x)); let r = vec_pop(mut_view(v)); consume(s); use(r)` → `AX_CAP_OUTLIVES_OWNER` (transitivity).
  - The same two with a closure capturing `view(s)` pushed into a `Vec` of closures → `AX_CAP_OUTLIVES_OWNER`.
  - A user `fn put(dst: mut_view<Holder>, x: view<u32>)` (where `Holder` has a `view<u32>` field), called with
    `view(y)` of a shorter-lived `y`, after which `dst`'s local is used → `AX_CAP_OUTLIVES_OWNER`.
  - A method receiver `h.set(view(y))` with `self: mut_view<Self>` → same.
  - `vec_push(mut_view(v), view(s.x)); s.x = 2u32; use(v)` → `AX_CAP_CONFLICT_MUT` (AXS-CAP-011 while the holder is live).
- [ ] Positive ui tests (no diagnostic): push/pop of views whose owner outlives the `Vec`; `Vec<u32>` pushes
  (no view element type, no write-back); a holder whose last use precedes the owner's death; owner write after
  the holder's last use.
- [ ] `tests/run/cap_store_via_mut_view/`: legal `Vec<view<u32>>` building and reading programs; interp, native,
  native-O1 with exact `stdout:` and a non-zero `exit:`.
- [ ] `tests/ui/cap*`, `tests/run/cap*`, `tests/ui/own`, `tests/run/own`, `tests/ui/closure`, `tests/run/closure`,
  `tests/ui/slice`, `tests/run/slice`, all of `tests/std`, `perf/own_scaling`, the selfhost groups `own`, `cap`,
  `own_mir_verify` pass. List any verdict change in the report.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514n-report.md` with an exact `## Files changed`.

## Out of scope
- Per-element/per-field precision (ADR-0059 A3 option (b), A4 option (c)); container relocation
  (`AX_CAP_CONTAINER_RELOC`); new diagnostic codes; owner moves (T514h).

## Notes
- Source: `_workspaces/reports/T514g-qa.md` §Follow-ups 4. The QA probes were not kept in the tree; the snippets
  above are canonical.
- Depends on T514l because it builds on the A3 weak update and multi-capability aggregates. The rest of
  `compiler/own` is shared with T514h, T514l and T514o; the scheduler serialises them.

## Log
- 2026-12-10 created by architect (triage of T514g QA Follow-up 4, ADR-0059 A4)
- 2026-12-13 17:51:23 started (attempt 1) T514n-impl
- 2026-12-13 20:11:41 block: existing tests/std/tensor_matrix sites rejected by ADR-0059 A4 (soa_bundles.ax:94 AX_CAP_OUTLIVES_OWNER, tensor_views.ax:70 AX_CAP_CONFLICT_MUT) outside T514n paths
- 2026-12-13 20:13:56 unblocked (cycle 1) ADR-0059 A4 kept; added tests/std/tensor_matrix/{soa_bundles,tensor_views}.ax to T514n paths for atomic test-ordering fix
- 2026-12-13 21:00:32 started (attempt 1) T514n-impl
- 2026-12-13 22:28:05 accepted by QA -> done
