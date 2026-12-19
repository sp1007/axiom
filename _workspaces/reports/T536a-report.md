# T536a report

## Summary
Under `--panic unwind`, an `async fn` whose generated `poll` panicked after an `.await` (and also before any await)
dropped none of its locals. Interp, native-O0 and native-O1 all behaved the same way, so the cause is in the MIR and
not in one backend.

Root cause (two defects, both in the MIR the async lowering produces):
1. `mir_drop_elaborate` step 4b (T522) builds the unwind cleanup chain. That chain drops every flagged local in
   reverse declaration order and is wired to every call, assert and drop. Step 4b skipped every `async_lowered`
   body (`&& !body.async_lowered`), so a lowered `poll` had no landing pads at all. Its frame locals were never
   dropped: the locals restored from the state at resume, the locals created after the await, and the parameters
   unpacked in state 0. The tag was already `STATE_PANICKED` (set at `bb_unpack_0` and `bb_ready_k`), so the
   future's drop glue dropped nothing either, and the locals leaked.
2. The unwind edge of the sub-future `poll` call (`bb_poll_k`) and of the sub-future drop (`bb_ready_k`) pointed at
   the builder's `MIR_TERM_SUSPEND` placeholder. That placeholder is a cleanup block holding only `unreachable`, with
   `cleanup_kind` 0. Native treats it as "resume unwinding". The interpreter reports `entered unreachable code` and
   replaces the panic message. This showed up as a wrong task payload message in interp for the nested case.

Fix:
- `compiler/mir/drop.ax`: step 4b now also runs for `async_lowered` bodies. The unwind edge of a sub-future poll call
  is never routed into the frame chain (new `drop_async_is_subfuture_poll`, which recognises
  `_r = &mut (*_1).f; call(copy _r, ..)`). During that call the live locals sit in their state fields and the tag
  holds the suspension's state. Locals with state-kept drop flags still read "initialized" there, so entering the
  chain would drop moved-out frame copies.
- `compiler/mir/async_lower.ax`:
  - The suspension's placeholder cleanup block is marked `MIR_CLEANUP_RESUME`, so interp and native agree: a panic
    inside the sub-future poll leaves the frame with no drops. The task boundary (T536 `catch_unwind`) then drops the
    future, and its per-state glue for state k drops the sub-future and the live locals once.
  - `bb_ready_k`'s sub-future drop no longer has an unwind edge of its own. Step 4b wires it to the frame chain,
    because the live locals have been restored and the tag reads `STATE_PANICKED` at that point.

Resulting semantics (SPEC-34 AXS-EXEC-007 item 2, SPEC-54 drop-on-unwind, SPEC-12):
- Panic in the body (before or after any await): every initialized frame local is dropped once, in reverse
  declaration order, by the unwind of `poll`; the state is `STATE_PANICKED` and dropping the future drops nothing.
- Panic inside an awaited sub-future: the inner state machine drops its own locals first, through its own `poll`
  unwind. The outer `poll` unwinds without drops and stays in the suspension's state. When the task boundary drops
  the outer future, its per-state glue drops the outer live locals. The inner future is in `STATE_PANICKED` and
  drops nothing a second time.

The interpreter (`compiler/interp/interp.ax`, locked) did not need any change. It already honours
`MIR_CLEANUP_RESUME` and the new cleanup chain, so interp.ax was not edited and its earlier uncommitted edits in the
main tree are untouched. The lock was left as is. `compiler/mir/drop.ax` was moved from `locks:` to `paths:` in the
task file before editing.

Decision: the sub-future-poll exemption in drop.ax is now defensive. With the placeholder present (the builder always
creates one) `call_unwind` is non-zero, and step 4b leaves non-zero edges alone. It is kept so that a lowered body
without a placeholder can never route that call into the chain.

## Files changed
- compiler/mir/async_lower.ax
- compiler/mir/drop.ax
- tests/std/async/panic_after_await/async_fn_panic_after_await.ax
- tests/std/async/panic_after_await/panic_before_await.ax
- tests/std/async/panic_after_await/panic_after_two_awaits.ax
- tests/std/async/panic_after_await/moved_out_before_await.ax
- tests/std/async/panic_after_await/box_across_await.ax
- tests/std/async/panic_after_await/nested_async_fn_panic.ax
- _workspaces/tasks/doing/T536a-fix-async-fn-locals-not-dropped-on-panic-after-await.md
- _workspaces/reports/T536a-report.md

## Tests
All runs are in the snapshot `build-snap-T536a` (HEAD 768f6cb + this change set).
- `python tools/build_axiomc.py --out build`: STAGE1 OK, `FIXED-POINT (O1) OK` (sha256 d1ecc02a...), STAGE0-GUARD OK,
  BUILD-AXIOMC OK.
- Before the fix (HEAD compiler): `std/async/panic_after_await` had TOTAL 18, FAIL 18. Interp and native showed the
  same missing drops.
- `axtest.py --compiler build/axiomc.exe` on `std/async/panic_after_await`: TOTAL 18, PASS 18 (interp, native and
  native-O1 for each of the 6 tests, exact stdout + exit 0), WEAK-NATIVE 0. axiomc1 gave the same result.
- `axtest.py --compiler build/axiomc.exe -j 2 --no-cache --filter std/async/ --filter run/async --filter
  conformance/p13/e13_5_panic_unwinding --filter run/catch_unwind --filter conformance/p11/e11_5_executors`:
  TOTAL 685, PASS 685, FAIL 0, WEAK-NATIVE 0.
- `--filter selfhost/mir/ --filter selfhost/drop/`: TOTAL 13, PASS 13.
- Mutation proof: in the snapshot copy only (since restored), I swapped `drop after-await` and `drop across-await`
  in the repro's `// stdout:`. TOTAL 3, FAIL 3 (interp, native, native-O1).

## Spec deviations
none

## Follow-ups
none. The abort-mode worker exit stays with T536b.

STATUS: COMPLETE round=0
