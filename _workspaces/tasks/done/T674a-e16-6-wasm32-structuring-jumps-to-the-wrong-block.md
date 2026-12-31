---
id: T674a
title: E16.6 — WASM32 structuring jumps to the wrong block and refuses a plain `if`
phase: P16-targets-platforms
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T674]
priority: 0
status: done
attempts: 1
paths: [compiler/target/wasm32/isel, compiler/abi/wasm32, tests/mc/wasm32_stackify]
spec: [spec/SPEC-86-wasm32-backend.md]
covers: []
started: 2026-12-31 19:15:49
finished: 2026-12-31 20:04:25
---
# T674a — E16.6 — WASM32 structuring jumps to the wrong block and refuses a plain `if`

## Goal
`wasm_structure` gives a plan that runs like the control flow graph for every reducible graph, and
`wasm_sequentialize_copies` gives the parallel result for every set of copies.

## Context
Found in the review of T674 (`75cc5711`), which is not imported into `main` until this is fixed.
`_workspaces/reports/T674a/wasm32_exhaust_probe.ax.in` builds every graph of 1 to 4 blocks (goto, two-way condition,
return; all blocks reachable), follows the plan from every block with the condition true and false, and compares the next
block with the graph. It uses the same module list as `wasm32_stackify_oracle.py`. Result on `75cc5711`:

    cfgs 70041 reducible-refused 9672 irreducible-accepted 0 unbalanced 0 wrong-target 36069
    copies 256 wrong 3

1. **Wrong jump.** When the `then` successor is the next block, no `BR_IF` is emitted and the `else` successor gets an
   unconditional `BR`: `while` loops never run their body. Smallest case: block 0 `cond 1/0`, block 1 `return`. The plan
   needs an inverted `br_if` (or `i32.eqz` + `br_if`) that the encoder can tell from a plain branch.
2. **Plain `if` refused.** `0 -> 1/2, 1 -> 2, 2 -> ret` is reported as irreducible. `wasm_rpo` marks a block as seen when
   it is pushed, not when it is visited, so the order is no depth-first post-order and `1 -> 2` looks like a back edge.
   The second ordering pass in `wasm_structure` works around the same fault.
3. **Two cycles share one scratch.** Copies `0<->3, 1<->2` report one `scratch_dst`; the second overwrites the first.
4. A switch is two `BR_TABLE` operations, and none for the arm that is next: the plan does not say which case goes where.
   `WasmBlock` holds two successors only, so a real `SwitchInt` cannot be described.
5. The limits (32 blocks, 192 operations, 32 values, 16 copies) must report an overflow for larger functions;
   `wasm_sequentialize_copies` and `wasm_allocate_locals` answer with an empty plan that looks like success. Real
   functions are larger than 32 blocks: use growing storage or say in the report which task removes the limit.

The test of T674 checks that scopes are balanced; a plan can be balanced and jump anywhere.

## Acceptance
- [ ] The probe above is part of `tests/mc/wasm32_stackify` and prints 0 for every wrong count, extended with switches of
      three and more arms (including the default).
- [ ] A second probe with random reducible graphs of 5 to 30 blocks, fixed seed, checks the same.
- [ ] An irreducible graph is reported for the reason of AXS-WASM-014 only, checked against a separate dominance test.
- [ ] Overflow is an error in every function, never an empty plan.
- [ ] Report `_workspaces/reports/T674a-report.md` with exact `## Files changed`.

## Out of scope
- Encoding (T675). Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2027-01-01 created by the review of T674
- 2026-12-31 19:15:49 started (attempt 1) T674a-impl
- 2026-12-31 20:04:25 accepted by QA -> done
