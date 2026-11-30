# T428k QA — the oracle must be deterministic

## Round 0

Gate of `_workspaces/reports/T428k-report.md` (`STATUS: COMPLETE round=0`). All builds and tests ran inside
`build-snap-T428k` (HEAD a2b66188 + the T428k change set + the QA tests below).

### Change set
- `taskctl.py changes T428k`: stages `compiler/interp/interp.ax`, `compiler/interp/oracle.ax`, the six files under
  `tests/run/async/oracle_determinism/` and the report; **no REFUSED line**. Edits are inside `paths:` /
  `locks: [compiler/interp, ...]`; `compiler/mir/async_lower.ax` unchanged; no shared file (axtest.py, CMake, CI,
  `diag/codes.def`, `driver/pipeline.c`) touched; nothing under `bootstrap/axiom0` (axiom0 freeze respected).
- `taskctl.py snapshot T428k` (after adding the QA tests): `HEAD a2b6618 + 11 changed`, `bundles regenerated: 47
  generator(s), 164 file(s)` — no BUNDLES FAILED.

### Build
- `python tools/build_axiomc.py --out build --root . --stage 2` (`_workspaces/T428k_qa_build.log`): inputs unchanged
  since the engineer's build (axiomc2 built 07:29, after the last source edit 07:22), `REUSED`, `BUILD-AXIOMC OK`
  sha256 `5aca36b3ac61a56f...` (= engineer's FIXED-POINT (O1) OK log `_workspaces/T428k_build2.log`). 0 warnings.

### Code review (both sides of the seam)
- Tag offset: `interp_async_tag_offset` takes `_1: mut_view<__AsyncState_f>` → coroutine type and calls
  `type_field_offset(coro, 0)` from `compiler/types/layout.ax` — the same layout routine (alignment-sorted for
  non-`repr(C)`/tuple) the native field projection uses, so interp and native agree on the tag position. Read both on
  poll entry and exit. `type_field_offset` frees its scratch array (no per-poll leak).
- Key `(host address, poll fn name)` in `oracle_find_or_create_fut`; a state-0 poll always starts a new instance
  (fresh `fut_id` if the entry was polled/completed/cancelled). Poll-after-complete detection keeps: `is_completed`
  mark, and tag `0xFFFFFFFF`/`0xFFFFFFFE` read at entry (now at the right offset).
- Removed `0xFFFFFFFE`-store heuristic + `oracle_record_async_cancel_drop`: grep of `compiler/ std/ spec/ tools/
  tests/{run,ui,conformance,std,interp}` — no other caller. The oracle never *emitted* a `CANCEL_DROP` event; the
  `CANCEL_DROP ...` lines checked by `tests/run/async/oracle_trace/nested_cancellation_trace.ax`,
  `qa_branch_suspend_cancel_trace.ax` and `conformance/p11/e11_4_async/async_cancellation_drop_order.ax` are printed
  by user code via `std/future/mod.ax: trace_cancel_drop`, independent of the removed code — all pass. The heuristic
  only fired on `STATE_PANICKED` stores (poll entry), i.e. it never modelled a drop; the poll-after-cancel ui/
  conformance tests (`ui/async/lifecycle/poll_after_cancelled_panic.ax`,
  `conformance/p11/e11_4_async/async_poll_cancelled_panic.ax`) still pass via the entry-tag check. No coverage lost;
  the real SPEC-33 AXS-ASY-050 `CANCEL_DROP` oracle hook remains unimplemented (pre-existing gap) — see Follow-ups.
- Scope item 2 (memory poisoning) declined with reasoning (interp allocations already zero-filled; the defect was
  host addresses leaking into semantics). Accepted: documented in the report, repeat-run test added instead.

### Acceptance criteria
1. 50 consecutive interp runs, identical and correct:
   `python tests/run/async/oracle_determinism/interp_repeat.py build/axiomc2.exe tests/run/async/oracle_determinism 50`
   → `ok ... 50 identical interp runs` for all 5 programs (4 engineer + 1 QA), `ORACLE-DETERMINISM-OK` (21 s).
   Pre-fix evidence: the older T428b-snapshot compiler (`build-snap-T428b/build/axiomc2.exe`, pre-T428k interp) on
   `param_at_tag_offset.ax --interp` → `panic: polling a completed Future state machine`, exit 101; fixed compiler →
   expected output.
2. Suites: `axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal -j 2 --filter run/async/
   --filter std/async/ --filter conformance/p11/ --filter ui/async/ --filter interp/ --baseline ...`
   (`_workspaces/T428k_qa_suites.log`): `TOTAL 627 PASS 627 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, BASELINE OK.
3. Normal gate incl. selfhost groups of `compiler/interp` — taskgate below.

### taskgate (`_workspaces/T428k_qa_taskgate.log`, json `_workspaces/artifacts/taskgate-T428k.json` in the snapshot)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 7 | 19 | 19 | 0 | 0 | 0 | 0 |
| affected | 42 | 107 | 107 | 0 | 0 | 0 | 18 |
| smoke | 34 | 53 | 53 | 0 | 0 | 0 | 11 |
| **total (dedup)** | 76 | 160 | 160 | 0 | 0 | 0 | 29 |

- Affected-set derivation: changed test files; `affected_map` `compiler/interp -> tests/run/basic, tests/run/intrinsics,
  tests/selfhost/interp`; generator checks of bundles embedding `compiler.interp.oracle` (`selfhost/driver`,
  `interp_opt`, `obj_link_driver` + their `bundles_current.test`); regenerated bundles as changed test files.
  UNMATCHED: none; UNRESOLVED / MAP-NOTE / DEFERRED: none; cache: mismatch none (20 of 31 hits re-verified).
- Smoke seed 2882832253 (one per group, includes `run/str/hello.ax` Xin chào thế giới, `ui/typeck/type_unknown.ax`,
  `diff/002-arithmetic.ax`); T134 canaries `run/intrinsics/assert_false.ax`, `panic_abort.ax` ran and PASS.
- WEAK-NATIVE: 13 in the run, 0 in the task's own/changed tests. Baseline: OK, failing ids none.
  archcheck clean (252 files, 0 violations). `TASKGATE T428k exit=0`, wall 636 s.
- `harness_check.py`: `HARNESS OK`. No timeouts.
- Note: the affected map does not select `run/async`, `std/async`, `conformance/p11`, `ui/async` for `compiler/interp`;
  they were run separately (criterion 2 above).

### Native evidence (step 4a)
- All own tests are `modes: interp native` with an exact `// stdout:` (the QA panic test: `exit: 101` + `stdout:` +
  `stderr-contains:`). `interp_repeat.test` compares against `stdout-contains: ORACLE-DETERMINISM-OK`, and the script
  itself compares every run to the `// stdout:` directive.
