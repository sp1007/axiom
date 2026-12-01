# T428t QA — Oracle `CANCEL_DROP` lifecycle event (SPEC-33 AXS-ASY-050)

## Round 0

Snapshot `build-snap-T428t` (HEAD e7a5d72 + the 8 task files, bundles regenerated). All builds and tests ran inside it,
`-j 2`. The snapshot compiler is the stage-2 axiomc built from the snapshot sources: `sha256(axiomc2_O1) ==
sha256(axiomc3_O1) == aca77faa4bc9b253...` (checked with `sha256sum`; fixed point holds); `compiler/interp/*.ax` in the
snapshot are byte-identical to the main-tree files.

### 1. Change set and shape of the change
- `taskctl.py changes T428t`: stages exactly the 8 listed files (no REFUSED line; the `STATUS:` line is ignored as
  documented). Only `compiler/interp/{interp,oracle}.ax` and the new tests changed: no change to `compiler/mir/**`,
  lowering, LIR or codegen, so native output and `inspect --emit=async-layout` are unchanged by construction.
- Design read: `interp_note_coro_cancel_drop` is called at every `switchInt` in the three terminator engines
  (`exec_mir_body`, `exec_task_terminator`, `sched_step_thread`). Cheap rejects come first (last statement of the block
  is `_t = copy <place>.0`, `_t` is the switch operand); only then `get_place_ptr` on the base place, which is checked
  for `TY_COROUTINE`, `switch_count == variant_count` and tag `< variant_count`. The poll dispatch `(*_1).0` of
  `__ax_poll_*` is excluded. COMPLETED (`0xFFFFFFFF`) and PANICKED (`0xFFFFFFFE`) tags record nothing.
- `harness_check.py`: `HARNESS OK`. `archcheck`: 252 files, 0 violations.

### 2. Gate scope run (`taskgate`, snapshot, `-j 2`)
Command: `python tools/taskgate.py --task T428t --compiler build/axiomc2.exe --build-dir build --exclude-requires
axiom0-internal -j 2 --changed @<8 task files + my 7 passing QA tests> --json-out
_workspaces/artifacts/taskgate-T428t-qa.json` (log: scratchpad `taskgate.log`, 672 s).

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 12 | 30 | 30 | 0 | 0 | 0 | 0 |
| affected | 222 | 562 | 562 | 0 | 0 | 0 | 27 |
| smoke | 34 | 57 | 57 | 0 | 0 | 0 | 15 |
| total (dedup) | 255 | 616 | 616 | 0 | 0 | 0 | 42 |

`TOTAL 616 PASS 616 FAIL 0 SKIP 0 XFAIL 0`, `TASKGATE T428t exit=0`. Failing ids: none (BASELINE OK). archcheck clean.
WEAK-NATIVE 13 in the run, 0 in the task's own/changed tests. Cache: 42 hits, verification sample 20 of 35, mismatch
none. No UNMATCHED / UNRESOLVED / MAP-NOTE; 6 selfhost bundle ids DEFERRED to the periodic full run (the same six as in
the engineer's gate). Affected-set derivation: `tools/affected_map.txt` row `compiler/interp -> tests/async`-style
groups (run/async, ui/async, conformance/p11, std/async, interp) plus symbol/path grep of the changed modules; groups:
conformance 29, run 101, selfhost 6, std 68, ui 23, one smoke id for every other top-level group.

Explicit `--no-cache` re-runs of the named acceptance tests:
`poll_after_cancelled_panic` (ui/async/lifecycle) 3/3, `async_poll_cancelled_panic` 3/3,
`oracle_determinism/interp_repeat.test` 1/1, `oracle_trace/` 15/15, `addr_stable_locals/` 42/42, all PASS, WEAK-NATIVE 0.

### 3. Native-evidence check (step 4a)
- Every new test with `modes: interp native` has an exact `stdout:` (not just exit 0); the only interp-only tests are
  the polling-a-dropped-future panic ones (UB natively, documented in the file).
- Spot proof: mutated `cancel_suspended_two_points.ax` expectation in the snapshot only (swapped `drop g2`/`drop g1`
  in the `x:` line, via `scratchpad/mut.py`). `axtest --filter run/async/oracle_cancel_drop/cancel_suspended_two_points
  --no-cache`: `TOTAL 3 PASS 0 FAIL 3` (interp, native and native-O1 all FAIL with "stdout differs"). Restored from a copy
  (`diff` against the main tree: identical), re-run `TOTAL 3 PASS 3`.
- Cross-mode agreement: my five `interp native` QA tests print identical bytes interp vs native (compared with `cmp`
  of `run` vs `run --interp` before the expectation was written).

### 4. Mutation / pre-fix evidence
HEAD's oracle (`_workspaces/artifacts/compiler-cache/axiomc2_O1_d355c8bba9522b05.exe`; its inputs.json hashes for
`compiler/interp/interp.ax` and `oracle.ax` equal `git show HEAD:` of both files) run with `run --interp` on
`poll_after_cancel_drop_panic.ax`, `qa_nested_repoll_panic.ax`, `qa_moved_repoll_panic.ax`: all exit 0 (the cancelled
future is resumed). The task compiler exits 101 with `polling a completed Future state machine`. The panic tests
therefore fail on HEAD and pass with the change.

