# T563c report — closure borrowing a generator local across `yield`

Decision (recorded in SPEC-62 AXS-GEN-012): refuse with
`AX_GEN_SELF_BORROW_ACROSS_YIELD`. The preferred move-capture alternative
was not taken: an owned capture is given away on call, so it cannot serve a
closure called on both sides of `yield` without new owned-`FnMut` semantics,
which is not a ci_fix-sized change. The remedy is in the spec/diagnostics:
keep the state in the generator local and inline the closure body at each
`yield`, or recreate the closure after each `yield`. A read-only `Copy`
capture holds no address and stays allowed; a borrow capture consumed
before `yield` stays allowed.

Root cause: `gen_type_contains_view_vis` in `compiler/own/unsafe.ax` had no
`TY_CLOSURE` case, so a closure capturing by view/mut_view was not a
borrow-holding composite for the generator checker, and `gen_expr_prov`
gave a closure expression no provenance. Fixes, all in the gen checker:

- `gen_type_contains_view_vis`: closure with a view/mut_view capture (or a
  capture whose type holds a view) contains a view; enum variant fields get
  generic-parameter substitution (`Option<C>`); generic arguments are
  scanned for struct/enum/other composites (`Box<C>`, user generics).
- `gen_expr_prov`: a closure expression's provenance is the generator's own
  (`GEN_PROV_LOCAL`) for borrow captures, and for a refill closure (assigns
  a captured place; its drop-flag capture points at a flag local of this
  frame even when the closure type does not show it). Copy/move captures
  keep the provenance of the value taken.
- Storing a borrow-holding value into a field/element of a local joins its
  provenance into the local; a local whose initializer provenance is the
  generator's own is marked borrow-holding (refill closure case).
- `gen_block_assigns`/`gen_expr_assigns`: bounded (depth 64) scan for an
  assignment to a captured symbol in a closure body; nested closures are
  not entered. A check that cannot decide does not pass silently: unknown
  closure type yields ephemeral provenance, which is refused across yield.

Tests: new UI test with one case each for plain, parameter, generic
`gen fn`, struct, tuple, `Option`, `Box`, array, nested closure, and a
closure passed through a generic function; new run test for Copy capture
across yield plus borrow capture consumed before / recreated after yield,
calling `next` from two stack depths and moving the generator between
calls (stdout `11 11 11 21 22 end`). Old test changed:
`tests/run/closure_refill/unwind_gen.ax` is now a UI refusal test with the
same program (not removed); reason: the program is exactly the refused
shape, and its former run expectation was the flaky CI failure.

Verification (snapshot `build-snap-T563c`, Linux, `-j 2`): baseline
compiler accepted all six review programs; with the fix, count/dcount/
dbig/dmut/dflag are refused with `AX_GEN_SELF_BORROW_ACROSS_YIELD`, dro
(Copy) is accepted. Stage-3 FIXED-POINT O1 OK
(`66ef545df9880aff…`), `axiom0_parse_check` OK. Targeted
`ui/generators run/generators run/closure_refill/unwind_gen --no-cache`:
69 PASS / 0 FAIL / 4 SKIP (windows-only), WEAK-NATIVE 0. Smoke: 53 PASS /
0 FAIL / 5 SKIP. p15: 178 PASS / 0 FAIL / 16 SKIP. archcheck: 534 files,
0 violations. `repeat.py` on `unwind_gen.ax` for 60 s: 4332 runs, every
one the same single refusal, 0 flaky outcomes. No test was removed from
any CI list and CI was not rerun.

Not verified: Windows leg and `axiom0 build` on the bundle (CI decides);
native `-O0`/`-O1 --panic unwind` (windows-only, SKIP is not PASS).
`run/closure_capture ui/closure` in the snapshot shows 8 FAIL
(form_destructure/form_try) from another task's uncommitted
`compiler/own/init.ax` WIP included under this task's paths, not from this
change; accept needs `--allow-unlisted` so that WIP (init.ax, sibling
unwind tests, xclos oracle) is not swept into this task's commit.
`compiler/own/unsafe.ax` also carries that other task's hunks in the
shared tree; only the gen-checker hunks above are this task's.

## Files changed
- compiler/own/unsafe.ax
- spec/SPEC-62-generators.md
- spec/diagnostics.md
- tests/run/closure_refill/unwind_gen.ax
- tests/run/generators/gen_closure_copy_capture.ax
- tests/ui/generators/closure_borrow_across_yield_err.ax
- _workspaces/reports/T563c-report.md

STATUS: COMPLETE round=0
