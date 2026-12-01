# T428t — Oracle `CANCEL_DROP` lifecycle event (SPEC-33 AXS-ASY-050)

## Round 0

### Design chosen
The preferred design: the oracle identifies the coroutine drop glue from MIR it already has. There is **no marker**
and **no change** to `compiler/mir/**`, MIR lowering or native codegen.

- `drop_expand_coroutine` (`compiler/mir/drop.ax`) expands the drop of a state machine place `P` (type
  `TY_COROUTINE`) inline into the dropping body:
  `bb_s: _t = copy P.0; switchInt(move _t) -> [0: <state-0 params>, 1..N: <live fields of SP_k>, otherwise: target]`.
  It has one arm per state, so `switch_count == variant_count` of the coroutine type.
- The only other MIR that reads field 0 of a coroutine value is the poll dispatch of the async poll body itself:
  `_3 = (*_1).0` in bb0 of `__ax_poll_<f>`. This read is excluded: local 1, `[DEREF, FIELD 0]`, and the body is an
  async poll body.
- `interp_note_coro_cancel_drop` (`compiler/interp/interp.ax`) runs at every `switchInt` whose block ends with
  `_t = copy <place>.0` and switches on `_t`. Only after these checks does it get the type and address of the base
  place `P` (`get_place_ptr` on the place without its last projection). It requires `TY_COROUTINE`,
  `switch_count == variant_count` and a discriminant `< variant_count` (a live state `0..N`). A COMPLETED
  (`0xFFFFFFFF`) or PANICKED (`0xFFFFFFFE`) tag records nothing and takes `otherwise`, as before. The event key is
  `(host address of P, def name of the coroutine type)`, the same key the poll entry uses (`__ax_poll_<name>` strips
  to the async fn's HIR name, which is `coro.def.name`).
- The hook is in all three terminator engines: `exec_mir_body`, `exec_task_terminator` (paired thread tasks) and
  `sched_step_thread`.
- `oracle_record_async_cancel_drop` (`compiler/interp/oracle.ax`) records the event on the `InterpAsyncFut` instance:
  `state_tag = <tag at drop>` and `is_cancelled = true`. A drop in state 0 is an instance that was never polled. If
  the entry at that address holds an earlier polled, completed or cancelled instance, the dropped one gets the next
  `fut_id` (the T428k rule, the same as a state-0 poll).
- Poll after cancel: the existing entry check in `oracle_record_async_poll` (`is_cancelled` and a non-zero tag) raises
  `polling a completed Future state machine`, the `AX_ASYNC_POLL_AFTER_COMPLETE` path. The drop glue leaves the tag
  unchanged, in native code too, so a re-poll of a dropped SUSPENDED future enters with tag `k+1` and panics. A new
  instance at the reused address starts in state 0, which is a new `fut_id` and polls normally
  (`cancel_then_reuse_slot.ax`).

### Where the event is recorded
The oracle has no event trace output: `compiler/interp` and the driver have no `--trace-async` and no event log, and
POLL/SUSPEND/COMPLETE are recorded the same way. So `CANCEL_DROP fut=<id> fn=<name> state=<tag>` is recorded in the
oracle's per-instance table `ctx.oracle.async_futs` (`InterpAsyncFut`):
- `fut_id`: `<id>`
- `name_ptr` / `name_len`: `<name>`
- `state_tag`: `<tag>`
- `is_cancelled = true`

It becomes observable through the lifecycle check (no POLL after CANCEL_DROP). The user-level
`std/future/mod.ax: trace_cancel_drop` stays (out of scope).

### Limitation (documented, not in scope)
An unsafe re-poll of an instance dropped while **UNPOLLED** (tag still 0) cannot be told apart from a new instance
constructed at the same address, because both enter in state 0. By the T428k rule it counts as a new instance and is
not rejected. Every SUSPENDED (`1..N`) drop is rejected on re-poll.

### No change to native code or the async layout
No file outside `compiler/interp` and the new tests changed. MIR, LIR, codegen and `inspect --emit=async-layout` are
therefore unchanged by construction. Every native run of the async suites below passes with its existing expected
output.

### Tests (`tests/run/async/oracle_cancel_drop/`)
| test | modes | checks |
|---|---|---|
| `cancel_unpolled.ax` | interp native | drop in state 0: params dropped once each, in reverse order (`drop b`, `drop a`) |
| `cancel_suspended_two_points.ax` | interp native | drop at SP0 (state 1) and at SP1 (state 2): sub-future first, then live guards in reverse declaration order, each once; `g3`, declared after SP0, is not dropped at SP0 |
| `drop_after_complete.ax` | interp native | drop after COMPLETE: no CANCEL_DROP, nothing dropped again |
| `cancel_then_reuse_slot.ax` | interp native | assigning over a suspended future cancels it; the new instance at the same address runs to `R3` |
| `poll_after_cancel_drop_panic.ax` | interp | `drop_in_place` of a suspended future, then a re-poll: exit 101, `polling a completed Future state machine`. Interp only, because polling a dropped future is UB in native code (no defined output) |

Pre-fix evidence: the base compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_d355c8bba9522b05.exe`, HEAD
inputs) on `poll_after_cancel_drop_panic.ax --interp` resumes the dropped future. It drops `nap` and `g1` a second
time, prints `R5not reached` and exits 0. The fixed compiler panics with exit 101.

### Results
Build: `python tools/build_axiomc.py --out build-T428t --root .` (`_workspaces/T428t_build.log`):
- STAGE1 OK
- STAGE2 (O1) OK
- FIXED-POINT (O1) OK, `sha256(axiomc2) == sha256(axiomc3) == aca77faa4bc9b253...`
- STAGE0-GUARD OK
- BUILD-AXIOMC OK

| run | ids/results | PASS | FAIL | notes |
|---|---|---|---|---|
| `axtest --filter run/async/oracle_cancel_drop/ --no-cache` | 13 results | 13 | 0 | all modes |
| `axtest -j 2 --filter run/async/ ui/async/ conformance/p11/ std/async/ interp/` (`_workspaces/T428t_suites.log`) | 696 results | 695 | 1 | WEAK-NATIVE 0; the single FAIL is `selfhost/interp/bundles_current.test` (generated bundle stale in the main tree because `compiler/interp` changed; the harness regenerates it in the snapshot) |
| snapshot `build-snap-T428t`, same suites (`_workspaces/T428t_snap_suites.log`) | 696 results | 696 | 0 | BASELINE OK, WEAK-NATIVE 0 (bundles regenerated by the snapshot, so `selfhost/interp/bundles_current.test` passes) |
| `taskgate --task T428t` (snapshot, `_workspaces/T428t_taskgate.log`) | 603 results | 603 | 0 | `TASKGATE T428t exit=0` |

The snapshot `build-snap-T428t` holds HEAD 1c9cd93 plus the 8 listed files and regenerated bundles (47 generators,
164 files). It does not include the main tree's uncommitted T428u `std/alloc/vec.ax`. The snapshot build
(`_workspaces/T428t_snap_build.log`): FIXED-POINT (O1) OK and BUILD-AXIOMC OK, sha256 `aca77faa4bc9b253...`, the same
as `build-T428t`.

taskgate (`-j 2`, `--changed` = the files below, json `build-snap-T428t/_workspaces/artifacts/taskgate-T428t.json`):

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 5 | 13 | 13 | 0 | 0 | 0 | 0 |
| affected | 215 | 545 | 545 | 0 | 0 | 0 | 0 |
| smoke | 35 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 250 | 603 | 603 | 0 | 0 | 0 | 0 |

- Gate checks:
  - smoke seed 241363522
  - archcheck clean (252 files, 0 violations)
  - BASELINE OK, failing ids: none
  - WEAK-NATIVE 13 in the run, 0 in the task's own/changed tests
  - wall time 1026 s
- taskgate deferred 6 selfhost bundle ids to the periodic full run:
  - `selfhost/driver/qa_driver_full_{interp,native}`
  - `selfhost/interp_opt/qa_interp_opt_{interp,native}`
  - `selfhost/obj_link_driver/qa_obj_link_driver_{diff,smoke}`
- Native output is unchanged: every async test that runs natively (`run/async/**`, `ui/async/**`, `conformance/p11/**`,
  `std/async/**`) passes against its existing expected stdout/exit, including:
  - `poll_after_cancelled_panic.ax`
  - `async_poll_cancelled_panic.ax`
  - `oracle_determinism/interp_repeat.test`

## Round 1

### QA F1: re-poll after a cancel was not rejected for a generic `async fn`
- **Cause** (confirmed): round 0 keyed the cancel event on `(address, coro.def.name)`. For a generic fn, `def` is the
  generic item, so the name is `wrap`. The poll entry keys on the monomorphised poll body name, `wrap_I1E`. The cancel
  therefore landed on a separate entry, and the re-poll found no `is_cancelled` mark. My round-0 claim that the two
  names are equal holds only for non-generic fns.
- **Fix**: both sides now share one identity, the coroutine `TypeId` after monomorphization. No MIR or codegen change.
  - `compiler/interp/value.ax`: new field `InterpAsyncFut.coro_ty` (0 = unknown, zeroed by
    `oracle_find_or_create_fut`).
  - `compiler/interp/interp.ax`: `interp_async_tag_offset` also returns the coroutine `TypeId`. That is the pointee of
    the poll body's `_1`, the same id the tag offset is computed from. `exec_mir_body` passes it to
    `oracle_record_async_poll`, which stores it on the instance. `interp_note_coro_cancel_drop` passes the dropped
    place's type (`base_ty`).
  - `compiler/interp/oracle.ax`:
    - `oracle_record_async_cancel_drop` first looks the instance up by `(address, coro_ty)` with
      `oracle_find_fut_by_coro`, and keeps that entry's poll name as its key.
    - Only when no polled instance matches (an UNPOLLED drop) does it fall back to `(address, def name)`, recording
      `coro_ty` on the new entry.
    - When several entries match, the last one wins. A cancel creates an entry only when none matches, so a later
      entry for the same address and type is always the live polled one. This covers a generic future dropped while
      unpolled (entry `wrap`), followed by a new instance at the same address that is polled (entry `wrap_I1E`), then
      dropped and re-polled.
- **New regression test**: `generic_unpolled_drop_then_repoll_panic.ax` (interp, exit 101). It covers that last-match
  case. QA's `qa_generic_repoll_panic.ax` covers the direct case.

### Results (round 1)
Build: `python tools/build_axiomc.py --out build-T428t --root .` (`_workspaces/T428t_build_r1.log`):
- FIXED-POINT (O1) OK, sha256 `87048a1cb788ba91...`
- BUILD-AXIOMC OK

Snapshot `build-snap-T428t`: HEAD e7a5d72 plus the 21 listed files, bundles regenerated (47 generators, 164 files). It
does not include T428u's `std/alloc/vec.ax`. The snapshot build (`_workspaces/T428t_snap_build_r1.log`) gives the same
sha256, FIXED-POINT OK.

| run | results | PASS | FAIL | notes |
|---|---|---|---|---|
| `axtest --no-cache --filter run/async/oracle_cancel_drop/` (main tree, before the new test) | 35 | 35 | 0 | all 10 QA tests pass, incl. `qa_generic_repoll_panic.ax` |
| snapshot suites `run/async ui/async conformance/p11 std/async interp` -j 2 (`_workspaces/T428t_snap_suites_r1.log`) | 719 | 719 | 0 | BASELINE OK, WEAK-NATIVE 0 |
| `taskgate --task T428t` -j 2 (snapshot, `_workspaces/T428t_taskgate_r1.log`) | 623 | 623 | 0 | `TASKGATE T428t exit=0` |

taskgate breakdown:

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 16 | 36 | 36 | 0 | 0 | 0 | 0 |
| affected | 226 | 568 | 568 | 0 | 0 | 0 | 0 |
| smoke | 34 | 55 | 55 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 260 | 623 | 623 | 0 | 0 | 0 | 0 |

- Gate checks:
  - smoke seed 3494812159
  - archcheck clean (252 files, 0 violations)
  - failing ids: none
  - WEAK-NATIVE 13 in the run, 0 in own/changed tests
  - wall time 1120 s
- Native output is unchanged for every async test. The only change is in `compiler/interp`, and every
  `interp native` async test passes against its existing expected output.

## Files changed
- compiler/interp/interp.ax
- compiler/interp/oracle.ax
- compiler/interp/value.ax
- tests/run/async/oracle_cancel_drop/cancel_unpolled.ax
- tests/run/async/oracle_cancel_drop/cancel_suspended_two_points.ax
- tests/run/async/oracle_cancel_drop/drop_after_complete.ax
- tests/run/async/oracle_cancel_drop/cancel_then_reuse_slot.ax
- tests/run/async/oracle_cancel_drop/poll_after_cancel_drop_panic.ax
- tests/run/async/oracle_cancel_drop/generic_unpolled_drop_then_repoll_panic.ax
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
- _workspaces/reports/T428t-report.md
- _workspaces/reports/T428t-qa.md

STATUS: COMPLETE round=1
