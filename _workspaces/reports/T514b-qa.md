# T514b QA report

## Round 0

Gate for T514b (E13.3 `@global_allocator` dispatch of `heap_alloc` / `heap_realloc` / `heap_free`), run inside `build-snap-T514b`
(HEAD e984b0057b3d plus the 8 files of the change set). Scope: per-task gate (`taskgate`), `-j 2`.

### Change set and scope checks

- `taskctl.py changes T514b`: stages exactly `compiler/mir/builder.ax`, the 2 run tests, the 3 `std/global_alloc_dispatch`
  tests/oracle and the report. No `REFUSED` line. No edit of `std/`, `compiler/driver/pipeline.ax` (the lock), `tools/axtest.py`,
  CMake or `diag/codes.def`. No new diagnostic code. No `BOOTSTRAP-SHORTCUT`. Bundles are not listed (good).
- `compiler/mir/builder.ax` +550 lines, only additive (`mb_try_build_global_alloc_call` and helpers, one hook in
  `mb_build_control_or_call_expr`). Rewrite at MIR construction, so interp (oracle), native O0 and O1 see the same MIR; verifier
  sees the rewritten calls. Design choice is justified in the implementer's report (task asked for a justification).
- Read of the lowering: args evaluated once, left to right, into temps; `heap_free` guards non-null `p`; `heap_realloc` = alloc new,
  null result returns null with `p` untouched, otherwise copies `min(old, new)` and deallocs old; the registered allocator's own
  `alloc` / `dealloc` bodies are not rewritten (no self-recursion); no registration means no change.

### Build

`python tools/build_axiomc.py --out build` inside the snapshot (log `build-snap-T514b-qa-build.log`): OK.
`FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == c9fdfbde48da2f99...` (same hash the implementer reported),
`STAGE0-GUARD OK` on 6 programs. No warnings reported by the build.

### Gate command and result

```
python tools/taskgate.py --task T514b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 \
  --no-cache --extra run/global_allocator std/global_alloc_dispatch --json-out _workspaces/artifacts/taskgate-T514b.json
```

Exit 0, wall 9566 s (160 min, under the 240 min cap; `--no-cache` and a loaded machine).

| part | ids | results | PASS | FAIL | SKIP |
|---|---|---|---|---|---|
| own | 9 | 17 | 17 | 0 | 0 |
| affected | 544 | 1047 | 1045 | 0 | 2 |
| smoke | 36 | 59 | 59 | 0 | 0 |
| total (dedup) | 579 | 1101 | 1099 | 0 | 2 |

- Own: 4 run tests x (interp, native, native-O1) + freestanding run x3 + ui + zero_imports oracle = 17/17 PASS. This includes my 2 added tests.
- Affected-set derivation (rule `compiler/mir -> tests/mir, tests/conformance/p13/e13_1_unsafe_ffi_addr, run/unsafe, run/drop, verify/*, ...` plus
  selfhost groups): 544 ids, among them `selfhost/mir/*` (qa_mir_builder_and_drop, qa_mir_text_roundtrip, bundles_current),
  `selfhost/interp/*`, `selfhost/interp_opt/*`, `mir/*` (163 ids across groups), `run/unsafe` (128), `run/drop` (52). `UNMATCHED`: none. `UNRESOLVED`, `MAP-NOTE`,
  `DEFERRED`: none printed. Cache line: `CACHED 0 ... (reads disabled: --no-cache)`, no `CACHE-MISMATCH`.
- Smoke (seed 111811944): 36 ids, one per group, always-included `run/str/hello.ax` (Xin chào thế giới), `ui/typeck/type_unknown.ax`
  (compile-fail), `diff/002-arithmetic.ax` (interp vs native), 59/59 PASS.
- `archcheck: clean (exit 0) 270 files scanned, 0 violations`. Baseline OK, failing ids: none. `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`.
  Tool self-tests passed. 2 SKIPs are existing skips (not task tests).
- The 2 `UNKNOWN-ID` lines are only my `--extra` directory names (own ids were already listed by file); harmless.

### Native-evidence check (4a)

- Every task run test has an observable check on all three legs: `counting_box_vec_string` and `box_drop_before_dealloc` have exact `stdout:`
  (counts and order), `freestanding_box_vec` has `exit: 42`, the oracle test checks the PE import directory/IAT, KERNEL32 and
  `__ax_host_heap` strings and the process exit code 42 at O0 and -O1. No assert-only test.
- Mutation proof (snapshot only, restored afterwards):
  - `box_drop_before_dealloc.ax` expected stdout `drop 7\ndealloc 1` changed to `dealloc 1\ndrop 7`: `TOTAL 3 PASS 0 FAIL 3`
    (interp, native, native-O1 all FAIL, `stdout differs at byte 6`).
  - `freestanding_box_vec.ax` `// exit: 42` -> `43`: 3 FAIL (`exit code 42, expected 43`) on interp, native, native-O1.
  - Both files diffed identical to the main tree after restore.
- The implementer's own live proof (before the change the freestanding program fails `AX_LINK_UNDEFINED_SYMBOL __ax_host_heap_free`, counters 0) is consistent.
- Output agreement without `stdout:`: not applicable, all task tests have exact stdout or exit code.

### Hosted byte-identity (acceptance "hosted without @global_allocator unchanged")

