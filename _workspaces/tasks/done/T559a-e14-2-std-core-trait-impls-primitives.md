---
id: T559a
title: E14.2 — std.core trait impls for floats, i128/u128, `Str` and `()`; `Clone` for primitives; `PartialOrd` and `Default`
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T557, T558b]
priority: 177
status: done
attempts: 1
paths: [std/core/cmp.ax, std/core/hash.ax, std/core/partial_ord.ax, std/core/default.ax, tests/std/core_impls]
spec: [spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md, spec/SPEC-41-floating-point.md]
covers: []
started: 2026-12-25 08:55:30
finished: 2026-12-25 16:24:11
---
# T559a — E14.2 — std.core trait impls for floats, i128/u128, `Str` and `()`; `Clone` for primitives; `PartialOrd` and `Default`

## Goal
The impls in std agree with the derive field rule (SPEC-61 AXS-RFL-021 §3) and with SPEC-41 AXS-FLT-005, so that a generic bound
`T: PartialEq` and a derive give the same answer for primitive types.

## Scope
- `PartialEq` for `f16`, `f32`, `f64` (IEEE), **no** `Eq`, `Ord` or `Hash` for them.
- `PartialEq`, `Eq`, `Ord`, `Hash` for `i128`, `u128`, `Str` (byte order) and `()`; `Clone` for every primitive and `Str`.
- `PartialOrd` (`partial_cmp -> Option<Ordering>`, `None` for NaN) and `Default` traits, with impls for the primitives as
  AXS-FLT-005 says for floats.

## Acceptance
- [ ] `tests/std/core_impls` (interp, native, native-O1; exact stdout): for each trait and type a call through a generic bound with
  pinned results, including NaN, `-0.0 == 0.0`, `i128`/`u128` values above 64 bits and an equal-prefix `Str` pair.
- [ ] Negative tests: `need<T: Eq>`, `need<T: Ord>` and `need<T: Hash>` reject `f32` and `f64` with `AX_TRAIT_UNSATISFIED_BOUND`.
- [ ] Full task gate passes with `0 WEAK-NATIVE`; report `_workspaces/reports/T559a-report.md` with exact `## Files changed`.

## Out of scope
- Impls for arrays and raw pointers (the generator of T558b handles these members itself); `Debug` and `Serialize` (T559).
- Compiler changes: if the solver or method lookup cannot use one of these impls, report it with a minimal program.
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 23:16:15 started (attempt 1) T559a-impl
- 2026-12-23 implementation complete; waits for T558b (primitive `Clone` changes the diagnostic of `ui/derive/table_copy_clone_err` under the old generator). Left to do: refresh the snapshot on a HEAD with T558b, run the full gate, finish the report
- 2026-12-23 05:07:15 requeue: implementation complete, waits for T558b; full gate still to run (not charged: attempt refunded)
- 2026-12-23 paths narrowed to the files the task changes, so that std/core/host.ax is free for T651e (architect, plan-linux-host-1223)
- 2026-12-25 08:55:30 started (attempt 1) T559a-impl
- 2026-12-25 16:24:11 accepted by QA -> done
