# T799p QA

## Round 0

All builds and tests in `build-snap-T799p` (HEAD a64bc7c4 + change). OLD = `build-snap-fullrun-17/build/axiomc2.exe`
(HEAD without the change, read only).

### Checks
- Seeded `build_axiomc.py --stage 3` (old `build/` removed first): `FIXED-POINT (O1) OK` d02a8aea21fb3804, `STAGE0-GUARD OK` (7).
- `--stage 3 --force` with an empty `--cache-dir` (no seed): `FIXED-POINT (O1) OK`, same sha256 d02a8aea21fb3804.
- `taskgate --task T799p -j 2`: exit 0, 229 ids, `TOTAL 326 PASS 326 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK, archcheck clean,
  WEAK-NATIVE 0 in own tests. Affected set = map compiler/own, test cache-inputs, bundles embedding `compiler.own.unsafe`,
  `tests/perf/typeck_scaling`; smoke seed 1632205079.
- `MEMGATE PASS` (M2): hello O0/O1 rss 10.7/10.9 MB, json_fmt 38.0, intrinsic_ops 57.9, gen_large 52.0. The author's
  13.8 MB hello failure did not appear.
- Scaling test fails without the change and passes with it: statics ratio OLD 19.42 (FAIL), new 4.73 (limit 8).
- T799l program (`--time-passes`), typeck+own with / without the `static`: new 2.49 / 2.26 s (10 %, unsafe 0.050 / 0.044 s);
  OLD 19.83 / 2.11 s.
- `check`, `check --safety-profile safe`, `inspect --emit=mir`: OLD vs new on the QA tests, `tests/ui/static_mut_lookup`,
  `tests/ui/static_items`, `tests/ui/generators`: 102 comparisons, 0 differences (exit code and output).
- `--low-memory` build of the 80-static program: OLD and new exe byte-identical, exit 42; `check --low-memory` of the
  two-module duplicate-name project: identical output.
- Native evidence: with `exit: 43` the run test fails in interp, native and native-O1 (got 42); restored.
- Code reading: the index keeps the first item per symbol and per name, symbol before name, as the walk; symbol and name
  keys cannot collide (bit 32); items with id 0 are never searched. It is built and freed inside each `unsafe_check`,
  `gen_check_file` and `gen_collect_live_state_types` call (no early return between), so nothing survives to another
  unit or session; no item is added to the list while a checker lives. No pointer cast from a first field of the changed
  structs. The frozen axiom0 compiled the code (stage 1 of both builds).
- `taskctl changes T799p`: no REFUSED line before the QA tests were added (they are listed below).

### Notes (not failures)
- `gen_checker_init` now walks all items once per call, also without a `static`. `gen_collect_live_state_types` calls it
  once per auto-trait question on a generator type. Before, every lookup of a non-local path walked all items, so this is
  not worse in the normal case.
- The unindexed branch of `conc_find_static_item` is not reachable (the only constructor sets `item_index`).
- The Linux cross build time (406 s) was not re-measured by QA; the "before" values come from earlier reports.
- Follow-up of the report (ELF `obj_final` 60 s for 4000 functions) deserves a board task; QA did not measure it.

## Files changed
- tests/perf/typeck_scaling/qa_static_index_dup_ui/axiom.toml
- tests/perf/typeck_scaling/qa_static_index_dup_ui/src/a.ax
- tests/perf/typeck_scaling/qa_static_index_dup_ui/src/b.ax
- tests/perf/typeck_scaling/qa_static_index_dup_ui/src/main.ax
- tests/perf/typeck_scaling/qa_static_index_gen_ui.ax
- tests/perf/typeck_scaling/qa_static_index_many_run.ax
- _workspaces/reports/T799p-qa.md

VERDICT: PASS round=0
