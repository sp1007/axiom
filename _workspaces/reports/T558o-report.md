# T558o report — hidden drop flag for captured refill under `--panic unwind`

## Decision (post-caught-panic behaviour)

SPEC-54 says nothing specific about a captured value after a caught panic.
Choice: **the closure counts as used up**. When a panic leaves the captured
place empty, the hidden flag is clear; calling the closure again panics at
entry with `closure is used up: a captured value was moved out by a panicking
call`, before touching any capture. If the owner refills the variable
manually, the flag is armed again and the closure becomes callable again.

Note on reachability: `std.panic.catch_unwind` only takes `fn() -> T`, not
capturing closures, so a same-frame caught-panic-then-call-again scenario is
not directly expressible today. The entry check is implemented and guards
the scoped-thread boundary (see `unwind_caught_scoped`), but no test calls
the closure again in the same frame after a caught panic, because the
language surface does not allow constructing that today.

## Mechanism

- `compiler/own/unsafe.ax`: a capture refilled on every normal path but moved
  by panic (`MOVED_BY_PANIC`) is now refillable under `--panic unwind`. On
  trial accept it becomes `CAP_MUT_VIEW` and gains a hidden flag capture
  (`mut_view<bool>`, symbol = owner symbol with the top bit set), appended
  after the real captures with a matching `HirParam`; rollback removes it.
  Nested closures: the flag capture propagates outward through enclosing
  closures capturing the same variable (span containment over recursively
  widened body spans), turning them `FnMut` too; propagation also lowers the
  mode again on a later pass where the flag capture is already present but
  the mode was raised back to `CAP_MOVE`. Copy answers are invalidated on
  capture-mode changes.
- `compiler/mir/builder.ax` / `compiler/mir/lower/control.ax`: env
  construction borrows the owner's drop-flag local for a flag capture,
  creating and registering it on first use so several closures over one
  variable share it. It is deliberately not initialised at closure creation;
  drop elaboration owns its maintenance.
- `compiler/own/cap.ax`: borrows of the flag local are exempt from the
  declaration-order outlives rule (it lives for the whole owner frame, tied
  to the captured place whose own borrow bounds the closure).
- `compiler/mir/drop.ax`: drop elaboration adopts the shared flag as the
  guarded place's drop flag — whole locals (moved to the tail of the created
  drop flags so the verifier prolog pairs it with the right local), view
  places, and member places (`h.v`, resolved by scanning the closure body
  for assignments rooted at the capture, so sibling fields still drop).
  Maintenance writes through the flag place (`bool` behind `mut_view<bool>`
  as well as ordinary `u8` flags). An entry assert checks the flag before
  the closure body runs. No flag is created where no panic can happen
  between move and refill, and none under `--panic abort` (T558r behaviour
  unchanged).

## Scope coverage

- Basic refill, panic at first/second call, no panic: `unwind_no_panic`,
  `unwind_panic_first`, `unwind_panic_second`, `abort_no_panic`.
- `let old = w; w = step(old);`: `unwind_let_old`, `unwind_let_old_read`.
- Member `h.v = step(h.v)` (sibling field still drops): `unwind_member`.
- Several captures: `unwind_several`. Nested closure: `unwind_nested`.
- Generator body: `unwind_gen`. Async body: `unwind_async` — verified form
  is closure created and called after the `await`, with `w` owned across it;
  a closure live across `.await` is refused by the pre-existing
  view-across-await rule (also under abort), unchanged here.
- Stored in struct / passed as `FnMut` (`fn twice<F: FnMut<i32>>` accepted
  from the final capture mode): `unwind_fnmut_struct`.
- Caught panic across a scoped thread, owner does not drop twice:
  `unwind_caught_scoped`.
- Overflow-check panic window and drop-of-old-value panic window (converted
  T558i refusals): `unwind_overflow`, `unwind_drop_refill`.
- Move without refill on some path still refused:
  `tests/ui/closure_capture/unwind_no_refill_err.ax`
  (`AX_MOVE_USE_AFTER_MOVE`).

