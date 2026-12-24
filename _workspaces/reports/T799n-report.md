# T799n report

## Summary

1. `resolve_seed_compiler` (`tools/bootstrap.py`) ranks the cached Stage-2 entries by manifest, file size and mtime
   only, then hashes them in that order until one matches. The order is unchanged: exact inputs (O1, O0), HEAD match
   (O1 first, then mtime, then path), newest (O1 first). No binary is returned without its hash check, a binary that
   failed it is not read again, and the HEAD hashes are not collected when nothing can be chosen.
   `_valid_cached_stage2_manifest` is replaced by `_cached_stage2_candidate`, which does not read the binary (no other
   user). The other cache paths need no change: `store_compiler_cache` reads only the binary being stored and the entry
   of the same key, the reuse checks look at fixed candidates, `tools/build_axiomc.py` only passes the directory on,
   and there is no eviction.
2. `tools/axtest.py --id-file` that selects no test (also after a FILTER, also with `--list`) now exits 2 with a message
   and runs nothing. Callers: `taskgate` starts axtest only with a non-empty id list; `ci_hosted` would now fail on an
   empty selection instead of passing with 0 tests, which is intended; `fullrun` only writes id files. A FILTER without
   `--id-file` behaves as before (`TOTAL 0`, exit 0).
3. `tools/taskgate.py` without `--compiler` tests `<root>/build/axiomc2[.exe]`, and exits 2 with a message when it does
   not exist. `$AXIOM0` and axtest's default (the frozen axiom0 on Windows) are not used. The compiler is named in the
   first stderr line (printed before test discovery) and in the Markdown heading. An explicit `--compiler` is unchanged.
   `axtest`'s own default is unchanged.

Changed existing assert: `test_live_progress_planned_line_and_per_test_lines` in
`tools/tests/taskgate/test_taskgate.py` expected the `planned:` line to be stderr line 1. It now expects the compiler
line first and the planned line second, because the compiler has to be in the first output line. No script reads the
planned line by position (searched `tools/`, `.claude/`, `.github/`, `tests/tools/`).

## Seed pick on the real cache (read only; 614 binaries)

| | time | binaries hashed | bytes hashed |
|---|---|---|---|
| before | 440.1 s | 614 | 7,424,226,816 |
| after | 2.1 s (10.6 s on the first, colder run) | 1 | 13,145,088 |

Both picked `axiomc2_O1_3122b529fcdf51d6.exe` (newest entry; the probe used a dummy bundle hash, so no exact hit).

## Files changed
- tools/bootstrap.py
- tools/axtest.py
- tools/taskgate.py
- tools/tests/axtest/test_cache.py
- tools/tests/build_axiomc/test_seed_select.py
- tools/tests/taskgate/test_taskgate.py

## Tests

- New `test_seed_select.py` (19 cases): each states the chosen entry and the binaries read, and compares the choice with
  a copy of the old eager selection. With the old `bootstrap.py`, 11 fail (they count the binaries read).
- Extra one-off differential, old against new `resolve_seed_compiler`: 3000 random caches, 2244 hits, 756 misses,
  0 differences (path and reason).
- New empty-selection cases in `test_cache.py` (6); with the old `axtest.py`, 5 fail.
- New compiler-default cases in `test_taskgate.py` (3); with the old `taskgate.py`, all 3 fail.
- Real build in `build-snap-T799n` (`build_axiomc.py --out build --stage 3 --opt O1`, 691 s, `--cache-dir` a scratch copy
  of 3 real entries so the real cache was not written): `FIXED-POINT (O1) OK`
  (`f1f765598199e1de...`), `STAGE0-GUARD OK`.
- `python tools/taskgate.py --task T799n --exclude-requires axiom0-internal -j 2` in the snapshot (no `--compiler`, so
  the new default was used; HEAD `3cb7146`): exit 0. `TOTAL 89 PASS 88 FAIL 1`, BASELINE OK. The one failure is
  `build/stage1_bundle/reduced_compiler.test` (in the baseline, stale stage-1 stub list, T796). Tool self-tests all
  PASS: archcheck 55, axtest 176, build_axiomc 89, gatecheck 39, hostenv 29, memgate 65, memsched 46, taskgate 57.
  archcheck clean, WEAK-NATIVE 0, memgate not applicable.

Not run: the full suite, `--check-both-opt` / `--trust-root` real builds, anything on a Linux host.

## Spec deviations
none

## Follow-ups
- The compiler cache has no eviction: 614 binaries, 7.0 GB, and it grows with every build.

STATUS: COMPLETE round=0
