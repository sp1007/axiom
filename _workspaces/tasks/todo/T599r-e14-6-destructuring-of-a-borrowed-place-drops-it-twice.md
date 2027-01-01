---
id: T599r
title: E14.6 — Destructuring a captured variable or a view drops the value twice
phase: P14-advanced-semantics
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: []
priority: 0
status: todo
attempts: 0
paths: [compiler/mir, compiler/own, compiler/types/check, tests/run/obvious_flow, tests/ui/obvious_flow]
spec: [spec/SPEC-10-ownership.md, spec/SPEC-11-capabilities.md]
covers: [REQ-OWNER-014]
---
# T599r — E14.6 — Destructuring a captured variable or a view drops the value twice

## Goal
`let P { .. } = place` never drops or frees a value that another place still owns.

## Context
Found in the review of T599g (`051362ba` on `muse`), which is NOT imported into `main` until point 1 is repaired.

1. **New with T599g.** A closure that destructures a captured variable:

   ```
   let w = W { a: R { x: 1 }, b: R { x: 2 }, c: 1 }
   let f = |k: i32| -> i32 { let W { c, .. } = w
     c + k }
   p(f(1))
   ```
   `main` prints `d1 d2 2` (the closure takes `w`); with T599g `w` is dropped in the closure and again in the owner: `d1 d2 2 e d1 d2`.
   With a `Vec` in `W` (`closure_double_free.ax`) the interpreter reports undefined behaviour and the native program crashes. The
   capture is now a borrow, because the ownership pass no longer sees a move, but the pattern holder in the closure body copies the
   value out of the capture and is dropped. `mb_holder_source` rewrites only holders whose source is a whole local that is no view.
2. **Older, also on `main`.** `let W { c, .. } = view(w)` and `mut_view(w)` copy the bytes of the *reference* into the holder and drop
   them as a `W`: garbage values are dropped, `c` is 0, and a `Vec` there is a wild `free`. No `unsafe`, no diagnostic.
   `view_source.ax` (a parameter `w: view<W>`) is an internal `AX_VERIFY_TYPE_MISMATCH` instead.
3. `let W { c, .. } = o.w` (a field as the source) moves and drops all of `o.w` at once; `let W { .. } = w` moves all of `w`. T599g says
   that a pattern moves only the parts it binds by value and that are not `Copy`.
4. `mb_rewrite_holders` and `mb_prune_never_edges` scan the whole body once per local and once per drop: a function of 8000 simple
   statements needs 48 s at -O0, before T599g 26 s; the compiler itself builds 10-15 % slower. One pass can collect the candidate holders
   (an unnamed temporary assigned from a whole user local), then one pass per body rewrites them.

One rule covers 1-3: the source of a pattern is a *place*. The parts are read or moved from that place directly, through a field, a
capture or a view; the holder exists only for a temporary. Moving a part out of a view is an error that says so.

Programs with the wanted output: `_workspaces/reports/T599r/*.ax` (`// want:`). `match` in a closure (`v_clos_match.ax`) is right today.

## What is right in T599g
Deferred `let`, `never`, expected types and partial moves of a local: 30 hand-written cases and 738 random programs
(`_workspaces/reports/T599r/destructure_fuzz.py`, interp, -O0, -O1, with panics) have no defect.

## Acceptance
- [ ] Every `// want:` program in interp, -O0, -O1, with and without `--panic unwind`; `closure_double_free.ax` prints `4 1 1`.
- [ ] The same sources nested: a capture of a capture, a field of a view, a field of a capture, an array element with a constant index,
      `let`, `match`, `if let`, in a generator and in an `async fn`; drop counts exact.
- [ ] The fuzzer extended with these sources (source inside a closure, behind a view, a field): 500 programs, 0 defects.
- [ ] `v_part.ax`: the decision is in SPEC-11, with a run or a UI test.
- [ ] Compile time of an 8000-statement function is not above that of `fc7c09a1`; the self-build time is reported.
- [ ] Report `_workspaces/reports/T599r-report.md` with exact `## Files changed`.

## Out of scope
- Editing `docs/` or `bootstrap/axiom0/`. Refusing `let` patterns in closures.

## Log
- 2027-01-01 created by the review of Claude
