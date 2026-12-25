# T799n QA

## Round 0

Reviewer: axiom-architect (the task owner is axiom-qa). Snapshot `build-snap-T799n`, HEAD `3cb71465` + change set; the
six changed files are byte-identical to the main tree. Scratch scripts: `<scratchpad>/T799n-qa/`.

### 1. Seed selection, old against new
The old functions come from `git show HEAD:tools/bootstrap.py`.
- `python diff.py <snap>/tools old 2500 11` and `... 2500 77`: 5000 random caches, **0 differences** in path and reason
  (1465 newest, 499 HEAD, 424 exact hits, 2612 misses). Entry states: sound, changed bits, longer, empty, empty with
  `output_size` 0, manifest missing / not JSON / not UTF-8 / a list / other schema / other kind / lacking size, hash,
  inputs_hash or flags / edited flags or sources digest / belonging to another entry, binary missing or a directory,
  renamed entry. Mixed O0/O1, low memory, stack reserve 64 MB / 1 / None, equal mtimes, `preferred_opt` O1/O0/invalid,
  HEAD hashes absent, matching or empty. Asserted for each hit: the returned file was hashed in that call, and its
  hash equals its manifest.
- Real cache (618 binaries), 16 configurations (HEAD on/off, low memory, preferred O0/O1, two stack sizes, exact hit or
  not): same choice and reason. Hashes were answered from the manifests, so real damage would not show here.
- `refused` lives for one call and holds only paths whose size or hash check failed (or that failed verification once).
  A repaired file is taken by the next call; a later damaged one is refused. Deleted, damaged or replaced between
  ranking and verification: next entry used. Only difference found: an exact entry that is damaged and then repaired
  by another process within the same call is skipped, and a different verified seed is used. Harmless.
- A copy of the two best real entries, one bit flipped in the best (same size and mtime): the other one is chosen; the
  damaged one given as an explicit `--seed` is refused.

### 2. Callers
`_valid_cached_stage2_manifest` has no remaining user (grep of `tools`, `.claude`, `.github`, and `git grep` of the tree;
only old task text). `resolve_seed_compiler` is called for the normal seed, `--trust-root`, and the Linux host seed;
signature and result are unchanged, and `--low-memory` / the first `--opt` level are passed as before.
`--check-both-opt` uses the same call. `reuse_blocker` returns the same strings as before.

### 3. axtest / taskgate callers
- `axtest --id-file`: `taskgate` skips axtest for an empty list; `ci_hosted.py` writes its selection, an empty one now
  fails the CI step instead of passing with 0 tests (right); the full run writes a non-empty list. None relies on `TOTAL 0`.
- `taskgate` without `--compiler`: only the short line in the axiom-testing skill and AGENTS.md omit it; both mean a
  snapshot with a built `build/axiomc2`. The gate command in `axiom-qa.md` and the `taskgate_smoke_check` driver pass it.
- Exit 2 is distinct from a test failure (1) in both tools, and from "clean" (0).
- Linux (WSL Ubuntu-26.04, Python 3.14): `test_seed_select.py` 19 OK, `test_taskgate.py -k compiler` 6 OK,
  `test_cache.py -k IdFile` 7 OK.

### 4. Do the tests test something
- Old `bootstrap.py`: 11 of 19 fail. Old `axtest.py`: 5 fail. Old `taskgate.py`: the 3 new tests fail.
- Mutants of the new `bootstrap.py`: no verification 15 fail; no `refused` 1; no path tie-break 1; no O1 preference 2; no
  low-memory filter 1. Removing `size == 0` survives; it is equivalent, since `reuse_blocker` refuses an empty file.
- They use their own temporary cache and a patched HEAD lookup, so the machine's cache does not matter.

### 5. Measurements and gate
- Lookup on the real cache with the new code: 1 binary, 13,218,304 bytes hashed. **68.6 s in the first run, 0.5 s in the
  second.** The first is the cold disk read of 618 manifests and git on a busy machine. The implementer measured 10.6 s
  cold. The old time (440 s, 7.4 GB) is the implementer's figure; I did not repeat it.
- Real build: not repeated, because T651f held the build lock for the whole review. Checked instead: the manifest of
  `build/axiomc2.exe` lists exactly the snapshot's sources, the binary matches its manifest (`f1f765598199e1de`), and
  `axiomc2_O1.exe` equals `axiomc3_O1.exe`. `STAGE0-GUARD OK` rests on the implementer's log.
- `python tools/taskgate.py --task T799n --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal
  -j 2 --json-out _workspaces/artifacts/taskgate-T799n.json`: **exit 0**, 1057 s. `TOTAL 89 PASS 88 FAIL 1`, BASELINE OK (own 21,
  affected 32, smoke 37 ids). The failure is `build/stage1_bundle/reduced_compiler.test` (baseline; stub of
  `mb_emit_storage_dead`, T796). WEAK-NATIVE 0, cache mismatch none, archcheck clean (290 files), memgate not applicable.
  Tool self-tests PASS: archcheck 55, axtest 176, build_axiomc 93 (with the 4 below), gatecheck 39, hostenv 29, memgate 65,
  memsched and taskgate.
- `taskctl.py changes T799n`: no REFUSED line. `harness_check.py`: HARNESS OK.

### Findings
No defect in the change set.

Notes (no change required):
1. A cold lookup still opens every manifest and can take about a minute on a busy disk. It grows with the cache.

### Follow-ups
- Cache eviction (also listed by the implementer) removes both the 7 GB and the cold manifest reads.
- Old behaviour, unchanged: `collect_head_source_hashes` gives up after 10 s of `git status`; on a slow disk the HEAD match is
  then silently skipped and the newest entry is used as seed.

### Not checked
A real seeded build with this change, real `--trust-root`, `--check-both-opt` and `--low-memory` builds, the old lookup
time, the full suite.

## Files changed
- tools/tests/build_axiomc/test_seed_select_race_qa.py

VERDICT: PASS round=0
