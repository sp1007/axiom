# T599j report — round 0

## What was wrong

1. Growing associated type: `count<L.Tail>()` with `type Tail = Cons<Cons<T>>`
   hung `check` (>60 s, ~20 MB). The instantiation graph in
   `compiler/types/check/inst_depth.ax` skipped `TY_ASSOC` entirely, so no
   diagnostic stopped the growing instantiation chain before the expensive
   per-instance work.
2. Nested generic arguments: the parser's split-token buffer was fixed at
   8 entries; a speculative parse of `f<Cons<...>>()` with 18+ levels split
   more than 8 `>>` tokens, gave up, and the call was read as a chained
   comparison (`AX_PARSE_CHAINED_COMPARISON`).
3. `tests/build/out_of_memory` printed "passed" on Windows without testing
   anything (the script skipped itself).

## Fix

1. `inst_depth.ax`: an associated projection on a caller parameter now adds
   graph edges read off each impl's associated type definition. The edge
   weight is how much deeper the impl parameter sits in the associated type
   than in the impl's self type (`Cons<Cons<T>>` vs `Cons<T>`: +1), plus the
   projection's offset in the argument; shrinking (`type Tail = T`) and
   same-size projections get weight 0 and stay legal. Root (concrete)
   instantiations are collected in a first pass, so an impl the caller
   parameter can never select (`count<Nil>()` beside a growing `Cons` impl)
   adds no edge. The growing program now ends in 0.02 s with
   `AX_TYPE_INSTANTIATION_DEPTH` at the recursive call;
   `assoc_type_recursion_ok.ax` still prints 3, `count<Nil>()` prints 0,
   and the same-size variant still checks.
2. `parse.ax`: the split-token buffer grows (doubling, arena-backed) instead
   of failing the speculative parse at 8 splits. No fixed look-ahead depth.
   A call with 100 nested generic arguments parses and runs (prints 42).
3. `check_out_of_memory.py`: Windows now runs the same three sizes under a
   job-object process memory limit (process created suspended, assigned to
   the job, resumed), expecting the same `AX_ICE_OUT_OF_MEMORY` message and
   exit 3. It no longer reports a pass without testing.

No compiler module was added or removed, so `stage1_stubs.txt` is unchanged.
No recursion limit returns 0/false: the graph reports an error, and the
parser buffer has no limit to hit.

## Verification (snapshot `build-snap-T599j`, Linux, python3, -j 2)

- Stage-3 `--low-memory` build: FIXED-POINT (O1) OK,
  sha256 `dda6df9dd1ed901a...`.
- `axiom0_parse_check.py --root build-snap-T599j`: OK.
- Growing program: `AX_TYPE_INSTANTIATION_DEPTH` at the recursive call in
  0.02 s (was a >60 s hang). Shrinking program prints 3; `count<Nil>()`
  prints 0; same-size `type Tail = Cons<T>` still checks.
- Targeted `compiler_ends checker_limits out_of_memory`: TOTAL 39 PASS 39
  FAIL 0, WEAK-NATIVE 0 (includes the new `assoc_growing_err` ui test, the
  new `nested_generic_100` run test, and the Linux out_of_memory leg).
- Targeted `generic_args assoc`: TOTAL 144 PASS 144 FAIL 0 (WEAK-NATIVE 2
  in that selection, not in this task's tests).
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only).
- archcheck: 519 files, 0 violations.

## Not verified

- Windows leg of `out_of_memory` (job-object code is `py_compile`-clean and
  follows the documented Win32 sequence, but no Windows host here; CI
  decides). The 96/112/128 MB sizes are the Linux ones; if Windows commit
  accounting needs different sizes, CI will show it as a FAIL, not a pass.
- Full taskgate (QA), native Windows, STAGE0-GUARD.
- An associated projection whose base is not a bare parameter
  (`Cons<L>.Tail`) only recurses into the base; growth through that shape
  still relies on the monomorphisation depth backstop.

## Files changed

- compiler/types/check/inst_depth.ax
- compiler/syntax/parse.ax
- tests/ui/compiler_ends/assoc_growing_err.ax
- tests/run/checker_limits/gen_tests.py
- tests/run/checker_limits/nested_generic_100.ax
- tests/build/out_of_memory/check_out_of_memory.py
- _workspaces/reports/T599j-report.md

STATUS: COMPLETE round=0
