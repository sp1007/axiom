---
id: T528b
title: E13.6 — An integer in @at / @align / @section-like attributes is not an intrinsic code (functions silently not emitted)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a, T558b]
priority: 10
status: done
attempts: 1
paths: [compiler/mir/builder.ax, tests/link/fixed_addr_image, tests/run/attr_int_fn]
spec: [spec/SPEC-55-fixed-address-declarations.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0065-fixed-address-image-emission.md]
covers: [REQ-OWNER-003]
started: 2026-12-23 20:14:37
finished: 2026-12-24 01:34:48
---
# T528b — E13.6 — An integer in @at / @align / @section-like attributes is not an intrinsic code (functions silently not emitted)

## Goal
A function is compiled whatever integer its attributes carry. Today `mb_is_intrinsic_fn` (`compiler/mir/builder.ax`) accepts any attribute with
one integer argument whose value decodes as an intrinsic code, without looking at the attribute name. Such a function gets no MIR body.

Reproduced 2026-12-23 with the T528a snapshot compiler (the defect is older than T528a):
```
@align(256)
fn f() -> i32 { 42 }
fn main() -> i32 { f() }
```
`check` passes; `run --interp` panics with `unresolved function call`; `build` gives `AX_LINK_UNDEFINED_SYMBOL: f`. `@align(64)` works. A method with `@align(256)` panics in the same way.
With `@at(0x1000) pub unsafe fn reset_handler() -> u32 { 40u32 }` that nobody calls, `build --profile freestanding --format bin` returns 0 and the
image has no handler. Affected values include 0x100, 0x800, 0x1000, 0x1001, 0x1008, 0x1100, 0x1800, 0x2000, 0x2100, 0x3000, 0x3100.

The address is also cut to 32 bits before the test (T528a-qa round 2): a placed `fn` at `0x1_0000_1000`, `0x7_0000_2000` or `0xFFFF_8000_0000_1000` is dropped silently as well.

## Scope
- Read the integer as an intrinsic code only for the attributes that declare one: `@intrinsic(...)` and `@lang(...)` with the host-intrinsic code
  (the rule of `tc_attr_is_intrinsic` / `tc_attr_is_host_lang` in `compiler/types/check/items.ax`). Resolve the name as `mb_has_intrinsic_attr` does.
- Check every other use of an attribute integer in `compiler/mir/builder.ax` for the same mistake.
- Compare the integer of `@intrinsic` / `@lang` in full width: a value above 32 bits is not a code, it is never cut.

## Acceptance
- [ ] `tests/run/attr_int_fn` (interp, native, native-O1; exact exit code or stdout): functions with `@align(256)`, `@align(2048)` and `@align(4096)`
      are called and return their values; one impl method with `@align(256)` as well.
- [ ] `tests/link/fixed_addr_image/qa_image_low_addr_fn.test` passes and its `xfail` line (added by T528a) is removed.
- [ ] The same directory: for each address listed in the Goal, a placed and unreferenced `fn` is present at its address in the `--format bin` image. The same for one raw image each with
      `0x1_0000_1000`, `0x7_0000_2000` and `0xFFFF_8000_0000_1000`.
- [ ] std intrinsics keep working: `FIXED-POINT (O1) OK`, task gate passes in `build-snap-T528b`.
- [ ] Report `_workspaces/reports/T528b-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T528a-qa F2)
- 2026-12-23 architect (unblock-T528a): addresses above 32 bits are cut before the intrinsic test (T528a-qa round 2)
- 2026-12-23 20:14:37 started (attempt 1) T528b-impl
- 2026-12-24 01:34:48 accepted by QA -> done
