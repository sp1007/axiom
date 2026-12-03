---
id: T501b
title: Fix — oracle checks an item-scope dynamic `@addr(static_addr(S) + off)` static when it is bound (invalid_fixed_addr)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T501a, T502]
priority: 153
status: done
attempts: 1
paths: [tests/run/unsafe/oracle_ub/item_dynamic_addr_outside_object.ax, tests/run/unsafe/oracle_ub/item_dynamic_addr_inside_object.ax]
locks: [compiler/interp/value.ax, compiler/interp/interp.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0034-oracle-independence.md]
covers: [REQ-OWNER-008]
started: 2026-12-03 11:40:31
finished: 2026-12-03 15:48:01
---
# T501b — bind-point check for item-scope dynamic `@addr` statics in the oracle

## Goal
T501a-QA N1: an item-scope `@addr(static_addr(S) + off) unsafe static mut X` whose address lies outside every live
object compiles (correct since T501a) but the oracle reports `AX_UNSAFE_INTERP_UB invalid provenance` only at the first
access, while the block-scope form already reports the binding as an invalid fixed address. SPEC-50 AXS-UNS-024 rule 3
(last bullet) requires the oracle to verify a dynamic address *when it is bound*, with `data.ub_kind =
"invalid_fixed_addr"`. Native behaviour (access to an unmapped address) is UB and is not changed.

## Scope
- In the oracle, evaluate module-level dynamic `@addr` expressions at module initialisation (AXS-UNS-024 rule 2) and run
  the same validity check as the block-scope path (non-zero, aligned, inside a live object or a valid fixed-address
  backing per AXS-UNS-025 item 2); report `invalid_fixed_addr` at that point.
- An item-scope dynamic static inside a live object keeps working in oracle and native (regression test).

## Acceptance
- [ ] `item_dynamic_addr_outside_object.ax`: oracle-UB test expecting `AX_UNSAFE_INTERP_UB` with
  `invalid_fixed_addr` (interp only, as the other `tests/run/unsafe/oracle_ub` UB tests are by their accepted reason).
- [ ] `item_dynamic_addr_inside_object.ax`: interp + native + native-O1, exact `stdout:`.
- [ ] Existing `tests/run/unsafe/oracle_ub`, `tests/run/unsafe/addr_native`, `conformance/p11` PASS (interp changes reach
  every run test; use the `compiler/interp` affected-map row).

## Out of scope
- Native-side checks (no hidden runtime checks in release native code).

## Notes
- Source: `_workspaces/reports/T501a-qa.md` N1, `_workspaces/reports/T311-qa.md`.

## Log
- 2026-12-03 created by architect (T311 gate review; T501a-QA N1)
- 2026-12-03 11:40:31 started (attempt 1) T501b-impl
- 2026-12-03 15:48:01 accepted by QA -> done
