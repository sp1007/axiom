# T558p report — correct closures refused with internal errors

Recovery round 0: WIP from the interrupted impl was kept and verified; one
test expectation was corrected (`return_positions.ax` listed 20 values for
19 `show` calls; the captured-`n` write makes the sequence
`ret 3 5 7 8 ... 22`).

## What changed

- `compiler/types/check/exprs.ax`: a closure body that diverges on every
  path (`{ return 5; }`, both arms returning, `loop { return 5 }`) keeps
  the declared/expected/inferred result type instead of `never`, which the
  verifier had refused with `AX_VERIFY_TYPE_MISMATCH`; with no declared or
  expected result type, `return e` infers the result type through a fresh
  variable unified with the tail and every `return`. A captured
  `view<T>`/`mut_view<T>` parameter keeps its own type as the capture type
  so `v.x = ..` writes through the capture (mode stays `CAP_MUT_VIEW`).
  Inline-asm operands naming an enclosing variable now capture it
  (`in` reads, `out`/`inout` write) instead of `AX_VERIFY_INLINE_ASM`.
- `compiler/types/check/calls.ax`: a call reads the callable bound from the
  item the callee path actually names, not from the interned `TY_FN` type's
  `def` (whichever same-signature function was interned first), so
  `once<F: FnOnce<R>>` before `often<F: Fn<i32>>` no longer makes a call of
  `often` take `R` as its result type.
- `compiler/own/unsafe.ax`: `check` now reports the trait-method case
  (`impl<F: FnOnce<R>> Tw for S<F>` calling `self.f` twice, used with an
  `S<closure>` whose closure gives a captured value away) at the second
  call with `AX_MOVE_USE_AFTER_MOVE`, instead of accepting in `check` and
  refusing in `run`/`build`.

## Tests

New `tests/run/closure_forms` (return positions, callable bounds in several
orders, `Fn` parameter calls, captured `mut_view` write, asm capture, trait
method on `S<closure>`, plus `gen_programs.py`: 500 generated programs —
`check` never gives `AX_VERIFY_*`, interpreter and native output equal) and
`tests/ui/closure_forms` (wrong return type, bound mismatch, trait-gen
once error at the second call).

## Verification (snapshot `build-snap-T558p`, Linux, `-j 2`)

- `build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`
  sha256 `865a4ad1fd3a0728ca7ecc4255169b29f2c68b7c6f89a2502f65acf2015696f0`
  (8506968 bytes).
- Targeted `axtest.py -j 2 --no-cache run/closure_forms ui/closure_forms`:
  TOTAL 21 PASS 21 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Smoke `axtest.py -j 2 --smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5
  (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 534 files scanned, 0 violations.
- `axiom0_parse_check.py --root build-snap-T558p`: OK.

Not verified: Windows leg / `axiom0 build` on the bundle (CI decides), full
taskgate (QA). The shared tree also holds T599v WIP outside this task's
paths; it is not part of this task.

## Files changed

- compiler/own/unsafe.ax
- compiler/types/check/calls.ax
- compiler/types/check/exprs.ax
- tests/run/closure_forms/asm_capture.ax
- tests/run/closure_forms/callable_bounds.ax
- tests/run/closure_forms/fn_param.ax
- tests/run/closure_forms/gen_programs.py
- tests/run/closure_forms/gen_programs.test
- tests/run/closure_forms/mut_view_capture.ax
- tests/run/closure_forms/return_positions.ax
- tests/run/closure_forms/trait_gen.ax
- tests/ui/closure_forms/callable_bound_err.ax
- tests/ui/closure_forms/return_type_err.ax
- tests/ui/closure_forms/trait_gen_once_err.ax

STATUS: COMPLETE round=0