- Spot-proof (snapshot only): `python <scratchpad>/mut.py tests/run/async/oracle_determinism/param_at_tag_offset.ax`
  (`r(5)=1\n` → `r(5)=2\n`), then `axtest.py --no-cache --filter run/async/oracle_determinism/param_at_tag_offset` →
  `FAIL [interp]`, `FAIL [native]`, `FAIL [native-O1]` (stdout differs at byte 92), `TOTAL 3 FAIL 3`; restored and
  `cmp` identical with the main tree.

### QA adversarial tests (step 5)
- `qa_manual_poll_same_slot.ax` (exit 0, in the repeat set): futures polled by hand, no `block_on` — a completed
  `r(-1)` (sub-future at offset 0, tag not at offset 0) replaced in the same local by `r(-2)` (same address and poll
  fn: state-0 restart must not inherit "completed"); a suspended `f(-2)` dropped and replaced in the same slot; two
  live instances of `g` polled interleaved; a first-poll-ready future replaced in place. interp == native:
  `a=P,P,R1 b=P,R1 c=P,P,R1 i=P,P,R-6,R-3 s=R5`.
- `panics/qa_poll_after_complete_tag_not_at_0.ax` (negative; in a subdirectory because `interp_repeat.py` requires
  exit 0 of every `*.ax` in its own directory): poll after completion of `r(5)` whose tag is not at offset 0 and whose
  sub-future shares its address must still panic `polling a completed Future state machine`, exit 101, in both
  modes (existing lifecycle tests only cover tag-at-offset-0 layouts). PASS interp/native/native-O1.

### Findings
None blocking.

### Notes (non-blocking)
- `ui/async/lifecycle/poll_after_cancelled_panic.ax` and `conformance/p11/e11_4_async/async_poll_*_panic.ax` write
  the tag through `address_of_mut(fut) as *mut u32` (offset-0 assumption); correct for their layouts today
  (engineer note confirmed), fragile if layout changes.

### Follow-ups (architect)
- SPEC-33 AXS-ASY-050 `CANCEL_DROP` event and its "no POLL after CANCEL_DROP" / per-state drop verification are not
  implemented by the oracle (the removed heuristic never implemented them either). A real hook needs a marker on the
  coroutine drop glue (`drop_expand_coroutine`); candidate task, `InterpAsyncFut.is_cancelled` is kept for it.
- `tools/affected_map.txt`: consider mapping `compiler/interp` (async lifecycle) to `tests/run/async`, `tests/ui/async`,
  `tests/conformance/p11` so the per-task gate selects them automatically.

## Files changed
- tests/run/async/oracle_determinism/qa_manual_poll_same_slot.ax
- tests/run/async/oracle_determinism/panics/qa_poll_after_complete_tag_not_at_0.ax

VERDICT: PASS round=0
