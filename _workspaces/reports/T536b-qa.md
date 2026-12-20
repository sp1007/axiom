# T536b QA report

## Round 0

Gate run entirely in `build-snap-T536b/` (HEAD 7f1cb2ee + this task's change set). Main tree never built or tested.

### Checks and evidence
- `taskctl.py changes T536b`: no REFUSED line. `git diff compiler/interp/interp.ax` (main tree) shows only T536b's two hunks
  in `sched_thread_panic_death`; the snapshot copies of `interp.ax`, `executor.ax`, `thread.ax` are byte-identical (`cmp`)
  to the main tree.
- Build: `python tools/build_axiomc.py --out build` in the snapshot: BUILD-AXIOMC OK (inputs hash reused, axiomc2 sha256
  0171e6b0326ecc73, fixed point O1 OK as in the engineer's report).
- Full per-task gate: `python tools/taskgate.py --task T536b --compiler build/axiomc2.exe --build-dir build
  --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T536b.json`
  (log `_workspaces/T536b_qa_taskgate.log`). 599 ids = own 8 + affected 564 + smoke 37; **TOTAL 1360 PASS 1358 FAIL 2**,
  wall 704 s. Own: 24/24 PASS. Smoke: 56/56 PASS. archcheck clean (279 files, 0 violations). `MEMGATE PASS` (5 workloads, M0).
  `WEAK-NATIVE: 11 in the run; 0 in the task's own/changed tests`. No UNMATCHED / UNRESOLVED; CACHED 0 (`--no-cache`-equivalent
  fresh run, miss 170, uncacheable 429). Deferred to the periodic run: 6 `selfhost/` ids (`driver/qa_driver_full_*`,
  `interp_opt/qa_interp_opt_*`, `obj_link_driver/qa_obj_link_driver_*`).
- Affected set derivation (taskgate): changed `std/async/executor.ax`, `std/sys/windows/thread.ax`, `compiler/interp/interp.ax`,
  grep of public names (`LocalExecutor`, `WorkerData`, ...) across `tests/`, plus the map row `compiler/interp -> tests/std/async`.
  It covers std/async, std/thread, run/thread*, run/panic*, run/catch_unwind*, run/fiber*, conformance/p11 (e11_3, e11_5, e11_6),
  perf/p11_executor (all present in the affected list; all PASS except the two findings below).
- Native evidence (4a): every touched test checks `exit: 101` + exact `stderr:` + exact `stdout:` (abort tests) or exact
  `stdout:` (unwind and contained-thread tests); no assert-only tests. Mutation proof, snapshot only (restored afterwards,
  `cmp` against main tree): `sed -i 's#^// exit: 101#// exit: 102#'` on `worker_panic_exits_101.ax` -> FAIL in interp, native and
  native-O1 (`exit code 101, expected 102`). A second mutation (below) proves the tag logic is live in all three legs.
- Scrutiny items:
  - Tag collision: `WorkerData.magic` is the first field of a `@repr(C)` struct, set before spawn. `std.thread.spawn`
    contexts start with the runtime's own `AXTHRPKT` packet, so a user thread cannot carry the tag. Only a raw
    `std.core.host.thread_spawn` whose context begins with exactly 0x4158455857524B52 opts out (documented by
    `qa_raw_ctx_exact_tag_exits_101.ax`, a deliberate contract). Neighbouring values (tag+1, tag-1, one bit flipped) and a null
    context stay contained (`qa_raw_ctx_tag_near_miss_contained.ax`). Mutation: changing the first run to the exact tag makes
    the test FAIL in all three legs with exit 101 (tag logic live, interp and native agree).
  - Slot reuse: `__ax_host_thread_spawn` resets `uncontained = 0` before the tag check. `qa_slot_reuse_after_shutdown_contained.ax`
    (Executor.new(3), shutdown, two user-thread panics, a second Executor) PASS in all legs: the flag does not leak.
  - Layout: `WinThreadSlot.pad0: u32` -> `uncontained: u32`, same offset and size. `WorkerData` grows by one u64 at offset 0; it is
    allocated via `size_of<WorkerData>()` and no hard-coded size/offset exists outside executor.ax (grep).
  - Unwind unchanged: `worker_panic_unwind_joins.ax` PASS, `catch_unwind` in `tcb_poll_fn` still first; `user_thread_still_contained.ax`
    and `tests/std/thread/**`, `run/panic_hook_slot` PASS.
  - interp.ax: only the `sched_thread_panic_death` hunks; the pending panic state is restored before returning, so the run ends 101.

### Findings
1. **FAIL — regression: 2 `ui` tests fail because `WorkerData` gained a field.** New failures outside the baseline, caused by
   this task (HEAD has them passing: they construct a `WorkerData { ... }` literal that now misses `magic`):
   - `tests/ui/comptime/qa_t575_handle_names_err.ax:46` (`AX_TYPE_MISSING_FIELD`, then the four expected `AX_CTM_RESOURCE_ESCAPE`
     lines 82-85 are not reported).
   - `tests/ui/comptime/qa_t575_std_audit_err.ax:56` (same; expected escapes at lines 67-74 are missing).
   Repro: `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build ui/comptime/qa_t575_handle_names_err
   ui/comptime/qa_t575_std_audit_err` in the snapshot. Verified fix (snapshot only, then restored): add `magic: 0u64,` (or the tag)
   as the first field of the `WorkerData { ... }` literal in each file (line 46 resp. 56): both tests PASS. The engineer should apply
   this in the main tree and add both files to the task's `paths:` and to `## Files changed` (they are outside the current
   `paths:`, so `taskctl accept` would refuse them otherwise). Not baselined, so the gate cannot pass without it.

No other findings. No spec deviation.

### Files changed
- tests/std/async/abort_worker_panic/qa_raw_ctx_tag_near_miss_contained.ax
- tests/std/async/abort_worker_panic/qa_raw_ctx_exact_tag_exits_101.ax
- tests/std/async/abort_worker_panic/qa_slot_reuse_after_shutdown_contained.ax

### Follow-ups
- The interpreter's raw `host.thread_spawn` rejects a context pointing at a 16-byte object (AX_UNSAFE_INTERP_UB, needs a 48-byte
  object like the AXTHRPKT packet size); not a T536b matter, noted for the interp owner.
