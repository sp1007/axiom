# T799p report

## Summary
The static items of a file are now indexed once, so a `static` no longer makes the ownership checks walk all items for
every path.

- `compiler/own/unsafe.ax`: `conc_static_index_add` fills a `PtrItemMap` with the first static item of every symbol and
  of every name (name keys above the symbol keys). `conc_find_static_item` looks up by symbol if the path has one, else
  by name, as the walk did. `static_count` is gone (the empty map replaces it). The unindexed path (`item_index` false)
  still walks.
- `gen_find_static_item` (generator checker) uses the same index, built in `gen_checker_init` and freed at the end of
  `gen_check_file` and `gen_collect_live_state_types`.
- Cause of the slow `typeck` stage too: the pipeline calls `session_unsafe_check` inside that stage and again in `own`,
  so both paid for the walk. No file outside the task paths needed a change.

## Files changed
- compiler/own/unsafe.ax
- tests/perf/typeck_scaling/typeck_scaling.py
- tests/perf/typeck_scaling/typeck_scaling.test
- _workspaces/reports/T799p-report.md

## Tests
All in `build-snap-T799p` (HEAD 48995a38 + this change).

- Seeded `--stage 3`: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK` (7 programs).
- `--stage 3 --force` with an empty `--cache-dir` (no seed): `FIXED-POINT (O1) OK`, same sha256 `b41cfcae4c103974...`.
- T799l program (4000 functions), with the `static` / without it: typeck 1.27 / 1.20 s, own 2.58 / 2.40 s
  (sum 7 % apart). Old compiler: typeck 11.5 / 1.5 s, own 14.8 / 3.0 s.
- New shape `statics` in `typeck_scaling` (1000 and 4000 functions, one static, limit 8, ratio of two compiles):
  new 4.35; old 17.86 (fails). `paths` 4.68, `impls` 6.40.
- `check` and `inspect --emit=mir` of the 194 `.ax` files under `tests/ui` and `tests/run` that declare a `static`,
  old compiler (HEAD) against new: 0 differences in exit code, stdout and stderr (64 of them are rejected programs).
- Linux cross build: before 972 s (T651f report) to 1175 s (T799l report, loaded); after **406 s** (measured while the
  task gate ran beside it). The old time was not measured again.
- Task gate: exit 0, 325/325, memgate PASS. The first run of it had 328/328 and a memgate FAIL: peak working set of the
  two hello builds 13.8 MB against a baseline of 11.5 MB. It repeated once by hand on `build/axiomc2.exe`, while a copy
  of the same bytes under another name gave 11.4 MB, and later runs of `build/axiomc2.exe` gave 11.4 MB too. Arenas and
  heap peak never moved. I take it for a property of a freshly written exe on this host, not of the change; the cause
  is not established.

## Spec deviations
none

## Follow-ups
- **The ELF output is slow for big programs** (not static related, not in this task's paths). `build -O1
  --time-passes` of the T799l program: `obj_final` is 60 s with `--target x86_64-linux` and 0.04 s for Windows; the time
  is the same with and without the `static`. This is very likely most of the 406 s of the Linux cross build against
  110-180 s for the same compiler for Windows. Proposed task: "E18.8 - ELF object/link step is superlinear".
- No other walk that starts with a `static` item showed up: with the fix, every stage of the T799l program takes the
  same time with and without it, for both targets.

STATUS: COMPLETE round=0
