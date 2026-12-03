---
id: T501c
title: Fix — `@addr`/`@at` defined-layout check is recursive (ADR-0053 D1); SPEC-50 text for ADR-0053
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T501a]
priority: 153
status: done
attempts: 1
paths: [tests/ui/unsafe/addr_layout_recursive]
locks: [compiler/types/typeck.ax, spec/SPEC-50-unsafe-ub-ffi.md]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0053-addr-overlay-layout-recursion-and-shadow-aliasing.md, spec/decisions/ADR-0001-fixed-address-declarations.md]
covers: [REQ-OWNER-003, REQ-OWNER-008]
started: 2026-12-03 15:48:30
finished: 2026-12-04 00:07:40
---
# T501c — recursive layout check for fixed-address declarations

## Goal
Apply ADR-0053 D1: `tc_type_has_defined_layout` (`compiler/types/typeck.ax:14493`) accepts a default-representation
struct or tuple with at most one sized field without checking that field, so `struct Outer { p: Pair }` (with a
default-repr two-field `Pair`) is accepted for `@addr(0x4000_0000) unsafe static mut O: Outer;` (T501a-QA N2).

## Scope
- Recurse into every field of structs and tuples, every variant payload of enums, for default and `@repr(C)` types
  alike (arrays already recurse). The `AX_UNSAFE_INVALID_AT_LAYOUT` message names the field path.
- SPEC-50: AXS-UNS-024 rule 3 states the recursive rule (ADR-0053 D1); AXS-UNS-025 gains the ADR-0053 D2 note
  (read-only shadow storage is implementation-defined; addresses differing only in bit 44 may share storage natively).

## Acceptance
- [ ] ui tests under `tests/ui/unsafe/addr_layout_recursive/`: rejected — `Outer { p: Pair }`, `@repr(C)` struct holding
  a default multi-field struct, tuple `(Pair,)`; accepted (run, exact `stdout:`) — `struct Reg { v: u32 }`, `@repr(C)`
  inside `@repr(C)`, `[4]Reg`.
- [ ] `tests/ui/unsafe/addr_align_layout`, `tests/run/unsafe/addr_native`, `tests/run/unsafe/oracle_ub` PASS unchanged;
  any fallout is listed in the report.
- [ ] Selfhost groups `types`, `typeck` PASS.

## Out of scope
- Changing the shadow mechanism (ADR-0053 D2 documents it only).

## Notes
- Source: `_workspaces/reports/T501a-qa.md` N2, ADR-0053.

## Log
- 2026-12-03 created by architect (T311 gate review; T501a-QA N2, ADR-0053)
- 2026-12-03 15:48:30 started (attempt 1) T501c-impl
- 2026-12-04 00:07:40 accepted by QA -> done
