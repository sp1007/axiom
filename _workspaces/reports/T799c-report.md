# T799c — report

## Cause
- `axtest.py` called `ResultCache.prune` after every run that stored at least one result. It walked `entries/`
  (`os.walk` + one `os.stat` per file). A run that stored nothing (all hits) did no walk.
- One directory per prekey: the walk reads one directory per entry. `D:` is an HDD.
- Shared cache, sampled read-only: 3 of 256 shards held 598-647 files and 1.8-1.9 MB each, so about 160 000
  entries and 490 MB. That is under the 1 GiB limit: the walk ran after every storing run and removed nothing.
- Not the cause (measured below): start-up, lookup, store, `durations.json`, `peaks.json`, deps-index.

## Change
- `entries/` keeps its layout (old runners in other snapshots share it, both ways).
- Units = first 3 hex digits of the prekey (4096 units at 1 GiB, 256 from 16 MiB, one below); each unit may hold
  `limit / units`. A run that stored `n` entries visits the next units until it looked at `8 n` entries (plus what
  earlier runs still owe) or `1 s + 0.1 s * n` passed; a started unit is finished. A unit over its share is cut to
  80 %, oldest mtime first (a hit renews mtime). Empty prekey directories and `.tmp-*` older than 1 h are removed.
- `gc.json` holds only the next unit and the entries still owed; a missing or damaged one means a random start.
  `gc.lock` is an OS lock (`msvcrt` / `fcntl`), released when a run is killed; a second run skips maintenance.
- No recorded total: the limit follows from the per-unit share, so there is no index that can go stale.
- Entries of compilers that no longer exist are never hit, so they age out first; no file is read to find them.
- Lookup, store, keys and hit rules are unchanged.
- New command: `python tools/axtest_cache.py size|prune|clear [--cache-dir DIR] [--cache-max-mb MB]`
  (`size` and `prune` walk everything; `clear` removes `entries/`, `deps-index/`, `gc.json`).

## Measurements
Synthetic cache: 300 000 entries of 3000 bytes, on `C:` (SSD, scratchpad), machine shared with other agents.

Components (`measure.py`, `m2.py` in the scratchpad), seconds:

| step | empty | 300 000 |
|---|---|---|
| load durations + peaks | 0.019 | 0.009 |
| save durations + peaks | 0.071 | 0.065 |
| deps-index load | 0.000 | 0.000 |
| `Cache()` (git, hashes) | 0.207 | 0.147 |
| 50 lookups (miss) | 0.004 | 0.004 |
| 50 stores | 0.928 | 0.563 |
| old `prune`, 1st / 2nd | 0.013 / 0.012 | 86.8 / 64.7 |
| new maintenance, stored 1 / 50 / 500 | 0.013 / 0.036 / 0.030 | 0.018 / 0.078 / 0.71 |
| new, 300 000 over a 512 MiB limit, stored 1 / 50 / 500 | - | 0.036 / 0.16 / 1.59 |

One test (`diff/001-return.ax`) through the runner, wall seconds:

| run | old, empty | old, 300k | new, empty | new, 300k |
|---|---|---|---|---|
| store | 4.79 | 68.67 | 5.78 | 5.61 |
| hit | 5.13 / 4.50 | 4.66 / 4.53 | 7.00 / 4.26 | 7.31 / 4.52 |
| `--no-cache` (stores) | 7.39 | 66.13 | 4.82 | 6.93 |

Acceptance "< 3 s more than empty": met (differences are within the noise of this machine).

Limit of the measurement: these are warm numbers on an SSD. On the HDD a cold directory read costs about
10-50 ms (estimate, not measured in isolation; reading 150 cold entry files plus their listing took 27-47 s).
The first unit of a cold visit is then about 1-4 s.

## Same hits and misses
50 ids sampled (seed 799) from run/ui/diff/std/golden/lex/parse, 99 results, private cache per version, two runs
each, old (HEAD) and new runner: both `MISS 33 UNCACHEABLE 17 STORED 33`, then `HITS 33 CACHED 67`; the
per-id/mode (state, cached) lists are identical. Compiler: a copy of `build-snap-T798/build/axiomc2.exe`
(commit memory was too low for a build).

