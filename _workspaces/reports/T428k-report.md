# T428k report — the oracle must be deterministic

## Summary
The "polling a completed Future state machine" panic of the interpreter (T428a-qa defect 6, intermittent; T428h
pre-existing defect 1, deterministic with `f(-1i64)`) had one root and two contributing defects, all in the oracle's
async lifecycle tracker (`compiler/interp`). `async_lower` and its MIR are correct (native was always right); nothing
in `compiler/mir/async_lower.ax` changed.

### Root cause
1. **Tag read at the wrong offset.** `exec_mir_body` read the state tag of `__ax_poll_<fn>`'s `self` as
   `*(self as *const u32)`, i.e. at byte offset 0. The tag is field 0 of the coroutine type, but `layout.ax`
   orders non-`repr(C)` fields by alignment/size, so the tag is at offset 0 only when no field is more aligned than
   `u32`. `inspect --emit=async-layout` of the T428h program: `param h: i64 (offset=0)`. So the oracle read the low
   half of `h`: `f(-1i64)` → `0xFFFFFFFF` (COMPLETED), `f(-2i64)` → `0xFFFFFFFE` → panic on the first poll. In the
   T428a programs offset 0 held a sub-future/live local; in-place locals (ADR-0050) and views hold **host
   addresses**, whose value differs run to run — the source of the nondeterminism.
2. **Futures keyed by address only.** The tracker identified a future by its host address. Layout may put a
   sub-future at offset 0 of its parent's state (`c_pass` → `leaf(..)`, `r(h)` → `f(h)`), so parent and child shared
   one entry: the child completing marked the parent completed and the parent's next poll panicked. Which entry an
   address hit also depended on host allocator reuse of frame storage across `block_on` calls.
3. **Bogus "cancel" heuristic.** Every 4-byte constant store of `0xFFFFFFFE` marked the *store address* as a
   cancelled future. That value is `STATE_PANICKED`, written by every poll body on entry (bb_unpack) and on every
   ready step, and by any unrelated program store. The address-keyed "cancelled" mark poisoned whatever future later
   lived at that address.

### Fix (`compiler/interp/interp.ax`, `compiler/interp/oracle.ax`)
- `interp_async_tag_offset`: takes the coroutine type from the poll body's `_1: mut_view<__AsyncState_f>` and reads
  the tag at `type_field_offset(coro, 0)` on poll entry and exit (same offset native uses via the field projection).
  Bodies whose `_1` is not a view of a coroutine are not tracked.
- `oracle_find_or_create_fut` matches **(host address, poll function name)**. Two live futures of the same `async fn`
  cannot share an address (that would need an infinitely sized state), so the key is unique.
- `oracle_record_async_poll`: a poll in state 0 is always a new instance (state machines never return to 0); if the
  entry at that key was polled before, the new instance gets the next `fut_id`. Identifiers and checks no longer
  depend on how the host reuses addresses.
- The `0xFFFFFFFE`-store heuristic and `oracle_record_async_cancel_drop` are removed (no other caller; grep of
  `compiler/`, `std/`, `tests/` non-bundle sources). Poll-after-complete/-cancel is still detected deterministically:
  the oracle panics on entry when the tag (now read correctly) is `0xFFFFFFFF`/`0xFFFFFFFE` or the instance is
  marked completed, and the poll body's own `bb_invalid` assert does the same in both backends
  (`ui/async/lifecycle/poll_after_{completed,cancelled}_panic.ax`, `conformance/p11/e11_4_async/async_poll_*_panic.ax`
  still pass).

### Scope item 2 (memory poisoning) — decision
Not added: every interpreter allocation (frame storage, local pointer tables, program heap, return buffers, TLS
slots) is already zero-filled (`interp_zero_bytes` after each `heap_alloc` in `frame.ax`, `value.ax`,
`interp.ax`), so interpreter-memory contents are already deterministic, and reads of uninitialised program places are
reported by `interp_check_init_read_ty`. The nondeterminism came from host *addresses* leaking into semantics, which
poisoning would not catch. The determinism check added instead is the repeat-run test below
(`interp_repeat.test`: every program of the directory 20x under `run --interp`, byte-identical stdout and exit code,
equal to the expected output).

