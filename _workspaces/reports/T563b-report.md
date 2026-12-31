# T563b — A `gen fn` with generic parameters works

## Summary
Generic `gen fn` instances were never lowered: the monomorphization
fixpoint in `session_lower_all_async` only lowered concrete clones of
generic `async fn`s (`is_async`), so a generic generator clone kept its
unlowered body (returning unit) and every call site failed with
`AX_VERIFY_CALL_SIGNATURE: call destination type mismatch`.

Fix: the fixpoint now also lowers concrete `is_gen` clones through the
existing `session_lower_async_item` gen path, per instance. That builds
the substituted pre-body, runs `verify_mir` + ownership check on it,
lowers it into the state layout / constructor / synthesized `next` /
drop glue for that instance's coroutine type (def + generic args, so
`cnt<i32>` and `cnt<Res>` get distinct layouts), registers the `next`
instance and scans its body so callees and coroutine drop instances are
seeded — exactly the generic-async treatment. The uninstantiated
template still gets its ownership check in
`session_own_mir_verify_fn`, so use-after-move and view-across-yield in
a generic body are rejected even before instantiation.

No AST field was added, so no new AST readers (fmt/lsp/dumps/walkers)
were needed (review-muse-2026-12-31 "For Muse").

## Tests added
- `tests/run/generators/gen_generic.ax` (interp, native, native-O1,
  exact stdout): `cnt<T>` with T = i32 and T = a Drop type in one
  program; the held value drops exactly once when the generator is
  dropped after 0, 1 and all yields; `each<T>` yields `Yield<T>`;
  `bounded<T: Val>` calls the bound method in the body (T = Drop type
  and T = i32).
- `tests/ui/generators/gen_generic_move_err.ax`: yielding a non-Copy
  value twice in a generic `gen fn` is `AX_MOVE_USE_AFTER_MOVE`.
- `tests/ui/generators/gen_generic_view_err.ax`: a view of a local
  across `yield` in a generic `gen fn` is
  `AX_GEN_SELF_BORROW_ACROSS_YIELD` (same code as the non-generic case).

## Verification (Linux, snapshot `build-snap-T563b`, `-j 2`)
- Reproduced first with the pre-fix compiler:
  `gen_generic.ax` (review program) → `AX_VERIFY_CALL_SIGNATURE`.
  After the fix: `check` rc=0; a nested case (generic `gen fn` called
  from a generic fn and from another generic `gen fn`) runs, output 36.
- Stage-3 build: `FIXED-POINT (O1) OK`
  sha256 `9809903ab7e63d42…`.
- Targeted `generators`: TOTAL 69, PASS 65, FAIL 0, SKIP 4
  (windows-only), WEAK-NATIVE 0. New tests: 5/5 PASS
  (run interp/native/native-O1 + 2 ui).
- Targeted generic-async neighbours
  (`qa_generic_async generic_async await_generic`): 18/18 PASS.
- Smoke: TOTAL 61, PASS 56, FAIL 0, SKIP 5 (windows-only);
  WEAK-NATIVE 1 is the pre-existing unrelated `opt/qa_dce_run.ax`.
- archcheck: 519 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T563b`: OK.

## Not verified
- Full taskgate (QA stage), Windows leg, STAGE0-GUARD.
- Generic `gen fn` methods in impl blocks (not in acceptance; the
  fixpoint keys on mono instances, so they should follow the same path,
  but no test proves it here).

## Files changed
- compiler/own_mir_verify/session.ax
- tests/run/generators/gen_generic.ax
- tests/run/generators/qa_gen_generic_nested.ax
- tests/ui/generators/gen_generic_move_err.ax
- tests/ui/generators/gen_generic_view_err.ax
- _workspaces/reports/T563b-report.md

## Round 1 (QA FAIL round=0 fix)
QA found a generic `gen fn` instance consumed inside a non-generic
`gen fn` body still died with `AX_VERIFY_CALL_SIGNATURE`. Root cause
(found by instrumenting a snapshot compiler): the instance was seeded
and the clone lowered, but the `Iterator::next` call in the outer
synthesized `next` body still called the trait placeholder — that body
was first scanned before the clone's synthesized `impl Iterator`
existed, so `mb_coroutine_method` could not bind the call, and nothing
rescanned it after the fixpoint lowered the clone. Fix in
`session_lower_all_async`: after any fixpoint round that lowered a
clone, rescan every synthesized `next`/`poll` body so `next`/`poll`
calls bind to the newly created impl members; instances seeded by the
rescan are drained in the same round.

Verification (Linux, snapshot `build-snap-T563b`, `-j 2`):
- `qa_gen_generic_nested.ax`: `check` rc=0, interp output `122\n35\n`;
  explicit `it.next()` variant in a non-generic `gen fn` also runs.
- Stage-3 build: `FIXED-POINT (O1) OK` sha256 `fe7d292a8334a73d…`.
- Targeted `generators qa_generic_async generic_async await_generic`:
  TOTAL 90, PASS 86, FAIL 0, SKIP 4 (windows-only), WEAK-NATIVE 0.
- Smoke: TOTAL 61, PASS 56, FAIL 0, SKIP 5 (windows-only),
  WEAK-NATIVE 0.
- archcheck: 519 files, 0 violations.
- `axiom0_parse_check.py --root build-snap-T563b`: OK.
- Not verified: full taskgate (QA stage), Windows leg, STAGE0-GUARD.

STATUS: COMPLETE round=1