### 5. Adversarial tests (added under `tests/run/async/oracle_cancel_drop/`)
| test | modes | what it tries | result |
|---|---|---|---|
| `qa_shape_user_switch.ax` | interp native | user struct / tuple field-0 `match` with 4 / 3 arms; one-state `async fn` (no await) polled and dropped, dropped unpolled; two-state future polled twice between user switches | PASS |
| `qa_nested_drop.ax` | interp native | outer dropped while inner suspended; outer unpolled; outer completed | PASS (order `nap, gi, ip, go` once each) |
| `qa_nested_repoll_panic.ax` | interp | outer dropped in place while inner suspended, then re-polled | PASS (exit 101) |
| `qa_moved_before_drop.ax` | interp native | unpolled future moved to another local / into a generic callee, dropped there; moved-from slot reused | PASS |
| `qa_moved_repoll_panic.ax` | interp | moved (unpolled), polled, `drop_in_place`, re-polled | PASS (exit 101) |
| `qa_loop_slot_reuse.ax` | interp native | same stack slot every iteration: suspended+dropped, completed, unpolled+dropped | PASS (no spurious panic) |
| `qa_generic_async.ax` | interp native | two instantiations of one generic `async fn`, dropped suspended / unpolled / completed | PASS (drop order only) |
| `qa_future_in_aggregate.ax` | interp native | future as `t.0` / `t.1` of a tuple; tuple dropped | PASS |
| `qa_aggregate_repoll_panic.ax` | interp | tuple dropped in place, `t.0` re-polled | PASS (exit 101) |
| `qa_generic_repoll_panic.ax` | interp | generic `async fn` instance dropped in place while suspended, re-polled | **FAIL** (exit 0, F1) |

Own directory after my additions: `axtest --filter run/async/oracle_cancel_drop/ --no-cache`: `TOTAL 35 PASS 34 FAIL 1`
(the one failure is `qa_generic_repoll_panic.ax`).

### 6. Findings
**F1 (FAIL). A re-poll after a cancel is not rejected for generic `async fn` instances.**
- Repro: `tests/run/async/oracle_cancel_drop/qa_generic_repoll_panic.ax` (`async fn wrap<T: Copy>(v: T, g: G) -> T`
  with one await; `wrap<u32>(..)` polled once, `drop_in_place`, polled again): `run --interp` exits 0, resumes the
  state machine and prints `drop nap`/`drop g1`/`drop a` a second time followed by `not reached`. Expected exit 101 with
  `polling a completed Future state machine`. The non-generic twin (`scratchpad/v/a_nongeneric.ax`) panics correctly;
  `wrap<i64>` behaves like `wrap<u32>`.
- Likely cause (read, not rebuilt): the cancel event is keyed `(host address, name)` with `name = coro_t.def.name`
  (`interp_note_coro_cancel_drop`, interp.ax). For a generic fn the coroutine type's `def` is the generic item
  (`typeck.ax:13656` passes `it`, so the name is `wrap`), while the poll entry keys on the monomorphised poll body name
  (`__ax_poll_wrap_I1E`, `mangle_instance_name`; `inspect --emit=async-layout` prints `async_fn wrap_I1E`). The two
  entries never meet, so `oracle_record_async_poll` finds no `is_cancelled` mark. The engineer's report states the
  two names are equal; that holds only for non-generic fns.
- Fix direction: use the same name on both sides (derive the poll name from the monomorphised instance when recording
  the cancel, or key the entry by address plus the coroutine `TypeId`/def and compare names with the `_I<n>E` suffix
  stripped). Regression test: `qa_generic_repoll_panic.ax` (already in the tree).

