---
id: T528c
title: E13.6 — Bodyless `extern "abi" fn` items: `@at` / `@addr` function overlays and single foreign functions
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T528a, T528b, T558b]
priority: 10
status: done
attempts: 1
paths: [compiler/syntax/parse.ax, compiler/hir, compiler/types/check, compiler/mir/builder.ax, compiler/interp, compiler/lir/builder.ax, compiler/fmt, tests/parse, tests/selfhost/parse, tests/ui/extern_overlay, tests/run/extern_overlay, tests/link/fixed_addr_image]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-55-fixed-address-declarations.md, spec/decisions/ADR-0001-fixed-address-declarations.md]
covers: [REQ-OWNER-003]
started: 2026-12-28 04:14:20
finished: 2026-12-28 06:06:51
---
# T528c — E13.6 — Bodyless `extern "abi" fn` items: `@at` / `@addr` function overlays and single foreign functions

## Goal
The SPEC-55 function overlay can be written and called. SPEC-02 AXS-GRM-025 allows `extern "abi" fn` items without a body; the parser rejects them:
```
@at(0x4000_1000) unsafe extern "C" fn rom_fn(x: u32) -> u32     // AX_PARSE_EXPECTED_TOKEN: Expected '{'
extern "C" { @at(0x4000_1000) fn rom_fn(x: u32) -> u32; }       // AX_ADDR_BAD_ARGS (misleading)
```
Reproduced 2026-12-23 (`check --profile freestanding`, T528a snapshot compiler). T528a's back end already has the absolute symbol and the call through a
constant address, without a test. T531 (`image("mod") + offset` functions) needs the same syntax.

## Scope
- Parser: an item-level `[unsafe] extern "abi" fn` whose signature is followed by its terminator has no body (AXS-GRM-025). A function without `extern` still needs one:
  `AX_PARSE_FN_BODY_REQUIRED`. The formatter and AST dump keep the form.
- With `@at` / `@addr`: an overlay (AXS-ADR-002 rule 2). Constant address: direct use of the address. Dynamic address (`@addr(fn_addr(f))`, `@addr(base + n)`): the address slot of
  AXS-ADR-011. `fn_addr`, `f as usize` and use as a function pointer value give the declared address. A call is `unsafe` under the same rule as other `extern` functions.
- Without an address attribute: the same meaning as a one-member `extern "abi" { }` block, `@link` included.
- `@at` / `@addr` on a member of an `extern` block is `AX_ADDR_BAD_TARGET` with help that shows the item form (SPEC-55 AXS-ADR-002 rule 3).
- Oracle: a call to an address where a function of the program lives runs that function (AXS-ADR-024); any other address is a deterministic error, not a crash.

## Acceptance
- [ ] `tests/parse/extern_overlay`: goldens for the item form with and without `@at`, terminated by a line break and by `;`; `fn f() -> i32` without body and without `extern` is rejected.
- [ ] `tests/run/extern_overlay` (interp, native, native-O1; exact stdout): an overlay at `fn_addr(target)` with `extern "C"` called directly and through a function pointer, more than four
      arguments, an aggregate returned by value; `fn_addr(overlay) == fn_addr(target)`.
- [ ] Native only: `@link("kernel32") extern "system" fn GetCurrentProcessId() -> u32` as an item returns the value of the block form.
- [ ] `tests/link/fixed_addr_image`: in a freestanding `--emit obj` build the overlay is an absolute symbol (`objdump -t`) with no section bytes, and the `--format bin` image contains the
      constant address in the call sequence.
- [ ] `tests/ui/extern_overlay`: address attribute inside a block, overlay with a wrong address type, a call outside `unsafe` where the rule requires it, an unmapped address in `run --interp`.
- [ ] `FIXED-POINT (O1) OK`; task gate passes in `build-snap-T528c`, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T528c-report.md` with exact `## Files changed`.

## Out of scope
- `bootstrap/axiom0/` (frozen), `docs/`.

## Log
- 2026-12-23 created by architect (T528a report, spec deviation)
- 2026-12-26 orchestrator: priority -> 12 (owner request: close near-complete P13 phase early)
- 2026-12-28 04:14:20 started (attempt 1) T528c-impl
- 2026-12-28 06:06:51 accepted by QA -> done