## Old tests changed

- Deleted `tests/ui/closure_capture/unwind_step_err.ax` (the T558i refusal
  of the now-accepted form; covered by `tests/run/closure_refill/`).
- Converted `unwind_check_err.ax`, `unwind_drop_err.ax`, `unwind_let_err.ax`
  from UI refusals to run tests `unwind_overflow.ax`,
  `unwind_drop_refill.ax`, `unwind_let_old_read.ax` with exact drop counts:
  these forms are now accepted with the hidden flag, which is the point of
  the task.
- Added two `tests/windows-only.list` entries for
  `run/closure_refill/unwind_*.ax [native]` / `[native-O1]`: x86_64-linux
  does not support `--panic unwind` yet, same reason as the existing
  `catch_unwind_box` entries. **This file is outside the task paths —
  architect: please extend paths to include `tests/windows-only.list`.**
  Native/native-O1 unwind coverage therefore runs on Windows CI, not here;
  abort native/native-O1 and all interp modes run on Linux. Skipped on
  Linux is not PASS.

## Shared-tree contamination (accept must split)

The shared working tree contains other tasks' WIP in files that overlap
T558o paths. Not T558o work, do not accept with this task:
`compiler/traits/solver.ax` and `compiler/traits/mono.ax` diffs are entirely
T564; `compiler/mir/lower/control.ax` contains T564 hunks (marked `// T564:`)
alongside the T558o flag-capture hunk; `compiler/mir/lower/mono.ax` is
entirely T564 WIP (in the snapshot it was stubbed locally only to build —
the stub is not in the shared tree). Snapshot builds therefore do not prove
the unmodified shared tree builds; QA should accept only the T558o hunks.

## Verification (snapshot `build-snap-T558o`, Linux, `-j2`)

- `FIXED-POINT (O1) OK`: sha256 `10630e2f688b37d1390c1aac3c5e4a29b5eea44245bc0b915280a636f24846da`.
- Targeted: `axtest closure_refill closure_capture` — TOTAL 440 PASS 400
  FAIL 0 SKIP 40 (skips are windows-only native unwind legs).
- `axtest conformance/p15` (MIR shape changed) — TOTAL 194 PASS 178 FAIL 0
  SKIP 16.
- `axtest --smoke` — TOTAL 58 PASS 53 FAIL 0 SKIP 5.
- `tools/archcheck.py` — 525 files scanned, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T558o` — `AXIOM0-PARSE OK`
  (a `field < expr` form found by this check was parenthesised first).
- Not run: full taskgate / memgate (QA runs taskgate once in a clean
  snapshot); Windows native unwind legs (no Windows host here).

## Files changed

- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/lower/control.ax
- compiler/own/cap.ax
- compiler/own/unsafe.ax
- tests/run/closure_refill/abort_no_panic.ax
- tests/run/closure_refill/unwind_async.ax
- tests/run/closure_refill/unwind_caught_scoped.ax
- tests/run/closure_refill/unwind_drop_refill.ax
- tests/run/closure_refill/unwind_fnmut_struct.ax
- tests/run/closure_refill/unwind_gen.ax
- tests/run/closure_refill/unwind_let_old.ax
- tests/run/closure_refill/unwind_let_old_read.ax
- tests/run/closure_refill/unwind_member.ax
- tests/run/closure_refill/unwind_nested.ax
- tests/run/closure_refill/unwind_no_panic.ax
- tests/run/closure_refill/unwind_overflow.ax
- tests/run/closure_refill/unwind_panic_first.ax
- tests/run/closure_refill/unwind_panic_second.ax
- tests/run/closure_refill/unwind_several.ax
- tests/ui/closure_capture/unwind_check_err.ax
- tests/ui/closure_capture/unwind_drop_err.ax
- tests/ui/closure_capture/unwind_let_err.ax
- tests/ui/closure_capture/unwind_no_refill_err.ax
- tests/ui/closure_capture/unwind_step_err.ax
- tests/windows-only.list
- _workspaces/reports/T558o-report.md

STATUS: COMPLETE round=1
