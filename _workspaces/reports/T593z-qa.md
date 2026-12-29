# T593z QA

## Round 0

Gate in snapshot `build-snap-T593z` (Linux, python3, -j2):

- Targeted `std_on_demand qa_item`: TOTAL 60 PASS 54 FAIL 0 SKIP 6,
  WEAK-NATIVE 0 — the acceptance tests themselves are green.
- Taskgate: **exit 1**, TOTAL 1102 PASS 715 FAIL 5 SKIP 382. Five failures
  outside the baseline, all the same missed pattern as the one this task
  fixed in `once.ax`: `Result.Ok(tmp[0])` moving `T` out of a `[1]T` in
  `std/sync/rc.ax:143`, rejected `AX_MOVE_OUT_OF_PLACE`. Failing ids:
  `std/sync/rc_basic.ax`, `std/sync/big_struct_sync.ax`,
  `std/async/executor/local_executor_rc.ax`,
  `std/async/panic_after_await/box_across_await.ax`,
  `std/async/structured/spec34_local_executor_example.ax`.
  `std/sync/rc.ax` is inside the task `paths:` (`std/sync`), so no architect
  unblock is needed: apply the same annotated unsafe-read fix there and
  re-gate. No baseline, no check weakening.
- Memgate PASS (5 workloads, milestone M2, inside taskgate output).
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5. Archcheck 511 files, 0 violations.
  Harness OK. `taskctl changes T593z` exit 0.
- Mutation: expected diagnostic in `qa_item_mut_capture_err.ax` changed to a
  bogus code → FAIL as required; restored byte-identical.

VERDICT: FAIL round=0

## Round 1

Gate in snapshot `build-snap-T593z` (Linux, python3, -j2):

- Round 0 finding fixed: `Rc.try_unwrap` in `std/sync/rc.ax` now reads
  `let val: T = *address_of_mut((*p).data)` (annotated) and returns
  `Result.Ok(val)`, mirroring `Arc.try_unwrap`; no check weakening, no baseline.
- Targeted `std_on_demand qa_item rc_basic big_struct_sync
  local_executor_rc spec34_local_executor_example` (`--no-cache`):
  TOTAL 72 PASS 58 FAIL 0 SKIP 14, WEAK-NATIVE 0.
- Taskgate: exit 1, TOTAL 1106 PASS 723 FAIL 1 SKIP 382. The sole failure
  outside the baseline is `std/async/panic_after_await/box_across_await.ax`
  [interp], exit 101 "panic in a destructor during unwinding" after
  `boxed 7` / `resumed`. Proven pre-existing and not caused by this task:
  restoring HEAD `std/sync/rc.ax` + `std/sync/once.ax` in the snapshot and
  re-running that single id reproduces the identical panic (TOTAL 3 PASS 0
  FAIL 1 SKIP 2); fixed files then restored byte-identical to the main tree.
  It needs its own task; not counted against T593z.
- Memgate PASS (5 workloads, milestone M2, inside taskgate output).
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5. Archcheck 511 files, 0 violations.
  Harness OK. `taskctl changes T593z` exit 0.
- Mutation: expected diagnostic in `qa_item_mut_capture_err.ax` changed to
  `AX_BOGUS_MUTATION` -> FAIL 1/1; restored byte-identical (sha256
  b65afe32...) -> PASS 1/1.

VERDICT: PASS round=1