### 7. Documented gap evaluated: re-poll after a drop of an UNPOLLED future
Observed (`scratchpad/v/unpolled_repoll.ax`): `drop_in_place` of a never-polled future, then `poll`: no panic, the
future starts running from state 0 (exit 0). Decision: **acceptable limitation, not a FAIL.** A state-0 poll always
starts a new instance by the T428k rule, and the oracle does not observe construction, so a dropped-unpolled instance
and a new instance written at the same address are indistinguishable (both enter with tag 0). Scope item 2 of the task
(reject a poll of the cancelled instance) and its second clause (a new instance at a reused address is a new `fut_id`)
cannot both hold for tag 0 without a construction hook; the acceptance test list asks for the SUSPENDED case, which
works. Native behaviour of such a re-poll is UB anyway. Recorded as Follow-up 1.

### 8. Other observations (not FAILs)
- Spawned-thread path: the poll lifecycle (`oracle_record_async_poll`/suspend/complete) is recorded only in
  `exec_mir_body` (interp.ax:5350/5644/5646). In a spawned thread (scheduler path) a drop_in_place + re-poll is not
  rejected, with or without T428t (`scratchpad/t/qa_thread_repoll_panic.ax` prints `joined ok` on both HEAD's oracle and
  the new one). So the hook added to `sched_step_thread` and `exec_task_terminator` is correct by shape but cannot be
  observed end-to-end. Pre-existing gap, Follow-up 2.
- Incidental, pre-existing at HEAD (checked with HEAD's compiler): polling through a generic `F: Future` bound
  (`fn drive<F: Future>(mut f: F) { let _ = f.poll(mut_view(cx)); }`) fails with `AX_VERIFY_CALL_SIGNATURE: call
  destination type mismatch`. Follow-up 3.
- `run --interp -O1` of any async test fails with `AX_VERIFY_UNINIT_USE: drop flag local is not initialized in bb0`
  at HEAD as well (not related to this task).
- Perf: the new check adds a few field reads per `switchInt`; `get_place_ptr` runs only after the structural match.
  No timeout was observed (suite wall time 672 s, same order as sibling gates).

### 9. Follow-ups (architect)
1. Decide the unpolled-cancel rule: either record that SPEC-33 AXS-ASY-050 "no POLL after CANCEL_DROP" only covers
   states `1..N`, or add a construction marker so a state-0 cancel can be told from a reused slot.
2. File a task to record the poll lifecycle (and so enforce poll-after-cancel/complete) in the thread-scheduler paths
   of the oracle.
3. File a compiler-bug task for `f.poll(...)` on a generic `F: Future` (`AX_VERIFY_CALL_SIGNATURE`).

## Files changed
- tests/run/async/oracle_cancel_drop/qa_shape_user_switch.ax
- tests/run/async/oracle_cancel_drop/qa_nested_drop.ax
- tests/run/async/oracle_cancel_drop/qa_nested_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_moved_before_drop.ax
- tests/run/async/oracle_cancel_drop/qa_moved_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_loop_slot_reuse.ax
- tests/run/async/oracle_cancel_drop/qa_generic_async.ax
- tests/run/async/oracle_cancel_drop/qa_generic_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_future_in_aggregate.ax
- tests/run/async/oracle_cancel_drop/qa_aggregate_repoll_panic.ax
- _workspaces/reports/T428t-qa.md

VERDICT: FAIL round=0

## Round 1

Re-gate of the engineer's round-1 fix in the refreshed snapshot `build-snap-T428t` (HEAD e7a5d72 + 21 files, bundles
regenerated). Everything ran inside it, `-j 2`.

### 1. F1 verification and build
- Build / fixed point: the snapshot was rebuilt by the coordinator (axiomc2.exe 08:54, sources 08:10). I did not repeat
  the 25-minute build; I verified it instead: `sha256sum` of `axiomc2_O1`, `axiomc3_O1` and `axiomc2.exe` are all
  `87048a1cb788ba91...` (fixed point holds), and `build/axiomc2_O1.exe.inputs.json` records the same sha256 as the
  snapshot's `compiler/interp/{interp,oracle,value}.ax`, which are byte-identical to the main-tree files (`cmp`).
- `axtest --filter run/async/oracle_cancel_drop/ --no-cache -j 2` (before my new tests): `TOTAL 36 PASS 36 FAIL 0`,
  WEAK-NATIVE 0. `qa_generic_repoll_panic.ax` now exits 101 with `polling a completed Future state machine`, and the
  engineer's `generic_unpolled_drop_then_repoll_panic.ax` passes. **F1 is fixed.**