Independent check: HEAD compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_738f56c734ddc2e2.exe`) vs the T514b compiler,
`build` at O0 and -O1 of `tests/run/drop/001.ax`, `tests/run/basic/001-return.ax`, `tests/run/str/hello.ax`: all 6 executables byte-identical (`cmp`).

### Boundary cross-check (step 5): tests I added (main tree and snapshot)

- `tests/run/global_allocator/qa_realloc_failure_and_shrink.ax`: shrinking `heap_realloc` copies the first `new` bytes and deallocs old once;
  an allocator returning null makes `heap_realloc` return null, leaves `p` readable and calls no `dealloc`; `heap_realloc(null, 0, 16, 1)` is a plain
  allocation (no dealloc). Exact stdout, interp + native + native-O1: PASS.
- `tests/run/global_allocator/qa_allocator_over_host_heap.ax`: an allocator layered on the host `heap_alloc` / `heap_free` does not recurse (its own bodies keep
  the intrinsics) and user requests still reach its counters (`a=2 d=2`, value read back after realloc). Exact stdout, 3 modes: PASS.
- Exploratory (not committed): `box_new(5u64)` with a counting global allocator: `--interp` shows `alloc=1 dealloc=0` (heap_alloc dispatched, no Drop
  of the bare `Box`), the native build produces an exe that fails to load with `Box.dll` missing. See "Drop follow-up" below.

### Acceptance criteria

| criterion | result |
|---|---|
| `tests/run/global_allocator/` counting allocator; Box, Vec growth, String push through it; alloc/dealloc counts match; interp, native, native-O1 | met (a=1/d=1, vec 4/4, string 6/6, realloc, free, null free not forwarded) |
| `tests/std/global_alloc_dispatch/` freestanding `@entry` with `StaticBumpAllocator` as `@global_allocator`, `Box` + `Vec.push`, exit 42, empty import directory, interp + native | met, with the Box built as a typed `Box<u64>` over `heap_alloc` rather than `box_new` (see below) |
| `Box<T: Drop>` runs `Drop` exactly once before the allocator's `dealloc`, interp and native | met for the real `Box<T>` type (`drop 7` then `dealloc 1`, drops=1 deallocs=1); not through `box_new` (std bug, below) |
| UI: freestanding `Box.new` without `@global_allocator` -> `AX_DRIVER_PROFILE_FORBIDDEN_CAP` | met (test passes; uses `Box<i32>` built from `heap_alloc` because `box_new<i32>(..)` adds a second std `AX_TYPE_MISMATCH`) |
| every native test checks an observable result; report with exact `## Files changed` | met |

### Drop follow-up judgment (`box_new<T>` returns a bare `Box`)

Verified: `std/alloc/box.ax:33` is `pub fn box_new<T>(val: T) -> Box`. The result carries no `T`, so no drop glue for `T` is attached (interp skips `Drop`,
native links an unresolved `Box.dll!drop`). This is a std defect that exists independently of the dispatch; the task's Out-of-scope section forbids
`std/` edits and the task's own paths do not include `std`. The task text asked to "probe and, if true, fix"; the root cause was found and the fix cannot be made
inside the allowed paths. I judge it outside this task's criteria for the verdict: the dispatch is demonstrated correct for `box_new`'s `heap_alloc` (exploratory run above) and
the Drop-ordering criterion is demonstrated on the real `Box<T>` type that std's `Drop for Box<T>` serves. The implementer was right not to edit std. It does leave
acceptance wording "Box.new" unexercised through `box_new`; that gap must be closed by the std fix task, which should also switch the tests to `box_new`.

### Pre-existing / flaky ids (reported, not caused by this task)

- `std/async/reactor/iocp_completion_wakeup.ax` and `std/async/reactor/qa_reactor_timer_edge_cases.ax`: the implementer saw both fail in 3 modes with the T514b compiler and with the HEAD compiler,
  not in the baseline. They are not in the gate's selected sets (taskgate did not select them). Rerun alone in the snapshot with the T514b compiler (`axtest -j 1 --no-cache`): 6/6 PASS
  (interp, native, native-O1 for both). They pass alone and failed under load; consistent with the earlier triage (std/async ids flaky under load). Not a regression
  of T514b. Per rules a timing-dependent test is broken on its own and must not be baselined as flaky: follow-up below.

### Findings

None blocking.

### Follow-ups (for the architect)

1. stdlib task: fix `std/alloc/box.ax` (`box_new<T>(val: T) -> Box<T>`, `box_into_raw` / `box_from_raw` / `box_as_ptr` / `box_as_mut_ptr` use bare `Box` too) so `T`'s drop glue is attached
   in interp and native; add a regression test with a Drop `T` through `box_new` (counting `@global_allocator`: `Drop` before `dealloc`, native exit/stdout), and switch
   `freestanding_box_vec.ax` / the UI test to `box_new`.
2. QA/stdlib task: make the two `std/async/reactor` tests deterministic under load (`iocp_completion_wakeup.ax`, `qa_reactor_timer_edge_cases.ax`), or mark `nocache:`/widen timing margins
   after finding the timing dependency; do not baseline.
3. Note for the architect: only the first `@global_allocator` static and a non-generic `impl GlobalAlloc` are dispatched; a generic impl or `Allocator`-only registration silently keeps the host heap
   (typeck rejects invalid registrations). If hosted programs with a generic allocator are expected, file a task.

### Files changed

- tests/run/global_allocator/qa_realloc_failure_and_shrink.ax
- tests/run/global_allocator/qa_allocator_over_host_heap.ax

Processes: all axtest/axiomc processes I started have exited. Temporary scratch dir removed.

VERDICT: PASS round=0
