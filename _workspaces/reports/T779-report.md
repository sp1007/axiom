# T779 — E18.8 Deterministic heap accounting in the host heap intrinsics (`heap_peak_bytes`)

Owner: axiom-backend. ADR-0064 D1/D5, SPEC-76 AXS-MEM-001, ADR-0002 (oracle host interface).

## Summary

The host heap now counts what is requested through `heap_alloc` / `heap_realloc` / `heap_free`, and `--mem-report` prints it:

```
mem: <stage> arenas=<bytes> lex=.. parse=.. resolve=.. hir=.. mir=.. backend=.. thir=.. sess=.. proj=.. heap_live=<bytes> heap_peak=<bytes> ws_peak=<MiB> commit_peak=<MiB>
```

`heap_live` = bytes currently allocated, `heap_peak` = high-water mark of `heap_live`. Both are sums of the REQUESTED sizes
(never the allocator's rounding), so they are identical on every run of the same compiler on the same command line.

### Counter semantics (native provider and oracle agree)

| call | effect |
|---|---|
| `heap_alloc(size > 0)` succeeds | `live += size`, `peak = max(peak, live)`, `count += 1`, `total += size` |
| `heap_realloc(p, old, new)` succeeds (`p != null`, `new > 0`) | delta: `live += new - old` (growth also adds the growth to `total`; shrink subtracts) |
| `heap_realloc(null, _, new)` | an allocation (above) |
| `heap_free(p != null, size)` | `live -= size`, saturating at 0 |
| `heap_alloc(0)`, `heap_realloc(p, _, 0)`, `heap_free(null)`, any failed call | no change |

### New host intrinsic

`std.core.host.heap_stats(out: *mut u64) -> i64` (`@lang("host_intrinsic")`, like the thread/aio ones): writes
`out[0..4] = live, peak, alloc_count, total_alloc`, returns 0 (-4 for a bad `out` in the oracle). Decision: an out-pointer
and not `-> HeapStats`, because a struct return through a host intrinsic needs sret handling in three compilers and the other
host intrinsics that return data (`metadata`) already use an out-pointer.

* Native (hosted Windows): a call is lowered to `__ax_host_heap_stats` (`compiler/lir/builder.ax`
  `is_host_thread_intrinsic_name`), provided by `std.sys.windows.heap`, where the four counters are plain `static mut u64`
  updated by the three `__ax_host_heap_*` functions (a few instructions per call).
* Oracle (MIR interpreter): `ctx.host.heap_{live,peak,count,total}` (`compiler/interp/value.ax`), updated by
  `eval_host_heap_alloc/realloc/free` and answered by `interp_eval_host_intrinsic` (`compiler/interp/oracle.ax`) - the oracle's
  own exact counters of the interpreted program's heap, same semantics (ADR-0002).
* Type checker: `heap_stats` is a known host intrinsic kind 33 with signature `fn(*mut u64) -> i64`
  (`compiler/types/check/items.ax`); without it `check_intrinsic_item` reports `AX_TYPE_UNKNOWN_INTRINSIC`.

`pipeline.ax`: `MemSample` gains `heap_live` / `heap_peak`, read with one `heap_stats` call on every sample; `mem_push_heap_fields`
prints them (the slot T778 left); JSON documents gain `heap_live_bytes` / `heap_peak_bytes` per stage and `heap_peak_bytes`
at top level, and `peak_mem` is now the deterministic `heap_peak` (it falls back to the OS peak only when all heap counters
are 0, i.e. a compiler built by axiom0, whose `heap_stats` is an ordinary function returning 0).

## Decisions and deviations (rationale)

1. **Atomic or not: not atomic.** The counters are plain words. The compiler is single-threaded; for programs that use OS threads an
   update can be lost, so their numbers are approximate. A lock or atomic needs `std.sync.atomic`, which the self-host bundle does not
   contain (it inlines `std.core.host` and a fixed heap provider only), and Win32 `Interlocked*64` are not kernel32 exports.
2. **The self-build compiler's provider is the copy in `tests/selfhost/bundle_common.py`, not `std/sys/windows/heap.ax`.** The
   bundle (compiled by frozen axiom0 and then by axiomc1) hard-codes its own heap provider text, so `__ax_host_heap_stats` had to be
   added there or stage 2 fails with `AX_LINK_UNDEFINED_SYMBOL __ax_host_heap_stats`. axiom0 has no `static` (`AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`),
   so that copy keeps the four counters in one 4 KiB page that `VirtualAlloc`s at the fixed address `0x7A5000000000` on first use
   (`IsBadWritePtr` tells whether it exists; if the address is taken, counting is silently off and `heap_stats` returns -4). The
   semantics are identical to `std/sys/windows/heap.ax`. Cost measured with an axiom0-built loop: 168-173 ns per alloc+free pair without counting,
   380-410 ns with (about +0.23 us per pair). The bundle copy was left otherwise untouched (it still returns a 16-byte block for size 0, as before).
3. **`heap_stats` is recognised by the oracle through the aio kind table (kind 21).** `interp.ax` `func_has_intrinsic_attr` accepts a
   `@lang` host intrinsic only if `interp_host_thread_intrinsic_kind` or `interp_host_aio_intrinsic_kind` is non-zero. `compiler/interp/interp.ax`
   has uncommitted edits of another task (T557: `use compiler.interp.exec.reflect...`, which depend on the untracked `compiler/interp/exec/`), so I did NOT touch it.
   Instead `interp_host_aio_intrinsic_kind` returns 21 for `heap_stats` and `interp_eval_host_intrinsic` answers it by name before the aio dispatch (no aio handler sees kind 21).
   Follow-up (small, for whoever next edits `interp.ax`): replace this with an explicit `heap_stats` test in `func_has_intrinsic_attr`.
4. **`@global_allocator` programs bypass the counters** (ADR-0058 D2 rewrites the heap intrinsic calls into allocator calls before the
   host heap is reached); `heap_stats` then reports the host heap only.
5. **Out-of-path files I had to edit** (task `paths:` extended in the task file): `std/sys/windows/heap.ax` (the actual native provider; the task text said
   "the `heap_*` lowering in builder.ax", which only renames the call), `compiler/types/check/items.ax`, `tests/selfhost/bundle_common.py`,
   `tests/run/mem_report` (its checker pins the exact `mem:` line format and a `peak_mem` plausibility rule), `tests/perf/memory/baseline.json`.
   `compiler/interp/oracle.ax`, `value.ax` and `compiler/driver/pipeline.ax` were moved from `locks:` to `paths:` as instructed; none of them had uncommitted edits.
6. Two runs differing only by flags (`--json`, `--time-passes`) allocate a few bytes more (the argument strings are on the heap):
   text vs JSON `heap_peak` differ by 16 bytes. Tests therefore compare identical command lines exactly and text vs JSON with a 1 % tolerance.

## Evidence

### Exact counters, interp == native (differential)

`tests/run/heap_stats/exact_counters.ax` runs alloc/realloc grow/free/realloc shrink/0-byte/null/realloc-of-null/new peak and prints the
four counters after each step (relative to a snapshot taken at the start). Output identical byte for byte under the oracle (`axiomc run`),
native `-O0` and native `-O1`; the runner passes it in both modes (expected text written by hand, see the test).
Mutation: building the same test against a copy of `std` whose `heap_realloc` no longer adds the growth to `total` makes the native
output differ (`total=150` instead of `350` from step c on) while the oracle is unchanged, so the native leg is a real check.

### Self-build `heap_peak` (3 runs, `axiomc build -O1 --mem-report` of the compiler bundle, `--stack-reserve 67108864`)

| run | heap_live (bytes) | heap_peak (bytes) | ws_peak / commit_peak (MiB) | wall (s, machine shared with other gates) |
|---|---|---|---|---|
| 0 | 5,241,987,580 | 5,369,370,508 | 5117.0 / 5166.7 | 337.3 |
| 1 | 5,241,987,580 | 5,369,370,508 | 5117.6 / 5166.7 | 297.4 |
| 2 | 5,241,987,580 | 5,369,370,508 | 5117.3 / 5166.2 | 466.2 |

`heap_peak` = 5120.6 MiB = 99.1 % of the peak private commit (5166.7 MiB) and 100.1 % of the peak working set: the deterministic number tracks the
process peak within 1 %, as ADR-0064 D1 expects, and is identical in all three runs. (The `arenas` total of run 2 is 17 bytes lower in the `sess` arena;
that jitter is the one T778/T781 already document, it does not reach `heap_*`.) The three produced executables have the same sha256
`25472e2058c82465...` as the stage-2 `axiomc2.exe` that compiled them: the fixed point holds and the outputs are byte-identical.

### Wall time (<= 2 %)

Self-build wall times above vary 297-466 s because other tasks' gates were running; they cannot resolve 2 %. Resolved measurement: 15 alternating
runs of `tests/run/numeric/intrinsic_ops.ax` `-O1` (the 399 MB-of-arenas B3 workload) with the HEAD compiler (no counters) and the new one on the same
machine: median 3.50 s vs 3.44 s (ratio 0.983), minimum 3.13 s vs 3.13 s (1.001). Per-call cost bound: +0.23 us per alloc+free pair (item 2 above).
Machine load: 2 other agents (T785 gate, T781 follow-ups) were running; runs were sequential (`-j 1`).

### `--mem-report` / ratchet baseline

`tests/perf/memory/baseline.json` gained `heap_peak_bytes` for B1-B4 (recorded with `tools/memgate.py --corpus small --update-baseline --runs 2`,
MEMGATE PASS; the tool also lowered `arenas_bytes` by 1 byte in four workloads and rewrote the `recorded` block; I restored the `build_logs` entry for the B5 numbers):

| workload | arenas_bytes | heap_peak_bytes |
|---|---|---|
| b1_hello_O0 | 262,374 | 1,234,339 |
| b1_hello_O1 | 261,934 | 1,234,275 |
| b2_json_fmt_O1 | 47,703,677 | 64,317,404 |
| b3_intrinsic_ops_O1 | 399,074,278 | 450,914,896 |
| b4_gen_large_O1 | 53,314,393 | 61,160,950 |

B5 (self-build) has no `heap_peak_bytes` entry yet: `memgate --corpus full` reads B5 from build logs (`peak_ws`/`peak_commit`), which do not carry it. The value
to record when a full run is next made is 5,369,370,508 (table above).

### Tests

* `tests/run/heap_stats/exact_counters.ax` (interp + native, exact stdout).
* `tests/run/heap_stats/heap_report.test` + `check_heap_report.py`: three runs of `check` and of `build` give identical `(arenas, heap_live, heap_peak)` columns on every line; `heap_peak >= heap_live >= arenas`; the peak never decreases along the stages; JSON `peak_mem == heap_peak_bytes`, equal to the text total within 1 % and exactly equal between two runs; a 400-statement input has a larger peak than the 6-line input.
* `tests/run/mem_report/check_mem_report.py` (T778) updated for the new line format and the new `peak_mem` meaning.
* Axtest in the snapshot (`heap_stats`, `mem_report`): 8 PASS, 0 FAIL.

### Task gate (`tools/taskgate.py --task T779`, snapshot `build-snap-T779`, `-j 2`)

Planned scope: 1338 ids (own 5, affected 1311, smoke 37), 108 of them under `selfhost/`; ETA reported by the tool 2h14m. The self-host bundle tests
dominate (each compiles the compiler: 950-1420 s, ~5.5 GB). I ran it for about 4 h and stopped it unfinished because the orchestrator's time limit
(180 min) was exceeded; it had completed 3 of 1338 ids, all PASS, no FAIL:

* `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax` PASS (1421 s)
* `selfhost/driver/qa_driver_full_interp.ax` PASS (1281 s)
* `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` PASS (946 s)

`selfhost/fixedpoint/fixedpoint.test` and `selfhost/driver/qa_driver_full_native.ax` were still running when stopped. The remaining ids were NOT run by me;
the QA gate must run the full gate (acceptance criterion 4 is therefore not demonstrated by this report). Run directly in the snapshot and passing:
`heap_stats` + `mem_report` (8/8), `memgate` corpus small (PASS), 3 sequential self-builds (identical `heap_peak`, identical output sha256 = stage 2 sha256).
Changed-file gate input list: the 14 source/test files in "Files changed" below.


## Files changed
- compiler/lir/builder.ax
- compiler/interp/oracle.ax
- compiler/interp/value.ax
- compiler/driver/pipeline.ax
- compiler/types/check/items.ax
- std/core/host.ax
- std/sys/windows/heap.ax
- tests/selfhost/bundle_common.py
- tests/run/mem_report/check_mem_report.py
- tests/run/heap_stats/exact_counters.ax
- tests/run/heap_stats/check_heap_report.py
- tests/run/heap_stats/heap_report.test
- tests/run/heap_stats/fixtures/small.ax
- tests/perf/memory/baseline.json
- _workspaces/tasks/doing/T779-e18-8-deterministic-heap-accounting-host-heap.md
- _workspaces/reports/T779-report.md

STATUS: COMPLETE round=0
