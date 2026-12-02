---
id: T501a
title: Fix — safe fn to `unsafe fn` pointer coercion, AX_UNSAFE_MISALIGNED_AT / AX_UNSAFE_INVALID_AT_LAYOUT, `static_addr` in `@addr` fn expressions
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T501]
priority: 152
status: done
attempts: 1
paths: [tests/ui/unsafe/fnptr_coercion, tests/ui/unsafe/addr_align_layout, tests/run/unsafe/fnptr_coercion]
locks: [compiler/types/typeck.ax, compiler/types/types.ax, compiler/types/layout.ax, compiler/hir/lower.ax, compiler/mir/builder.ax, compiler/verify/verifier.ax, compiler/own/unsafe.ax, compiler/diag/code.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/decisions/ADR-0001-fixed-address-declarations.md]
covers: [REQ-OWNER-008, REQ-FFI-014]
started: 2026-12-02 21:51:29
finished: 2026-12-03 04:58:41
---
# T501a — Unsafe fn-pointer coercion and fixed-address compile-time checks

## Why
T505 (`_workspaces/reports/T505-report.md`, findings F1, F2 and the closing note) found three gaps against SPEC-50 that
the conformance suite must cover:

- **F1** SPEC-50 AXS-UNS-004 rule 3: a safe `fn(A) -> R` item or pointer coerces to `unsafe fn(A) -> R`; the converse is
  rejected by typeck with `AX_TYPE_MISMATCH`. Today both directions are rejected late, by the MIR verifier, with
  `AX_VERIFY_TYPE_MISMATCH` ("assignment type mismatch"):
  ```axiom
  unsafe fn dangerous(x: i32) -> i32 { x + 1 }
  fn safe_f(x: i32) -> i32 { x + 1 }
  pub fn main() -> i32 {
      let h: fn(i32) -> i32 = safe_f;
      let v: unsafe fn(i32) -> i32 = h;          // must be accepted
      let w: unsafe fn(i32) -> i32 = safe_f;     // must be accepted (fn item)
      let f: fn(i32) -> i32 = dangerous;         // must be AX_TYPE_MISMATCH (typeck)
      unsafe { v(3) + w(4) }
  }
  ```
  Also: a verifier-level error on well-typed code is a compiler bug in itself — the coercion must be explicit in MIR
  (or the verifier's fn-pointer compatibility must include the safe-to-unsafe direction), never silently rejected.
- **F2** SPEC-50 AXS-UNS-024 rule 3: `AX_UNSAFE_MISALIGNED_AT` (constant `E == 0` or `E % align_of<T>() != 0`, with
  `data.address`, `data.required_align`) and `AX_UNSAFE_INVALID_AT_LAYOUT` (`@addr`/`@at` on a `static`/`let` whose type
  is a layout-unspecified multi-field `Repr.Axiom` struct/enum) are not implemented; the codes do not exist in
  `compiler/`. Both are listed in the SPEC-50 diagnostic table. (The dynamic case is the oracle's
  `AX_UNSAFE_INTERP_UB invalid_fixed_addr`, already done.)
- **F4** `@addr(static_addr(S) + 0x200) fn g()` is rejected with `AX_CONST_OVERFLOW` while `fn_addr(foo) + ...` works.
  AXS-UNS-024 rule 1 lists `static_addr(bar)` explicitly as a valid dynamic address expression, so it must classify as
  `PlacementAddr.Dynamic` and type-check (oracle round-trip `fn_addr(g) == static_addr(S) + 0x200`; native placement of
  dynamic fn addresses is T504a's work — here a `modes: interp` test suffices, with `native-after: T504a` if you also
  add a native leg).

## Scope
1. Tests first: `tests/ui/unsafe/fnptr_coercion/` (converse rejected with `AX_TYPE_MISMATCH` at the right span; no
   `AX_VERIFY_*`), `tests/run/unsafe/fnptr_coercion/` (`modes: interp native`, exact stdout: fn item and fn pointer
   coerced to `unsafe fn`, called inside `unsafe`), `tests/ui/unsafe/addr_align_layout/` (misaligned constant, `@addr(0)`,
   aligned constant accepted, `@repr(C)` struct accepted, default multi-field struct rejected, scalar/array/raw pointer
   accepted; `static` and `let`), and the F4 oracle test.
2. Fix typeck coercion (+ MIR representation / verifier compatibility) for F1; add the two diagnostic codes in
   `compiler/diag/code.ax` following the existing numbering and the checks (typeck or `compiler/own/unsafe.ax`, wherever
   the fixed-address classification lives) for F2; fix the classification for F4.

## Acceptance
- [ ] All new tests pass in their declared modes with `0 WEAK-NATIVE`; each fails on HEAD.
- [ ] `tests/ui/unsafe/**`, `tests/run/unsafe/**`, `tests/conformance/p13/**` and `tests/typeck/**` still pass.
- [ ] Normal gate (selfhost groups of the touched compiler modules included). Report `_workspaces/reports/T501a-report.md`
      with an exact `## Files changed`.

## Out of scope
- Native dynamic `@addr` fn placement (T504a); `docs/`; `bootstrap/axiom0/` (frozen).

## Log
- 2026-12-02 created by architect (unblock-T505, findings F1, F2, F4)
- 2026-12-02 21:51:29 started (attempt 1) T501a-impl
- 2026-12-03 04:58:41 accepted by QA -> done
