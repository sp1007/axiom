# T799c — QA

## Round 0

Snapshot `build-snap-T799c` (HEAD 73b10203): `tools/axtest.py`, `tools/axtest_cache.py`,
`tools/tests/axtest/test_cache_limit.py` identical to the main tree (cmp). Compiler: a copy of
`build-snap-T798/build/axiomc2.exe` (that snapshot changes no compiler or std source against HEAD; no build,
memory was short). Nothing was written to the shared cache; it was only read (sizes of 18 shards).

### Findings

MUST FIX 1 — `clear` and `prune` delete user files when `--cache-dir` is not a cache (data loss).
`command()` in `tools/axtest_cache.py` runs `shutil.rmtree` on `<dir>/entries` and `<dir>/deps-index` for any
`<dir>`, without checking that it is a cache; errors are ignored and the exit code is 0. `prune` / `_prune_unit`
removes any file below `<dir>/entries` when over the limit (all files, not only `*.json`).
- `<d>/entries/chapter1.txt`, `<d>/deps-index/a.txt`, `clear --cache-dir <d>`: both folders deleted.
- `<d>/entries/notes.txt`, `clear --cache-dir .` from `<d>`: deleted.
- `<d>/entries/photos/2024/holiday.jpg` (2 MB), `prune --cache-dir <d> --cache-max-mb 1`: the file is deleted,
  and the output says `0 entries`.
- `--cache-dir ""` (an unset shell variable) falls back to the shared default cache, so `clear` would empty the
  cache all agents use (checked: resolution only, not executed).
Expected: only cache content is deleted. Suggested fix: delete only paths of the cache layout
(`entries/<2 hex>/<64 hex>/<64 hex>.json` and `.tmp-*`, `deps-index/<2 hex>/<64 hex>.json`), then remove the
directories that became empty; apply the same name filter in `_prune_unit`; reject an empty `--cache-dir`;
add regression tests for the cases above.
Junctions are safe: a junction inside `entries` or `entries` being a junction leaves the outside files. A
`--cache-dir` that is a junction clears the target's entries (acceptable, it is the named cache).

### Checks passed
- Diff: key, lookup and store code unchanged; `axtest.py` changes one call.
- Old (HEAD) and new module on one directory, concurrent store, lookup, old `prune`, new `maintain` (25 s,
  limit 128 KiB): 13775 hits, 0 wrong, 0 exceptions, 1614 stores, none failed; after an input change 0 hits.
- Damaged `gc.json` (empty, truncated, huge integer, floats): no exception. `gc.json` / `gc.lock` read-only or a
  directory: returns in under 1 s. A killed lock owner frees the lock; a second run skips.
- Missing cache directory: the commands create no content.
- Size bound (the real `maintain()` over an in-memory tree, 3 KB entries, 1 GiB): 0.90-0.93 of the limit with
  1, 50 or 1000 entries stored per run; time bound always hit: 40 units per run 0.95, 12 units 1.27, 1 unit
  with 1000 stored 6.5 (not reachable in practice: that run has 101 s). 0 stored: no growth, no maintenance.
  Shared cache sample: largest entry 4127 bytes, largest unit 184 KB of a 256 KB share.
- Central measurement (one test `diff/001-return.ax`, `--no-cache`, private cache, 300 000 entries of 3000
  bytes on C:): old runner empty 8.6 / 8.9 s, old 300k 132.7 / 105.1 s; new 300k 11.6 / 7.9 / 9.0 / 8.2 s
  (new empty 121 cold first run / 20.6 s, noisy machine). 300k over a 512 MiB limit: 4.8 s. Acceptance met.
- Own sample (50 ids, seed 31337, run/ui/diff/golden/lex/parse, 113 results), private cache per runner, two
  runs each: per (id, mode, state, cached) identical; 0 then 88 cached on both. The one FAIL
  (`ui/comptime/static_err.ax`, expects an axiom0-only diagnostic) is the same with both runners.
- Liveness: reversing the deletion order in the snapshot makes `test_longest_unused_goes_first` FAIL; restored.
- Task gate (`taskgate.py --task T799c ... -j 2 --cache-dir <private>`): exit 0, `TOTAL 86 PASS 86 FAIL 0`,
  affected 29 (cache-inputs naming the two tools), smoke 38 (seed 3283610442), self-tests axtest 162,
  gatecheck 39, hostenv 29, memsched 46, taskgate 54, all 0 failures (the axtest self-tests include the
  runner self-test entry points and both `test_cache_limit*` files), archcheck 0 violations, BASELINE OK,
  WEAK-NATIVE 0. memgate not needed. `run_selftests.py` alone: 160 tests OK (before the 2 QA tests).

