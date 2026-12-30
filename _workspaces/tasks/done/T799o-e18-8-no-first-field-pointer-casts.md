---
id: T799o
title: E18.8 — The compiler and std take the address of a value from the value, not from its first field
phase: P18-compiler-architecture-2-0
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558i, T651f, T799l]
priority: 10
status: done
attempts: 1
paths: [compiler/backend/session.ax, compiler/types/check/unsafe_check.ax, compiler/types/check/profiles.ax, compiler/types/check/thir_emit.ax, compiler/types/typeck.ax, compiler/driver/pipeline.ax, compiler/interp_opt/session.ax, compiler/own_mir_verify/session.ax, compiler/own/unsafe.ax, compiler/mir/builder.ax, compiler/mir/drop.ax, compiler/target/x64/isel.ax, compiler/interp/interp.ax, compiler/typeck_traits/session.ax, compiler/lir/lir.ax, compiler/lir/builder.ax, compiler/hir/lower.ax, std/sync/mutex.ax, std/sync/rwlock.ax, tools/archcheck.py, tools/archcheck_rules.txt, tools/tests/archcheck, compiler/driver/stages/build.ax, compiler/driver/stages/frontend.ax, compiler/driver/stages/objemit.ax, compiler/interp/exec/stmt.ax, compiler/mir/lower/control.ax, spec/invariants.md]
spec: [spec/SPEC-51-raw-memory-volatile-mmio-layout.md, spec/invariants.md]
covers: [REQ-OWNER-014]
started: 2026-12-28 22:26:37
finished: 2026-12-29 00:00:05
---
# T799o — E18.8 — The compiler and std take the address of a value from the value, not from its first field

## Goal
A new field in a struct of the compiler can no longer make a wrong pointer. The compiler sorts the fields of a struct, so a named field is at offset 0 only by accident. Casts like
`address_of(thir.interner.arena.head) as *const Thir` depend on this accident; the first patch of T799 added a field and crashed (2026-12-24). T799e, T799f, T799g and T799i add fields to exactly these structs.

## State (counted 2026-12-25)
`grep -rnE "address_of(_mut)?\([a-z_]+(\.[a-z_0-9]+)+\) as \*(const|mut) [A-Z]" compiler std --include=*.ax` gives 107 lines in 20 files. About 100 are such casts
(`Thir`, `HirFile`, `StrInterner`, `Arena`, `DiagSink`, `SourceDatabase`, `TypeInterner`, `ResolveMap`, `DiagBuffer`, `MirBodyMap`); the ones in `std/sync` (`self.data` as `*mut T`) and `address_of(ctx.hir) as *const HirFile` name the wanted
member itself and are right. The other 70 lines of the older count take the address of a whole local value and are right too.

## Scope
- Sort the 107 lines into "wanted member" and "stands for the whole struct"; the list goes into the report.
- Replace the second kind by the address of the whole value: `address_of(*x)` for a `view` / `mut_view` parameter, `address_of(x)` for a place. The form is in use (`compiler/kernel/interner.ax`, `compiler/interp/interp.ax`). Where one helper function
  serves many lines, use it. No copy of the struct may arise: check the MIR of one example of each form with axiom0 and with axiomc.
- Look for the same assumption in other spellings: `(p as usize) as *mut Struct` of a field address, `*(address_of(*s) as *const *const u8)` that reads the first field through the address of the whole (`interner.ax`). Fix or justify.
- `archcheck`: a rule over `compiler/` and `std/` that reports a cast of the address of a member to a pointer to a struct type, with an allow-list that carries a reason for each entry. archcheck reads C today; this is a small textual check.

## Acceptance
- [ ] The grep gives only allowed lines; `python tools/archcheck.py` reports 0 violations; its self-test has one bad and one allowed example.
- [ ] Proof: with an 8-byte field added to `Thir`, `HirFile`, `StrInterner`, `Arena` and `DiagSink` (scratch copy, not committed) the compiler builds itself and passes `tests/smoke.list`.
- [ ] The compiled bundle of a fixed input is byte-identical with the compilers before and after; `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; memgate PASS; the task gate passes.
- [ ] Report `_workspaces/reports/T799o-report.md` with exact `## Files changed`.

## Out of scope
- Changing the layout rule or giving compiler structs `@repr(C)`. `docs/`, `bootstrap/axiom0/`.

## Notes
- Run it alone on `compiler/`: many files, small edits. Do it before T799f and T799i add their fields.

## Log
- 2026-12-25 created by architect (arch-findings-1225; found by T799)
- 2026-12-28 22:26:37 started (attempt 1) T799o-impl
- 2026-12-29 architect unblock: impl proved the remaining 15 first-field casts sit in 5 files split out after this task was written, and that they are live bugs (padding Thir/HirFile/StrInterner/Arena/DiagSink by 8 bytes miscompiles the self-build). paths extended with those 5 files plus spec/invariants.md for the INV-LAYER-009 entry; re-run impl round 1.
- 2026-12-29 00:00:05 accepted by QA -> done
- 2026-12-30 10:14:57 reconciled: nothing to commit (already in history under another subject)
