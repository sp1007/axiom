# T651s report

## Summary
The compiler/interp affected set is green on Linux. The 14 ids the T799w gate found failing
outside the baseline were reproduced exactly (candidate groups in the snapshot: TOTAL 310
PASS 102 FAIL 14 SKIP 194), classified below, and fixed without admitting any baseline entry
and without shrinking the affected derivation. After the change the same groups run
TOTAL 313 PASS 117 FAIL 0 SKIP 196 (the +3 is the new comptime probe), and the simulated
gate for change set `compiler/interp/value.ax` exits 0 in the snapshot
(axtest TOTAL 1205 PASS 863 FAIL 0 SKIP 342, BASELINE OK, archcheck clean, memgate PASS).

## Classification of the 14 ids
(a) windows-only, reason + lifting task in `tests/windows-only.list` (2 ids):
- `selfhost/interp/qa_interp_all.ax [native]` (a) bundle links kernel32 via `@link`,
  unsupported on x86_64-linux yet (T659); interp leg still runs. Same entry shape as the
  five selfhost bundles T651r covered.
- `selfhost/interp/qa_interp_all.ax [native-O1]` (a) same.

(c) real Linux tool/test defect, fixed here (12 ids):

Async-io interp legs (9 ids) — not an IOCP gap. Every one writes its fixture under
`build/<name>.bin` relative to the repository root, and axtest runs tests with cwd=root.
A Windows gate tree always has `build/` (the compiler lives there); a Linux snapshot does
not, so create/open failed (`ERR create`, exit 1) before any async behaviour ran. With
`build/` present the same tests pass unchanged, interp oracle included. Fix in
`tools/axtest.py`: the runner creates `<root>/build` (git-ignored scratch) before running
tests, on every host; regression test `test_build_scratch_dir_is_created` in
`tools/tests/axtest/test_axtest.py`.
- `conformance/p11/e11_6_async_io/direct_race_in_task.ax [interp]` (c)
- `conformance/p11/e11_6_async_io/file_pipeline_tasks.ax [interp]` (c)
- `conformance/p11/e11_6_async_io/qa_file_sparse_short_read.ax [interp]` (c)
- `conformance/p11/e11_6_async_io/timeout_adapter_io.ax [interp]` (c)
- `conformance/p11/e11_6_async_io/timeout_reads_buffer_safety.ax [interp]` (c)
- `std/async/io/async_file_overlapped.ax [interp]` (c)
- `std/async/io/qa_file_edges.ax [interp]` (c)
- `std/async/reactor/iocp_completion_wakeup.ax [interp]` (c)
- `std/async/reactor/qa_reactor_timer_edge_cases.ax [interp]` (c)

Perf/memory synthetic gates (3 ids) — fallout of T651r's platform dimension, which these
checks predated. They mutate the shared caps/baseline numbers and expect memgate to react,
but on Linux memgate reads `platforms.linux-x86_64` (caps override; baseline override for
b1–b4; a missing b5/b6 entry is a first recording, never a raise), so the mutations were
invisible and the probes passed vacuously. The checks now mirror their synthetic values
into every platform section, so the same cap/ratchet cases decide on Linux exactly as on
Windows. No cap or baseline number in the shipped JSON changed.
- `perf/memory/b6_gate/b6_gate.test` (c) low-cap and lowered-baseline cases mirrored.
- `perf/memory/b6_qa_gate/b6_qa_gate.test` (c) B5/B6 seeded into platform workloads so
  update-baseline refusal, cap boundary and missing-entry cases decide on every host.
- `perf/memory/m2_caps/m2_caps.test` (c) at-cap / 0.1 MB-over values mirrored.

(b) none: no id could simply gain `--target x86_64-windows`; the async ids run on Linux
once their scratch directory exists, which is stronger than cross-targeting them.

## Comptime probe pinned
`tests/run/comptime/qa_const_str_comptime_fn_arena.ax` pins the T799w adversarial probe:
`const GREETING: Str = pick(6u32)` (comptime fn, loop + branch returning a literal), const
`[2]Entry` and `[2]Str` built by comptime fns, eight churn const evaluations interleaved,
then a second `pick(6u32)` const. Exact stdout and exit 42 in interp, native and native-O1
(TOTAL 3 PASS 3), so a `str_bytes` view into a destroyed eval arena would fail loudly.

## Files changed
- tools/axtest.py
- tools/tests/axtest/test_axtest.py
- tests/windows-only.list
- tests/perf/memory/b6_gate/check_b6_gate.py
- tests/perf/memory/b6_qa_gate/check_b6_qa.py
- tests/perf/memory/m2_caps/check_m2_caps.py
- tests/run/comptime/qa_const_str_comptime_fn_arena.ax

## Tests
All in the snapshot `build-snap-T651s` (HEAD 63000e2e + this change set) with
`--compiler ~/workspace/axiom/build/axiomc2` unless noted; `build/` was deleted from the
snapshot before the group run and the gate, proving the runner creates it.
- Before: candidate groups (e11_6_async_io, std/async, the 3 perf ids, qa_interp_all)
  TOTAL 310 PASS 102 FAIL 14 SKIP 194 — exactly the T799w ids.
- After: same groups + the new probe TOTAL 313 PASS 117 FAIL 0 SKIP 196, `--no-cache`.
- Simulated gate: `python3 tools/taskgate.py --task T651s --changed @/tmp/t651s-changed.txt
  -j 2 --compiler ~/workspace/axiom/build/axiomc2` with change set `compiler/interp/value.ax`
  -> exit 0; axtest TOTAL 1205 PASS 863 FAIL 0 SKIP 342, BASELINE OK, archcheck clean
  (296 files, 0 violations), smoke-check OK, memgate PASS (linux-x86_64, M2).
- Smoke: `python3 tools/axtest.py --smoke -j 2` TOTAL 59 PASS 54 FAIL 0 SKIP 5.
- axtest self-tests: `tools/tests/axtest/run_selftests.py` 178 tests, 0 failures
  (includes the new scratch-dir regression).
- `harness_check.py` exit 0 (HARNESS OK), `reqcov.py --strict` exit 0 (COVERAGE OK).
- `_workspaces/baseline-failures.txt` untouched; no baseline entry admitted or widened.

## Spec deviations
none. Windows behaviour: the runner creating an already-existing `build/` is a no-op
there, the perf checks mirror values into platform sections Windows memgate does not read,
and the windows-only entries apply only off Windows; to be proven by both CI jobs after
push.

## Follow-ups
- T659 (`@link`/DT_NEEDED on ELF) lifts the two qa_interp_all native entries, as with the
  five selfhost bundles from T651r.
- Native async legs remain windows-only under the older T651j threads reason even though
  T651j is done; re-checking that whole block is a separate sweep, not this task.

STATUS: COMPLETE round=0
