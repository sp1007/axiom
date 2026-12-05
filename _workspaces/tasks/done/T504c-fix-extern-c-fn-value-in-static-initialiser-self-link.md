---
id: T504c
title: Fix — a `static` initialiser holding an `extern "C" fn` value self-links (`__ax_externc_*` undefined); document shadow aliasing
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504b]
priority: 153
status: done
attempts: 1
paths: [tests/run/ffi/static_extern_c_fn_table.ax]
locks: [compiler/backend/session.ax, compiler/lir/builder.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0053-addr-overlay-layout-recursion-and-shadow-aliasing.md]
covers: [REQ-FFI-034]
started: 2026-12-05 09:23:56
finished: 2026-12-05 14:04:44
---
# T504c — `extern "C" fn` values inside static initialisers

## Goal
T504b-QA N2 (pre-existing): `static TABLE: [2]extern "C" fn(*const i32, *const i32) -> i32 = [cmp_asc, cmp_desc];` where
`cmp_asc`/`cmp_desc` are `extern "C" fn` defined in the program fails to self-link: `AX_LINK_UNDEFINED_SYMBOL
'__ax_externc_cmp_asc' ... in function '__ax_static_32_TABLE'`. The static-initialiser lowering names the C-ABI symbol
with the `__ax_externc_` prefix (`compiler/backend/session.ax:1967`) that the definition never gets, unlike the direct
call path fixed by T504b.

## Scope
- Make static initialisers reference the same symbol the definition emits for a program-defined `extern "C" fn` (and
  keep `dll$sym` for imported `@link("dll")` functions). Self-link and GNU-ld cross-link must both work.
- ADR-0053 D2: the comment at `lb_fixed_xlat` (`compiler/lir/builder.ax:1742`–1830) states that the read-only shadow
  (`A ^ 2^44`) is implementation-defined and may alias another `@addr` object differing only in bit 44.

## Acceptance
- [ ] `tests/run/ffi/static_extern_c_fn_table.ax`: a static table of two program-defined `extern "C" fn` used with
  `qsort` (or called through the table), interp + native + native-O1, exact `stdout:`.
- [ ] `link/dll/gnu_ld_run.test` PASS (the new program is cross-linked by GNU ld too).
- [ ] `tests/run/ffi`, `tests/run/unsafe/addr_native` PASS; selfhost groups `backend`, `lir` PASS.

## Out of scope
- Changing the shadow mechanism.

## Notes
- Source: `_workspaces/reports/T504b-qa.md` N1, N2; ADR-0053.

## Log
- 2026-12-03 created by architect (T311 gate review; T504b-QA N1/N2)
- 2026-12-05 09:23:56 started (attempt 1) t504c-impl
- 2026-12-05 14:04:44 accepted by QA -> done
