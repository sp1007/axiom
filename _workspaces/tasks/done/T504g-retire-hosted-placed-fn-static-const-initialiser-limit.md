---
id: T504g
title: Retire hosted bootstrap limit — relocate placed `@addr`/`@at` `fn` values in `static` and `const` initialisers
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T504a, T504c, T504d, T504f]
priority: 156
status: done
attempts: 1
paths: [tests/run/unsafe/addr_native/static_const_placed_fn]
locks: [compiler/backend/session.ax, compiler/lir/builder.ax, compiler/mir/builder.ax, compiler/mir/lower, compiler/interp/interp.ax, compiler/interp/exec, compiler/interp_opt/session.ax, compiler/driver/pipeline.ax, compiler/driver/stages, spec/SPEC-50-unsafe-ub-ffi.md]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0055-hosted-addr-fn-limits.md]
covers: [REQ-OWNER-008]
started: 2026-12-05 19:09:20
finished: 2026-12-06 09:10:10
---
# T504g — retire hosted bootstrap limit on placed `@addr`/`@at` `fn` values in `static` and `const` initialisers

## Goal
Retire `BOOTSTRAP-SHORTCUT(T504g)` (`ADR-0055 D2`, `SPEC-50 AXS-UNS-027`). In `--profile hosted` native builds, a defined `@addr(E)` /
`@at(E)` function `f` used as a function-pointer value in a scalar or aggregate `static`, `static mut`, or `const` initialiser must
yield its placed address `A = E` (`(slot as usize) == fn_addr(f) == A`) and remain callable through `slot(...)`, matching `--interp`
(`INV-ORACLE-002`).

## Scope
- **Hosted `static` and `static mut` initialisers (`compiler/backend/session.ax`, `compiler/lir/builder.ax`, `compiler/driver/pipeline.ax`):**
  - Extend `backend_emit_one_static_item` so any `static` whose initialiser transitively contains a defined `@addr`/`@at` placed `fn`
    is emitted into writable `.data` even when `is_mut == false` (alongside `backend_type_contains_atomic`).
  - During hosted module/program startup before user `main`/`@entry`, relocate every placed-`fn` slot in `static` / `static mut`
    initialisers (scalar `TY_FN`, arrays, structs, tuples, enum payloads) through `lb_fn_value` (evaluating `A = E` and installing the
    12-byte trampoline at `[A, A + 11]` whenever reservable/RWX) and store `A` into the slot.
  - Ensure the per-module placed-callee redirect helper (`T504f`) also covers literal `@addr(C) fn` items referenced from `static`/`const`
    initialisers (or whenever `[C, C + 11]` cannot host a trampoline) so calling through `slot(...)` always reaches `f`.
  - Keep `fixed_unhosted` (`--profile freestanding` / `kernel` / `system`, `T528`) untouched so pinned `.at.text.<sym>` VMA relocations
    stay zero-startup-cost.
- **Scalar and aggregate `const` initialisers (`compiler/mir/builder.ax`, `compiler/interp/interp.ax`, `compiler/backend/session.ax`):**
  - Preserve `MIR_CONST_FN` identity when lowering scalar `const C: [unsafe] fn(...) -> R = f;` (`compiler/mir/builder.ax` /
    `compiler/interp/interp.ax`) so `(C as usize) == fn_addr(f) == A` and `C(...)` agree in `--interp` and native.
  - Extend `emit_const_tables` (`compiler/backend/session.ax`) with `find_agg_reloc_locations` so aggregate `const` tables emit `TY_FN`
    relocations, and relocate placed-`fn` slots in aggregate `const` tables (moving affected tables to `.data`) at startup alongside
    `static` initialisers.
- **Spec update (`spec/SPEC-50-unsafe-ub-ffi.md`):**
  - Update `AXS-UNS-027` (and cross-references in `AXS-UNS-023(c)` and `AXS-UNS-025` rule 2) to record that the hosted bootstrap limit is
    retired and `static`/`const` initialisers satisfy `AXS-UNS-025` rule 1 in both `--interp` and `--profile hosted` native builds
    (do not renumber `AXS-UNS-026` or `AXS-UNS-027`).

## Acceptance
- [ ] New run tests under `tests/run/unsafe/addr_native/static_const_placed_fn/` (`modes: interp native`, exact `stdout:`, `0 WEAK-NATIVE`)
  cover scalar `static`, `static mut`, aggregate `static` (`[N]fn`, `@repr(C)` struct, tuple/enum), scalar `const`, and aggregate `const`
  for literal `@addr(0x2000_4040usize)`, const-expr `@addr(HOOK_BASE + 0x40usize)`, `@addr(fn_addr(foo) + 0x100usize)`, and
  `@addr(static_addr(ANCHOR) + 0x40usize)` — including a placed `fn` referenced *only* inside a `static`/`const` initialiser and called
  solely through the table — passing in `[interp]`, `[native]`, and `[native-O1]`.
- [ ] `tests/run/unsafe`, `tests/run/ffi`, `tests/link/dll`, `tests/link/gnu_ld_t504`, and `tests/conformance/p13/e13_1_unsafe_ffi_addr`
  PASS; affected selfhost groups PASS; Stage-3 fixed-point (`axiomc2 == axiomc3`) holds.
- [ ] Report `_workspaces/reports/T504g-report.md` with exact `## Files changed`.

## Out of scope
- Foreign callers jumping to non-trampoline hosted placed addresses (`AXS-UNS-026`, `ADR-0055 D1`).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Source: `ADR-0055 D2` (`T504d`), `_workspaces/reports/T504a-qa.md` follow-up 2, `_workspaces/reports/T505-qa.md` F-2.
- Carries ADR-0054 D3 companion sub-directory locks (`compiler/mir/lower`, `compiler/interp/exec`, `compiler/driver/stages`).

## Log
- 2026-12-05 created by axiom-architect (T504d / ADR-0055 D2)
- 2026-12-05 19:48 coordinator: widened `locks:` to include `compiler/interp_opt/session.ax` (`session_is_valid_const_type` must accept `TY_FN` for scalar and aggregate `const` initialisers required by T504g Scope).
- 2026-12-05 19:09:20 started (attempt 1) t504g-impl
- 2026-12-06 09:10:10 accepted by QA -> done
