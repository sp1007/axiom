---
id: T514m
title: E13.3 MIR fix — nested closure re-capture of an enclosing capture emits &(*_v), outer capture mode includes nested uses; drop the cap.ax reborrow workarounds
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T514c, T514g]
priority: 10
status: done
attempts: 1
paths: [compiler/mir/builder.ax, compiler/own/cap.ax, compiler/own/init.ax, compiler/types/typeck.ax, tests/run/closure_nested_capture, tests/ui/closure_nested_capture]
locks: []
spec: [spec/SPEC-71-alias-escape-promotion.md, spec/SPEC-11-capability.md, spec/decisions/ADR-0059-view-roots-generic-closure-owner-access.md, tasks/0615]
covers: [REQ-CORE-3026, REQ-OPT-386]
started: 2026-12-10 15:31:22
finished: 2026-12-10 20:58:32
---
# T514m — Nested closure re-capture miscompile

## Goal
A closure nested in another closure that captures a variable the enclosing closure already captured by
`view`/`mut_view` reads and writes the original variable, in the interpreter and natively. Today the MIR builder
(`compiler/mir/builder.ax`, the capture-operand loop near line 16020, `cmode == CAP_VIEW || cmode == CAP_MUT_VIEW`)
emits `_d = &_v` / `_d = &mut _v`, where `_v` is the enclosing closure's capture parameter (already a pointer), so
`_d` points at the slot holding the pointer. The result is a runtime miscompile at HEAD (T514g QA Follow-ups 1
and 7).

## Scope
- MIR builder: when the capture source place resolves to a capture parameter of the enclosing closure whose type
  is already `view<T>` / `mut_view<T>` (the re-capture case), emit the capture operand as a reborrow of the
  pointee, `_d = &(*_v)` / `_d = &mut (*_v)` (a `Deref` projection on `_v`), so `_d` has the same type and target
  as `_v`. Plain (non-nested) captures are unchanged.
- Capture mode (typeck, `scan_expr_captures` in `compiler/types/typeck.ax`): an outer closure's capture mode for a
  variable is the strongest mode required by **any** use in its body, uses inside nested closures included
  (SPEC-71 AXS-ESC-012: the mode is derived from actual uses in the body; a nested closure's write is a write in
  the outer body). Today `let mut outer = || { let mut g = || { x = x + 10u32 }; g() }; outer(); return x` returns
  1 because the outer closure captures `x` by copy. Fix it so the outer closure captures `x` by `mut_view`. A
  nested *move* capture makes the outer capture a move.
- Remove the T514g workarounds that existed only because of the wrong MIR shape: `cap_ref_is_reborrow` and
  `cap_ref_is_mut_recapture` and their call sites in `compiler/own/cap.ax`, and the re-capture special case in
  `rv_ref_prov` (`compiler/own/init.ax`, the comment referencing `cap_ref_is_reborrow`). The checker must reach
  the same verdicts through its ordinary handling of `&(*_v)` / `&mut (*_v)` reborrows. If it does not, fix the
  generic reborrow handling. Do not add a new special case.

## Acceptance
- [ ] `tests/run/closure_nested_capture/` run tests (interp, native, native-O1, exact `exit:` non-zero and/or
  exact `stdout:`; WEAK-NATIVE 0):
  - `struct S { x: u32, y: u32 }`; `let s = S { x: 3u32, y: 40u32 }; let outer = || -> u32 { let inner = || -> u32 { s.x + s.y }; inner() }; return outer() as i32` → `exit: 43`.
  - `let mut x = 1u32; let mut outer = || -> u32 { x = x + 1u32; let mut g = || { x = x + 10u32 }; g(); x }; return outer() as i32` → `exit: 12`.
  - `let mut x = 1u32; let mut outer = || { let mut g = || { x = x + 10u32 }; g() }; outer(); return x as i32` → `exit: 11` (outer capture mode from the nested write).
  - three nesting levels, each re-capturing `x` (one by `view`, one by `mut_view`), printing the value seen at
    every level → exact `stdout:`.
  - a nested re-capture of a struct field projection (`s.y`) and of a captured `view` parameter → exact values.
- [ ] `tests/ui/closure_nested_capture/`: a MIR golden or `--emit=mir` check (whichever the existing closure
  tests use) showing that the nested capture operand is `&(*_N)` / `&mut (*_N)`, not `&_N`.
- [ ] `grep -n "cap_ref_is_reborrow\|cap_ref_is_mut_recapture" compiler/` finds nothing, and `rv_ref_prov` has no
  re-capture special case.
- [ ] Guard tests unchanged and passing with the same verdicts: `tests/ui/cap_return_view_closure/qagate_*nested*`,
  `tests/ui/cap_return_view_closure/qagate_r1_*`, all of `tests/ui/cap_return_view_closure`,
  `tests/run/cap_return_view_closure`, `tests/ui/closure`, `tests/run/closure`, `tests/ui/cap*`, `tests/run/cap*`,
  `tests/ui/own`, `tests/run/own`, `tests/mir`, `tests/verify`, and the selfhost groups `mir`, `own`, `cap`,
  `types`.
- [ ] `python tools/build_axiomc.py` reaches `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T514m-report.md` with an exact `## Files changed`.

## Out of scope
- New diagnostics or capture syntax; closure ABI/environment layout changes beyond the capture operand; the loop
  liveness false positive (T514o); views stored through `mut_view` arguments (T514n).

## Notes
- Repros come from `_workspaces/reports/T514g-qa.md` §Follow-ups 1 and 7. Under the broken lowering the first
  repro gave native 0 and interp 64, varying between builds, because it reads pointer bits as data.
- `ClosureCapture.ty` is `view<T>` of the symbol type, and the interner never collapses `view<view<T>>`. The
  equal-type test that T514g used to detect the re-capture is a valid way to recognise the case in the builder.
- `compiler/mir/builder.ax` is held by T514c (in its gate), hence the dependency.
- Priority 10: a wrong-code bug at HEAD in a self-hosted compiler. It is the highest priority that does not run alone.

## Log
- 2026-12-10 created by architect (triage of T514g QA Follow-ups 1 and 7)
- 2026-12-10 15:31:22 started (attempt 1) 
- 2026-12-10 20:58:32 accepted by QA -> done
