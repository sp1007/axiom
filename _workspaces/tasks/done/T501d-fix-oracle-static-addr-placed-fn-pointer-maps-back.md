---
id: T501d
title: Fix — oracle maps a pointer to an `@addr(static_addr(S) + off) fn` back to the function (pointer identity and call)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504a, T505]
priority: 153
status: done
attempts: 1
paths: [tests/run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_identity.ax, tests/run/unsafe/addr_native/dynamic_fn/static_addr_fn_ptr_call.ax, tests/conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax]
locks: [compiler/interp/interp.ax, compiler/interp/value.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0034-oracle-independence.md]
covers: [REQ-OWNER-008]
started: 2026-12-03 21:09:41
finished: 2026-12-04 02:14:20
---
# T501d — oracle pointer value of a `static_addr`-based placed fn

## Goal
T504a-QA follow-up 1 / T505-QA F-1. For `@addr(static_addr(S) + off) unsafe fn g`, natively `(p as usize) == static_addr(S) + off`
for `p = g` and a call through `p` reaches `g`. In `--interp` the pointer value of `g` is not the placed address and does not map
back to `g`: `interp_find_placed_item` (`compiler/interp/interp.ax:1646`) only knows constant placements (`PlacementAddr.Const`),
not the dynamic ones bound at run time. SPEC-50 AXS-UNS-025 rule 1 requires `fn_addr(f) == addr_of(f) == (f as usize) == A` and
INV-ORACLE-002 requires oracle and native to agree; the pointer-identity and pointer-call checks are asserted nowhere today
(the T505 suite and `static_addr_fn_ptr_call.ax` deliberately omit them).

## Scope
- The oracle records the bound address of every dynamic `@addr(<expr>) fn` (both `fn_addr(foo) + off` and `static_addr(S) + off`)
  in its `addr <-> FnId` table when the expression is evaluated, so that a function-pointer value cast to `usize` equals `A` and a
  call through a pointer whose address equals `A` runs `g`.
- Remove the xfail from `static_addr_fn_ptr_identity.ax`, switch it to `modes: interp native`, and add the pointer-identity and
  pointer-call lines to `static_addr_fn_ptr_call.ax` and to `req_owner_008_dynamic_addr_fn.ax` (T505), deleting the
  "not part of the contract" comments there.

## Acceptance
- [ ] `static_addr_fn_ptr_identity.ax` has no `xfail:`; `modes: interp native`; exact `stdout:`; PASS interp, native, native-O1.
- [ ] `static_addr_fn_ptr_call.ax` and `req_owner_008_dynamic_addr_fn.ax` assert `(p as usize) == static_addr(S) + off` and a call
  through `p`; PASS in all three legs.
- [ ] `tests/run/unsafe`, `tests/conformance/p13/e13_1_unsafe_ffi_addr`, `tests/conformance/p11` PASS.

## Out of scope
- Native behaviour (already correct since T504a); foreign callers (see T504d).

## Notes
- Source: `_workspaces/reports/T504a-qa.md` follow-up 1, `_workspaces/reports/T505-qa.md` F-1.
- The xfail repro `static_addr_fn_ptr_identity.ax` was added by the T505 QA gate (interp only while the oracle is wrong).

## Log
- 2026-12-03 created by axiom-qa (T505 gate)
- 2026-12-03 21:09:41 started (attempt 1) T501d-impl
- 2026-12-04 02:14:20 accepted by QA -> done