## Tests (`tests/run/async/oracle_determinism/`, all `modes: interp native`, exact `// stdout:`)
- `ret_tuple_then_pass.ax` — the T428a minimal pair (`c_ret_tuple` then `c_pass`).
- `borrow_programs.ax` — the T428a larger program (15 borrow-only async programs; expected output = native).
- `param_at_tag_offset.ax` — the T428h program `f(-1i64)` plus `f(-2)`, `f(5)`, live parameter `g(-1|-2)`,
  `u32` parameters `0xFFFFFFFF`/`0xFFFFFFFE`, and parent/child sharing an address `r(-1)`, `r(5)`.
- `address_reuse.ax` — 40 rounds of tuple-returning, guard-passing, negative-parameter futures and a future cancelled
  while suspended, so many instances of different shapes reuse host addresses.
- `interp_repeat.test` + `interp_repeat.py` — runs each of the above 20x under `run --interp`.

Before the fix (snapshot build of HEAD 9c831f8): `param_at_tag_offset` program panicked in interp (T428h repro: exit
101), `ret_tuple_then_pass`/`borrow_programs` panicked in `c_pass` (10/10 runs on this host). With only fix 1 the
first two `f` cases passed but `r(-1)` and `borrow_programs` still panicked (fix 2 needed).

## Evidence (all in `build-snap-T428k`)
- Build: `python tools/build_axiomc.py --out build --root . --stage 2` (`_workspaces/T428k_build2.log`):
  `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK` (axiomc2 sha256 recorded in the log). No warnings.
- 50 consecutive interp runs per program (`interp_repeat.py build/axiomc2.exe tests/run/async/oracle_determinism 50`):
  `ok ... 50 identical interp runs` for all 4, `ORACLE-DETERMINISM-OK` (36 s). Each equals native output.
- Suites: `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal -j 2 --filter run/async/
  --filter std/async/ --filter conformance/p11/ --filter ui/async/ --filter interp/` (`_workspaces/T428k_suites.log`):
  `TOTAL 621 PASS 621 FAIL 0`, `WEAK-NATIVE 0` (includes `selfhost/interp*` groups via the `interp/` filter).
- taskgate: see "Gate" below.

## Notes for the architect
- SPEC-33 AXS-ASY-050 lists a `CANCEL_DROP` event in the oracle; the interpreter never had a real hook for it (the
  removed heuristic recorded `STATE_PANICKED` stores, not drops — coroutine drop glue is expanded inline by
  `drop_expand_coroutine` and writes no sentinel). A correct hook needs a marker on the coroutine drop glue (MIR) —
  candidate follow-up; the `is_cancelled` field of `InterpAsyncFut` is kept for it.
- Tests `ui/async/lifecycle/poll_after_cancelled_panic.ax` and `conformance/p11/e11_4_async/async_poll_*_panic.ax`
  write the tag through `address_of_mut(fut) as *mut u32`, i.e. assume offset 0; true for their state layouts (no
  field more aligned than `u32`), but a layout-dependent assumption.

## Gate
`python tools/taskgate.py --task T428k --compiler build/axiomc2.exe --build-dir build --exclude-requires
axiom0-internal -j 2` in `build-snap-T428k` (`_workspaces/T428k_taskgate.log`): own + affected (incl. the selfhost
groups embedding `compiler/interp`: `selfhost/interp`, `interp_opt`, `driver`, `obj_link_driver` bundles and their
`bundles_current.test`) + smoke: `TOTAL 159 PASS 159 FAIL 0`, BASELINE OK (failing ids: none), archcheck clean
(252 files, 0 violations), `TASKGATE T428k exit=0`. WEAK-NATIVE: 0 in this task's own/changed tests (13 in the
whole selection, all in pre-existing tests outside this task).

## Files changed
- compiler/interp/interp.ax
- compiler/interp/oracle.ax
- tests/run/async/oracle_determinism/ret_tuple_then_pass.ax
- tests/run/async/oracle_determinism/borrow_programs.ax
- tests/run/async/oracle_determinism/param_at_tag_offset.ax
- tests/run/async/oracle_determinism/address_reuse.ax
- tests/run/async/oracle_determinism/interp_repeat.py
- tests/run/async/oracle_determinism/interp_repeat.test

STATUS: COMPLETE round=0