## Tests
- New `tools/tests/axtest/test_cache_limit.py` (13 tests): limit over many runs, work per run bounded, damaged
  state, second run while locked, three processes at once, killed during prune, left-overs, commands, taking over
  an existing cache directory with the real runner.
- In `build-snap-T799c`:
  - `python tools/tests/axtest/run_selftests.py` -> `SELFTEST 160 tests, 0 failures, 0 errors`
  - `python tools/axtest.py --compiler build/axiomc2.exe --cache-dir <private> -j 2 -v driver/dep_file` ->
    `TOTAL 17 PASS 17 FAIL 0` (includes `cache_g2` and the seven `qa_cache_e2e_*`)
  - `python tools/archcheck.py` -> 0 violations
- The task gate (`taskgate.py`) was not run: it is QA's step.

## Behaviour to know
- The limit is enforced per unit when the unit is visited, so between visits the total can pass it. With 8 entries
  looked at per entry stored the overshoot stays small; on a disk so slow that the time bound ends the visit first,
  it is larger (bounded while at least one entry is looked at per entry stored).
- A cache that is already over the limit shrinks over the following storing runs; `prune` does it at once.
- Old runners (other snapshots) still walk the whole cache after their own stores until they are updated.
- The runner files are part of the key: after this change the new runner starts with misses (as for any runner
  change).

## Proposed skill line (axiom-testing, at the result cache)
"`python tools/axtest_cache.py size|prune|clear` shows, prunes or empties the result cache."

## Files changed
- tools/axtest_cache.py
- tools/axtest.py
- tools/tests/axtest/test_cache_limit.py
- tools/tests/axtest/test_cache_limit_qa.py

## Round 1

Fix of QA must-fix 1 (`clear` / `prune` deleted user files) and of follow-ups 1-4.
Changes to the statements above: `clear` no longer removes whole folders; an empty prekey directory and old `.tmp-*`
are removed only when they match the layout.

- Every deletion in `tools/axtest_cache.py` (prune, maintenance, clear, left-over temp files, lookup's removal of a
  damaged entry, `delete_record`, probe clean-up) goes through `_delete_owned`: exact layout (hex shard, hex key
  folder, `<64 hex>.json` or `.tmp-<pid>-<32 hex>`), no link or junction in any part below the cache directory, a
  directory only when empty. No recursive delete is left. The one other removal is `atomic_write_json` unlinking the
  temp file it created itself.
- Foreign files are neither counted, removed nor followed. `clear` names them in one line (first five, then a count).
- `clear` / `prune` exit 2 on a directory without `probe.json`, `gc.json` or an entry folder (also a missing one).
- An empty or blank `--cache-dir` is an error (exit 2) for the three commands and for `axtest.py`.
- A `gc.json` that cannot be read for any reason counts as missing and is replaced.
- `clear` exits 1 when a deletion fails; `prune --cache-max-mb 0` removes every entry; a negative value is an error.
- A lookup that meets an entry removed meanwhile is a plain miss. Keys, store and hit rules are unchanged.
- The newest entry of a unit stays whatever its size (limit above 0). A unit can therefore exceed its share by
  one entry; with entries of about 4 KB and a share of 256 KB this does not occur in practice.
- Read-only check of the shared cache (shards `00`, `9e`; deps-index `00`, `a7`): 2544 paths, 0 foreign.
- New regression tests (`SafetyTests` in `test_cache_limit.py`, 8 tests): QA's cases, junctions, empty argument,
  unreadable state, failed deletion, entry removed during lookup, large new entry.

In `build-snap-T799c` (files identical to the main tree), private cache directory:
- `python tools/tests/axtest/run_selftests.py` -> 170 tests, 0 failures, 0 errors
- `python tools/axtest.py --compiler build/axiomc2.exe --cache-dir <private> --no-cache -j 2 driver/dep_file` -> 17 / 17
- `python tools/taskgate.py --task T799c --compiler build/axiomc2.exe --build-dir build --exclude-requires
  axiom0-internal -j 2 --cache-dir <private>` -> exit 0, `TOTAL 86 PASS 86 FAIL 0`, BASELINE OK

Not changed (outside the task's paths): `tools/taskgate.py --cache-dir ""` still means the default cache; it does
not delete anything there beyond the runner's own maintenance.

STATUS: COMPLETE round=1
