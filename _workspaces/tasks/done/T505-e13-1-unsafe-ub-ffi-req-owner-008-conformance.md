---
id: T505
title: E13.1 — Unsafe, UB, provenance, FFI & REQ-OWNER-008 address-placement conformance suite
phase: P13-low-level-systems-unsafe-frees
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: [T501, T502, T503, T504, T542, T504a, T501a]
priority: 154
status: done
attempts: 1
paths: [tests/conformance/p13/e13_1_unsafe_ffi_addr]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0034-oracle-independence.md]
covers: [REQ-OWNER-008, REQ-FFI-014, REQ-FFI-017, REQ-FFI-030, REQ-FFI-033, REQ-FFI-040, REQ-FFI-055, REQ-FFI-057, REQ-FFI-064, REQ-FFI-067, REQ-FFI-068, REQ-FFI-076, REQ-FFI-077, REQ-FFI-079, REQ-FFI-084, REQ-FFI-086, REQ-FFI-089, REQ-FFI-092, REQ-FFI-100, REQ-FFI-109, REQ-FFI-111, REQ-FFI-112, REQ-FFI-114, REQ-FFI-116]
started: 2026-12-03 11:01:12
unblocks: 1
finished: 2026-12-03 11:40:08
---
# T505 — E13.1 — Unsafe, UB, provenance, FFI & REQ-OWNER-008 address-placement conformance suite

## Goal
Certify E13.1 exit criteria with an end-to-end conformance suite covering `unsafe` rules, pointer provenance, FFI/ABI boundaries, and `REQ-OWNER-008` address introspection and `@addr(<expr>)` placement.

## Scope
- Create positive and negative conformance tests in `tests/conformance/p13/e13_1_unsafe_ffi_addr` covering `unsafe` blocks/fns/traits, raw pointer provenance and aliasing rules, raw-pointer-to-`view`/`mut_view` boundaries, and `@repr(C)`/`@repr(transparent)` FFI interop.
- Create dedicated differential (`--interp` and native) conformance tests for **`REQ-OWNER-008`**: `fn_addr(f) -> usize`, `static_addr(s) -> usize`, `address_of(v) as usize`, and `@addr(<expr>)` fixed-address placement on `static`, `let`, and `fn`, explicitly testing dynamic expressions (`let base = fn_addr(foo); @addr(base + 0x100) static mut REG: u32;`) and round-trip assertions (`fn_addr(isr) == 0x2000_0000usize`).

## Resume notes (architect, unblock-T505)
- The suite from attempt 1 is on disk (untracked) under `tests/conformance/p13/e13_1_unsafe_ffi_addr/`; keep it and
  re-run it once T504a and T501a are accepted. `req_owner_008_dynamic_addr_fn.ax` must then pass natively (no `xfail:`).
- Add the coverage the fixes enable: restore the safe `fn` -> `unsafe fn` pointer coercion (item and pointer) in
  `unsafe_boundary_positive.ax` and the converse `AX_TYPE_MISMATCH` case in a `ui_` test (AXS-UNS-004 rule 3, T501a F1);
  a `ui_` test for `AX_UNSAFE_MISALIGNED_AT` / `AX_UNSAFE_INVALID_AT_LAYOUT` (AXS-UNS-024 rule 3, T501a F2); and
  `@addr(static_addr(S) + off) fn` in the dynamic-fn differential test (T501a F4 + T504a).

## Acceptance
- [ ] All positive and negative tests in `tests/conformance/p13/e13_1_unsafe_ffi_addr` pass in both `--interp` and native modes with `0 WEAK-NATIVE`.
- [ ] `REQ-OWNER-008` round-trip assertions (`fn_addr(isr) == 0x2000_0000usize`, `static_addr`, `address_of(v) as usize`, and dynamic `@addr(base + 0x100)` on `static`, `let`, and `fn`) pass identically in oracle and native.
- [ ] Report `_workspaces/reports/T505-report.md` with exact `## Files changed`.

## Out of scope
- Unrelated epics; editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P13 (`P13-low-level-systems-unsafe-frees`). `bootstrap/axiom0` is frozen at tag `axiom0-frozen` (ROADMAP R3); all compiler and library changes live in `compiler/` (within the `SPEC-00 §9` self-host subset so `axiom0` builds Stage 1) and `std/`.
- Build and test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T505/build` and `python tools/axtest.py --compiler build-snap-T505/build/axiomc2.exe --exclude-requires axiom0-internal`).
- All Axiom source code and examples use canonical syntax (`axiom-syntax`): `=` for binding/assignment (no `:=`, no `var`), `.` for module/type paths (no `::`).

## Log
- 2026-11-03 01:58:00 created by T213 (P13 phase planning)
- 2026-11-26 architect: depends on T542 (oracle UB-06 capability-alias detector split from T502; the suite covers aliasing rules)
- 2026-12-02 09:44:25 started (attempt 1) axiom-qa
- 2026-12-02 13:18:00 requeue: restart (not charged: attempt refunded)
- 2026-12-02 13:18:23 started (attempt 1) T505-impl
- 2026-12-02 14:00:42 block: native @addr(<non-literal>) fn placement returns real address (lb_fn_placed_addr only honours literals); also F1 fn->unsafe fn coercion rejected, F2 AX_UNSAFE_MISALIGNED_AT/INVALID_AT_LAYOUT missing; see T505-report
- 2026-12-02 architect (unblock-T505): prerequisites T504a (native non-literal `@addr` fn placement, F3) and T501a (fn->unsafe fn coercion, MISALIGNED_AT/INVALID_AT_LAYOUT, static_addr in @addr fn; F1/F2/F4) added to depends; no xfail — REQ-OWNER-008 is certified only when native agrees
- 2026-12-02 14:02:46 unblocked (cycle 1) 
- 2026-12-03 11:01:12 started (attempt 1) T505-impl
- 2026-12-03 11:40:08 accepted by QA -> done
