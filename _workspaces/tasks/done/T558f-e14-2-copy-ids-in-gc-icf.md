---
id: T558f
title: E14.2 — `compiler.link.gc_icf` compiles again under the derive field rule (`SectionId` / `SymbolId` are not `Copy`)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T558, T528a]
priority: 11
status: done
attempts: 1
paths: [compiler/obj/coff.ax, compiler/link/gc_icf, compiler/mir/mir.ax, compiler/verify/pass_contracts, tests/run/opt_pgo_gc, tests/conformance/p15/e15_6_lto_pgo_gc, _workspaces/baseline-failures.txt]
spec: [spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md]
covers: []
started: 2026-12-24 01:12:42
finished: 2026-12-24 06:36:20
---
# T558f — E14.2 — `compiler.link.gc_icf` compiles again under the derive field rule

## Goal
`run/opt_pgo_gc/opt_pgo_gc_engine.test` and `conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.test` pass again. Since T558 (field rule) they fail at HEAD
with `AX_DERIVE_FIELD_BOUND`: `SectionRelocEdge`, `SectionNode` and `IcfRecord` in `compiler/link/gc_icf/mod.ax` are `@derive(Copy)`, but `SectionId` in
`compiler/obj/coff.ax` has no `Copy` impl.

## Scope
- Make the typed ids of `compiler/obj/coff.ax` that these structs store `Copy` (plain `u32` wrappers without `Drop`), and fix what this shows.
- Check every module under `compiler/` that the axiomc bundle does not contain with the current compiler for further `AX_DERIVE_FIELD_BOUND` errors. Fix those under
  this task's `paths`; list the others in the report.

## Acceptance
- [ ] Both tests pass in the snapshot, with unchanged expectations, and their two lines are removed from `_workspaces/baseline-failures.txt`.
- [ ] `FIXED-POINT (O1) OK`; the full task gate passes.
- [ ] The report lists the modules checked. Report `_workspaces/reports/T558f-report.md` with exact `## Files changed`.


## Scope addition (2026-12-23, orchestrator, from the T651 gate)
- Eleven tests fail at HEAD for this cause, not two (the eleventh, `run/opt_alias/qa_t545_strict_interp.test`, in its cases `loop_vec` and `slp_vec`): the ids marked `T558f` in `_workspaces/baseline-failures.txt`. All must pass with unchanged expectations, and all their lines are removed.
- The types without a `Copy` impl are `SectionId` (`compiler/obj/coff.ax`), `MirLocalId` (`compiler/mir/mir.ax`) and `Fingerprint128` (`compiler/verify/pass_contracts/mod.ax`).
## Out of scope
- Changing the derive field rule (ADR-0066). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-23 created by the orchestrator from T559a's report (two gate failures at HEAD, missing from the baseline)
- 2026-12-24 01:12:42 started (attempt 1) T558f-impl
- 2026-12-24 06:36:20 accepted by QA -> done