### Follow-ups (not must-fix)
1. A deeply nested `gc.json` raises `RecursionError` in `maintain`; the runner swallows it, so maintenance stays
   off until the file is removed. Very unlikely damage; `read_json` could catch it.
2. An entry larger than 0.8 x the unit share (about 205 KB at 1 GiB) is deleted right after it is stored when
   its unit is over share. Real entries are about 4 KB.
3. A lookup that meets an entry deleted by another run counts it as `CACHE-CORRUPT-DELETED` (miss only; the old
   prune could do the same).
4. `clear` reports exit 0 when a deletion failed; `prune --cache-max-mb 0` is treated as 1 MiB but prints 0.
5. Old runners in other snapshots keep walking the whole cache until they are updated.

### Tests added
`test_cache_limit_qa.py`: lookups while entries are being removed never give a wrong hit (and none after an
input change); the lock of a killed process is free. Both PASS.

## Files changed
- tools/tests/axtest/test_cache_limit_qa.py

(Round 0 verdict was FAIL; superseded by round 1.)

## Round 1

### Not done: live attack on the deletion code
The Claude Code auto mode permission check refused my attack script ("Destructive or Unwanted Actions"). The
script would have created fixtures (near-miss names, junctions, a long path, a project folder holding a cache) in
`scratchpad/t799cqa/r1` and run `clear`, `prune` and `maintain` on them. Nothing of it ran and I did not try
another route. Items (1) to (3) of the request therefore rest on code reading, a string-only check of the path
filter, and the implementer's regression tests, not on an independent live attack. Whether that is enough for a
command that deletes files is the owner's / orchestrator's call before accept.

### Checks done
- Round 0 must-fix: fixed. My three repro cases are in `SafetyTests` (refused with exit 2, tree unchanged;
  foreign files kept by maintain, `prune` and `clear`; empty and blank `--cache-dir` exit 2 for the three
  commands and `axtest.py`). Follow-ups 1-4 have code and, for 1, 2, 3 and 4 (failed deletion, prune 0), tests.
- Code reading: the only removals are `_delete_owned` (one `os.remove` / `os.rmdir`, never recursive) and
  `atomic_write_json` unlinking its own temp file. `_owned` requires the layout, the right type and no link or
  reparse point in any part below the cache directory. A failing `lstat` (very long path) deletes nothing.
- String check of `_layout` (no file access): 8 cache paths accepted, 28 near misses rejected (upper case,
  trailing dot or space, wrong length or prefix, extra level, other top names, `..`).
- `os.path.relpath` strips a trailing dot or space of the last part (and a trailing dot of an inner part) on
  Windows; the following `os.remove` of the original string is normalised the same way, so check and delete name
  the same file (reasoned, not run).
- Keys, store and hit rules: the only change in `lookup` is a plain miss for an entry that vanished.
- Newest entry kept: a unit can exceed its share by that one entry; with entries of about 4 KB under a 256 KB
  share the total bound of round 0 is unchanged (reasoned; the round 0 simulation predates this change).
- Self-tests run by me in the snapshot: 170 tests, 0 failures, 0 errors.
- Gate evidence taken over: `scratchpad/T799c/taskgate.log` (11:31, after the last source copy 11:14), exit 0,
  86 / 86, self-tests axtest 170, gatecheck 39, hostenv 29, memsched 46, taskgate 54, archcheck 0, BASELINE OK,
  WEAK-NATIVE 0; fresh private cache (stored 53, 0 cached), so a new cache directory works. The four changed
  files are identical in the snapshot and the main tree (cmp).

### Follow-ups (from reading, not tested)
1. Check-then-delete race: a folder swapped for a junction between `_owned` and `os.remove` would be followed;
   only a file with an exact cache name at the target could be removed.
2. The runner given a foreign `--cache-dir` writes `gc.json` there and would replace a file of that name (as it
   already does for `probe.json` and `durations.json`).

## Files changed
- tools/tests/axtest/test_cache_limit_qa.py

VERDICT: PASS round=1
