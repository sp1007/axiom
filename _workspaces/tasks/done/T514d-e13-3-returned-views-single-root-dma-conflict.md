---
id: T514d
title: E13.3 sema — returned view/mut_view rooted in self or one view parameter (AXS-CAP-010), fn(mut_view<T>) call-signature verify, AX_CAP_DMA_ACTIVE_CONFLICT
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514]
priority: 162
status: done
attempts: 1
paths: [compiler/own, compiler/diag/code.ax, compiler/diag/explain, compiler/own_mir_verify, compiler/verify/verifier.ax, tests/ui/cap_return_view, tests/run/cap_return_view, tests/std/freestanding_core/ui_dma_write_while_active.ax, tests/std/freestanding_core/ui_dma_read_while_active.ax]
locks: []
spec: [spec/SPEC-11-capability.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, spec/decisions/ADR-0014-ownership-capabilities-drop-semantics.md, 0246, tasks/0380]
covers: [REQ-OWNER-011, REQ-CAP-140, REQ-CAP-143]
started: 2026-12-09 03:16:02
finished: 2026-12-09 09:36:54
---
# T514d — Returned views (AXS-CAP-010) and the DMA conflict diagnostic

## Goal
Functions can return `view<T>` / `mut_view<T>` derived from `self` or from their single view parameter,
with the borrow extended at the call site (SPEC-11 AXS-CAP-010, ADR-0058 D1), so SPEC-52 Example 2
`dma_buf.as_mut_view()`, SPEC-51 `MaybeUninit.write -> mut_view<T>` and accessor methods are expressible.
CPU access to a `DmaBuffer` during a transfer reports `AX_CAP_DMA_ACTIVE_CONFLICT` (ADR-0058 D5).

## Scope
- Signature check (replace the blanket rejection in `compiler/own_mir_verify/session.ax`
  `check_fn_stored_view_escape`): root = `self: view|mut_view<Self>` receiver, else the only view-typed
  parameter; `mut_view` return needs a `mut_view` root; otherwise `AX_TYPE_STORED_VIEW_ESCAPE`.
- Callee check: every returned view derives from the root (projection, reborrow, root-returning call);
  a view of a local / by-value parameter → `AX_CAP_OUTLIVES_OWNER`.
- Caller check (`compiler/own/cap.ax`): the returned value is a reborrow of the root argument for its whole
  live range; conflicts → `AX_CAP_CONFLICT_MUT` / `AX_CAP_CONFLICT_READ`, outliving → `AX_CAP_OUTLIVES_OWNER`.
- Fix `AX_VERIFY_CALL_SIGNATURE` on calls through a function-pointer type with a `mut_view<T>` parameter
  (T514 report §Follow-ups 3).
- `AX_CAP_DMA_ACTIVE_CONFLICT` (new code in `compiler/diag/code.ax`, explain text) instead of
  `AX_MOVE_USE_AFTER_MOVE` when the moved-from place has type `std.core.dma.DmaBuffer<T>` and was moved into a
  `std.core.dma.DmaTransfer<T>`; re-pin the two existing tests
  `tests/std/freestanding_core/ui_dma_write_while_active.ax` / `ui_dma_read_while_active.ax` to the new code.
- Update any existing test that pins `AX_TYPE_STORED_VIEW_ESCAPE` on a signature that is now valid (list them
  in the report; if one lies outside `paths:`, report it as a blocker with the exact file).

## Acceptance
- [ ] `tests/ui/cap_return_view/`: every AXS-CAP-010 row of the SPEC-11 test matrix (two roots, no root,
  `mut_view` from `view` root, view of a local, caller conflict while the returned view lives, outlives at the
  caller), each pinning its diagnostic code; plus `AX_CAP_DMA_ACTIVE_CONFLICT` read and write cases.
- [ ] `tests/run/cap_return_view/`: accessor methods returning `view`/`mut_view` into struct fields and array
  elements, chained (`a.inner().first()`), generic (`fn get<T>(self: view<Vec2<T>>) -> view<T>`), across two
  modules; a write through a returned `mut_view` is observed by the owner; interp, native, native-O1 with
  observable stdout/exit checks.
- [ ] A call through `fn(mut_view<T>)` function-pointer value runs in interp and native.
- [ ] The self-host compiler still builds to a fixed point (`build_axiomc.py` FIXED-POINT OK).
- [ ] Report `_workspaces/reports/T514d-report.md` with exact `## Files changed`.

## Out of scope
- Explicit lifetime syntax or multi-root returns (ADR-0058 Revisit); changing `Str`/slice return rules;
  `std/` edits (T514e adds `DmaBuffer.as_mut_view`).

## Notes
- If the type checker (`compiler/types`) also rejects view returns, report the exact site as a blocker rather
  than widening `paths:` (the architect will add it).
- Build/test in the snapshot (`python tools/build_axiomc.py --out build-snap-T514d/build`).

## Log
- 2026-12-09 created by architect (triage of T514 follow-ups, ADR-0058 D1, D5)
- 2026-12-09 03:16:02 started (attempt 1) 
- 2026-12-09 09:36:54 accepted by QA -> done