- Engineer's Follow-up 1 (interpreter does not print `panic:` for a contained user-thread panic) stays open for axiom-semantics.

VERDICT: FAIL round=0

## Round 1

Re-gate of the round-0 finding (snapshot `build-snap-T536b` refreshed: HEAD 7f1cb2ee + 15 files).

### Checks and evidence
- Finding 1 fixed: `git diff HEAD -- tests/ui/comptime` is exactly `+        magic: 0u64,` in `qa_t575_handle_names_err.ax` and
  `qa_t575_std_audit_err.ax`. The snapshot copies of both tests and of `interp.ax`, `executor.ax`, `thread.ax` are byte-identical
  (`cmp`) to the main tree. Grep for `WorkerData {` literals over `tests/`, `std/`, `compiler/`: only these two sites (the other
  hits are git-ignored generated bundles that embed `std/async/executor.ax`, all PASS in round 0).
- `taskctl.py changes T536b`: no REFUSED line; 15 stage entries (the 3 std/compiler files, 8 abort_worker_panic tests incl. my 3,
  the 2 ui tests, both reports).
- Compiler unchanged: `sha256(build/axiomc2.exe)` = 0171e6b0326ecc73 (same as round 0).
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build -j 2 --no-cache --exclude-requires axiom0-internal ui/comptime
  std/async/abort_worker_panic`: **TOTAL 50 PASS 49 FAIL 0 SKIP 1**, WEAK-NATIVE 0. Both `qa_t575_*_err.ax` PASS; the 24 legs of the
  8 abort_worker_panic tests PASS. The one SKIP is `ui/comptime/static_err.ax`, excluded by the gate's standing
  `--exclude-requires axiom0-internal`; it is unrelated and was in the round-0 gate too.
- Round 0 results otherwise stand (compiler and std/interp sources unchanged since): 1358 PASS, archcheck clean, MEMGATE PASS,
  mutation proofs live.

### Findings
none.

### Files changed
- tests/std/async/abort_worker_panic/qa_raw_ctx_tag_near_miss_contained.ax
- tests/std/async/abort_worker_panic/qa_raw_ctx_exact_tag_exits_101.ax
- tests/std/async/abort_worker_panic/qa_slot_reuse_after_shutdown_contained.ax

VERDICT: PASS round=1
