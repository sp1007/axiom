---
id: T504f
title: Fix — placed-fn call redirect uses one shared helper per module (linear code growth, no per-call-site chain)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504a]
priority: 155
status: done
attempts: 1
paths: [tests/run/unsafe/addr_native/dynamic_fn/qa_many_placed_call_sites.ax]
locks: [compiler/lir/builder.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md]
covers: [REQ-OWNER-008]
started: 2026-12-05 14:05:04
finished: 2026-12-05 19:08:55
---
# T504f — shared redirect helper for placed-fn calls

## Goal
T504a-QA follow-up 4. `lb_redirect_placed_callee` (`compiler/lir/builder.ax:2611`) emits a comparison chain over every placed function
at every indirect call site, so code size and compile time grow with `placed_fns x call_sites` (measured: 128 placed fns x 128 call
sites = 16.8 s compile, 1.6 MB). A program that uses a table of placed functions (an interrupt vector table, hooks) is realistic.

## Scope
- Emit one shared helper per module (or one lookup table keyed by the placed address) that maps a callee address to the real
  entry, and make each indirect call site call it; modules with no non-literal placed fn emit nothing (as today).
- Behaviour is unchanged: all `tests/run/unsafe/addr_native/dynamic_fn` tests keep passing in interp, native, native-O1.

## Acceptance
- [ ] `qa_many_placed_call_sites.ax`: 64 placed functions called through pointers from 64 call sites, interp + native + native-O1, exact `stdout:`; native compile time below 5 s and object size growth linear (record both in the report).
- [ ] `tests/run/unsafe`, `tests/run/ffi`, `tests/link/dll`, `tests/link/gnu_ld_t504`, `tests/conformance/p13/e13_1_unsafe_ffi_addr` PASS.

## Out of scope
- Foreign callers of placed addresses (T504d).

## Notes
- Source: `_workspaces/reports/T504a-qa.md` follow-up 4 (optional there; filed so it is not lost).

## Log
- 2026-12-03 created by axiom-qa (T505 gate)
- 2026-12-05 14:05:04 started (attempt 1) t504f-impl
- 2026-12-05 19:08:55 accepted by QA -> done
