---
id: T558c
title: E14.2 — Compiler POD ids derive `Copy`; retire `dc_is_bootstrap_copy_pod`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558a, T558b]
priority: 176
status: done
attempts: 1
paths: [compiler/source/span.ax, compiler/kernel/id.ax, compiler/mir/mir.ax, compiler/types/derive_check.ax, tests/selfhost/bundle_common.py]
spec: [spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md]
covers: []
started: 2026-12-27 09:10:26
finished: 2026-12-27 09:59:21
---
# T558c — E14.2 — Compiler POD ids derive `Copy`; retire `dc_is_bootstrap_copy_pod`

## Goal
Remove the `BOOTSTRAP-SHORTCUT` that T558 needed in `compiler/types/derive_check.ax`.

## Scope
- Add `@derive(Copy)` to `Span` (`compiler/source/span.ax`), `StrId`, `FileId`, `NodeId`, `SymbolId`, `TypeId`
  (`compiler/kernel/id.ax`) and `MirBbId` (`compiler/mir/mir.ax`), all plain integer structs without `Drop`.
- Delete `dc_is_bootstrap_copy_pod` and its caller. Adjust `tests/selfhost/bundle_common.py` only where its source rewriting depends on
  the old declarations.

## Acceptance
- [ ] `grep -rn "dc_is_bootstrap_copy_pod\|BOOTSTRAP-SHORTCUT (T558" compiler` is empty.
- [ ] `tests/ui/derive` passes, including `qa_user_pod_name_err.ax`.
- [ ] axiom0 still builds axiomc1; `FIXED-POINT (O1) OK`; `memgate` PASS; full task gate passes.
- [ ] Report `_workspaces/reports/T558c-report.md` with exact `## Files changed`.

## Out of scope
- Removing the now unneeded `TypeId { v: x.v }` copies in the compiler; editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-27 09:10:26 started (attempt 1) T558c-impl
- 2026-12-27 09:59:21 accepted by QA -> done
