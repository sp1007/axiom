---
id: T504a
title: Fix — native `@addr(<non-literal>) fn` placement (constant expression and dynamic `fn_addr(foo) + off`) per AXS-UNS-023(c)/024/025
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504]
priority: 152
status: done
attempts: 1
paths: [tests/run/unsafe/addr_native/dynamic_fn]
locks: [compiler/lir/builder.ax, compiler/driver/pipeline.ax, compiler/types/types.ax, compiler/mir/builder.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md, spec/decisions/ADR-0034-oracle-independence.md]
covers: [REQ-OWNER-008]
started: 2026-12-03 05:10:42
finished: 2026-12-03 11:00:28
---
# T504a — Native `@addr(<non-literal>) fn` placement

## Why
T505 (`_workspaces/reports/T505-report.md`, finding F3) showed that a function placed with a non-literal address is
correct in the oracle but wrong natively: `fn_addr(f)`, `addr_of(f)` and `f as usize` return the real code address.
`lb_fn_placed_addr` in `compiler/lir/builder.ax` honours only a single integer literal (T504 recorded this as deferred:
"Non-literal item-scope `@addr(CONST + 0x40) fn` placement"). REQ-OWNER-008 (owner requirement) and the T505 acceptance
require `@addr(base + 0x100)` on `fn` to agree between `--interp` and native.

Repro (oracle prints 268442624 / 536887360; native prints real code addresses):
```axiom
@intrinsic fn fn_addr<F>(f: F) -> usize { 0 }
const HOOK_BASE: usize = 0x2000_4000;
fn foo() -> i32 { 1 }
@addr(fn_addr(foo) + 0x100) unsafe fn rel_fn() -> i32 { 42 }
@addr(HOOK_BASE + 0x40) unsafe fn const_fn() -> i32 { 9 }
pub fn main() -> i32 { print_int(fn_addr(rel_fn) as i64); print("\n"); print_int(fn_addr(const_fn) as i64); print("\n"); 0 }
```

## Rule (SPEC-50 AXS-UNS-023(c), AXS-UNS-024 rule 1, AXS-UNS-025 rule 1)
For every `@addr(E)` / `@at(E)` on a defined `fn f` where `E` evaluates to `A`:
`fn_addr(f) == addr_of(f) == (f as usize) == A`, and `f` stays callable directly and through a fn pointer equal to `A`.
- `E` a constant expression (`HOOK_BASE + 0x40`): `PlacementAddr.Const` — fold `E` to `A` at compile time (the same
  folding the static path already uses) and use the existing T504 trampoline at `A`.
- `E` dynamic (`fn_addr(foo) + 0x100`, `static_addr(S) + off`): `PlacementAddr.Dynamic` — mirror the dynamic-static
  scheme of AXS-UNS-024 rule 2: a hidden runtime slot `__ax_addr_slot_<f>: usize` filled in the module initializer
  (evaluate `E`, map the page, install the trampoline at `A`), and every value use of `f` (fn item constant, `fn_addr`,
  `addr_of`, `as usize`) loads the slot. Installation happens once, before `main` runs user code.
- Do not special-case the test's names or constants; the oracle path is already correct and must not change.

## Scope
1. Regression tests in `tests/run/unsafe/addr_native/dynamic_fn/` (`modes: interp native`, exact `// stdout:`):
   constant-expression `@addr` fn, `fn_addr(foo) + off` fn (both `@addr` and `@at` spellings), calls direct and via an
   `unsafe fn` pointer, and the three round-trip identities. Each must fail natively on HEAD.
2. Implement the rule in the LIR builder (and wherever the module initializer / placed-address table is built:
   `compiler/driver/pipeline.ax`, `compiler/types/types.ax` `fixed_unhosted`, MIR builder only if the placement
   classification is not yet available to LIR).
3. Run T505's on-disk test `tests/conformance/p13/e13_1_unsafe_ffi_addr/req_owner_008_dynamic_addr_fn.ax` from the main
   working tree against your snapshot compiler and record the result in the report (it is T505's file, not yours: do not
   edit it; if your snapshot lacks it, copy it into your own test dir under another name).

## Acceptance
- [ ] New tests pass in `--interp`, native `-O0` and native `-O1` with `0 WEAK-NATIVE`; they fail natively on HEAD.
- [ ] `tests/run/unsafe/**`, `tests/run/ffi/**` and `tests/conformance/p13/**` pass (T505's dynamic-fn test included).
- [ ] Normal gate (selfhost groups of the touched compiler modules included). Report `_workspaces/reports/T504a-report.md`
      with an exact `## Files changed`.

## Out of scope
- Freestanding pinned-section placement (E13.6); `docs/`; `bootstrap/axiom0/` (frozen).

## Log
- 2026-12-02 created by architect (unblock-T505, finding F3)
- 2026-12-03 05:10:42 started (attempt 1) T504a-impl
- 2026-12-03 11:00:28 accepted by QA -> done