- Design read of the new keying (`oracle_record_async_cancel_drop`, `oracle_find_fut_by_coro`): the cancel finds the
  polled instance by `(address, coroutine TypeId)` (the type recorded on POLL from the poll body's `_1` pointee, the
  drop site passes the dropped place's type), keeps that entry's poll name as the key, and falls back to
  `(address, def name)` only when no polled entry matches (never-polled drop). Last match wins. No change outside
  `compiler/interp`.

### 2. Attempts to break the new keying (6 new tests under `tests/run/async/oracle_cancel_drop/`)
| test | modes | attack | result |
|---|---|---|---|
| `qa_generic_two_inst_same_slot.ax` | interp native | `wrap<u32>` suspended+dropped, `wrap<i64>` run to completion, `wrap<u32>` fresh, `wrap<i64>` fresh, all in the same slot: no stale entry of the other instantiation or of an earlier instance may panic | PASS, interp == native bytes |
| `qa_generic_other_inst_repoll_panic.ax` | interp | a cancelled `wrap<u32>` entry at the address, then `wrap<i64>` suspended, `drop_in_place`, re-poll: must still panic through its own entry | PASS (exit 101) |
| `qa_generic_reassign_repoll_panic.ax` | interp | most-recent-entry rule: assignment over a suspended generic future (cancel, new instance runs to completion, `done`), then a third instance suspended, dropped in place, re-polled | PASS: no panic for the reassignments, exit 101 at the final re-poll |
| `qa_generic_nested_drop.ax` | interp native | generic `outer<T>` awaiting generic `inner<T>` (two instantiations of each): dropped with the inner suspended, run to completion, dropped unpolled | PASS, interp == native bytes, drop order `nap, gi, ip, go` once each |
| `qa_generic_nested_repoll_panic.ax` | interp | `outer<u32>` suspended on `inner<u32>`, dropped in place, re-polled | PASS (exit 101) |
| `qa_generic_in_generic_fn_repoll_panic.ax` | interp | the drop site and the re-poll sit inside a generic non-async fn `run<T>` (the dropped place has the substituted coroutine type) | PASS (exit 101): the TypeId at the drop site equals the poll-side id after substitution |

"A generic future moved between drop and re-poll": a value dropped in place cannot be moved afterwards without UB, so I
covered the two defined variants: a generic future moved (unpolled) before it is polled and dropped
(`qa_moved_before_drop.ax`, `qa_moved_repoll_panic.ax`, non-generic type but the same keying) and the
reassignment-over-a-dropped-slot case above. No false positive and no missed panic found.

### 3. Gate scope
- `taskgate --task T428t --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2
  --changed @<3 compiler files + all 21 oracle_cancel_drop tests>` (672 s class run, 659 s wall):

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 22 | 46 | 46 | 0 | 0 | 0 | 0 |
| affected | 232 | 578 | 578 | 0 | 0 | 0 | 22 |
| smoke | 35 | 58 | 58 | 0 | 0 | 0 | 11 |
| total (dedup) | 267 | 636 | 636 | 0 | 0 | 0 | 33 |

  `TOTAL 636 PASS 636 FAIL 0`, `TASKGATE T428t exit=0`; failing ids none (BASELINE OK); archcheck clean (252 files, 0
  violations); WEAK-NATIVE 13 in the run, 0 in the task's own/changed tests; cache verification sample 20 of 33 hits,
  mismatch none; smoke seed 2068000293.
- Async groups, `--no-cache`: `axtest -j 2 --exclude-requires axiom0-internal --baseline ... --filter run/async/ --filter
  ui/async/ --filter conformance/p11/ --filter std/async/`: `TOTAL 624 PASS 624 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK,
  WEAK-NATIVE 0 (includes `poll_after_cancelled_panic`, `async_poll_cancelled_panic`, `oracle_trace/`,
  `addr_stable_locals/`, `oracle_determinism/interp_repeat.test`).
- Native evidence: all my new `interp native` tests carry exact `stdout:` and were compared interp vs native with `cmp`
  before the expectation was written; the round-0 mutation proof (native FAIL on a swapped drop line) stands, the tests
  it relates to are unchanged by the fix.

### 4. Findings
None new. F1 fixed with regression tests (`qa_generic_repoll_panic.ax`, `generic_unpolled_drop_then_repoll_panic.ax`,
plus the six above). The round-0 follow-ups (unpolled-drop re-poll gap, poll lifecycle not recorded on the thread
scheduler path, `f.poll` through a generic `F: Future` bound failing with `AX_VERIFY_CALL_SIGNATURE`) remain open for
the architect; none is caused by this task.

## Files changed
- tests/run/async/oracle_cancel_drop/qa_generic_two_inst_same_slot.ax
- tests/run/async/oracle_cancel_drop/qa_generic_other_inst_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_generic_reassign_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_generic_nested_drop.ax
- tests/run/async/oracle_cancel_drop/qa_generic_nested_repoll_panic.ax
- tests/run/async/oracle_cancel_drop/qa_generic_in_generic_fn_repoll_panic.ax
- _workspaces/reports/T428t-qa.md

VERDICT: PASS round=1
