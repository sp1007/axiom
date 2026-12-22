# Fullrun-7 — Periodic Tier-1 Sweep (`non-selfhost`)

- **Commit:** `e7a5d7289ee68161c023d23f146abfee618c0937` (25 commits since `fullrun-6` at `3cd5e448`)
- **Worktree:** `build-snap-fullrun-7/` (detached, clean)
- **Compiler:** `build-snap-fullrun-7/build/axiomc2.exe` — size `9598976`, SHA-256 `dad109a84513fa027fc22e15298a4ed8837247d324ea5ea194ddb564778fa93d` (build log `_workspaces/artifacts/fullrun-7-build.log`, exit 0)
- **Artifacts:** ids `_workspaces/artifacts/fullrun-7-ids.txt` (3,280 ids), JSON `fullrun-7.json`, stderr `fullrun-7.err`, run script `fullrun-7-run.sh`, completion marker `fullrun-7.done`
- Stray file `--help` (created by a bad `fullrun.py` invocation): verified absent from repo root and worktree.

## Summary Counts

- **Mode:** `non-selfhost` (Tier 1), commit range `3cd5e448..e7a5d728` = 31 commits (25 or more task accepts).
- **Tier-1 suite** (`axtest.py --compiler build/axiomc2.exe --build-dir build --id-file fullrun-7-ids.txt --gate -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json`, ~106 min, exit 0):
  `TOTAL 7055 PASS 7011 FAIL 0 SKIP 37 XFAIL 7` (`xpass=0 crash=0 timeout=0 weak_native=131 cached=61`)
- **Baseline check:** `BASELINE OK` (`new_failures: []`, `now_passing: []`). `_workspaces/baseline-failures.txt` has no active entries (the two T428g conformance ids that failed in fullrun-6 now pass).
- **New failing ids outside baseline:** 0 (nothing to rerun, bisect or attribute to a culprit/owner).
- **Flaky list:** none (no failure, no timeout).
- **`bundles_current`** (`--filter bundles_current -j 2`): `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`, exit 0 (`fullrun-7-bundles.out/.err`).
- **Cache:** `CACHED 61 HITS 43 MISS 2302 UNCACHEABLE 935 STORED 2149 dep_source=exact`; `VERIFY-SAMPLE seed=1496501493 n=20 of 43 hits`; **`CACHE-MISMATCH` = 0** (`mismatch: []`).
  Notes (informational, not findings): `CACHE-REJECTED origin-local=96` (entries produced outside a snapshot were not trusted in gate mode); `store_skipped`: 41 nondeterministic (std/sync), 50 nondeterministic (std/async), 62 "inputs changed during the run" (machine shared with T428t; not stored, no effect on verdicts).
- **`archcheck.py`:** `archcheck: 252 files scanned, 0 violations` (exit 0).
- **Housekeeping:** the stray file `--help` (from a mistaken `fullrun.py non-selfhost-ids --help`) was removed from the repo root; confirmed absent from the root and the worktree; worktree `git status --short` empty; no axiomc2/axtest processes left running. No commit, push, board task, `docs/` or bundle edits.

## Artifacts

`_workspaces/artifacts/fullrun-7-ids.txt` (3,280 ids), `fullrun-7.json`, `fullrun-7.err`, `fullrun-7-run.sh`, `fullrun-7-build.log`, `fullrun-7-bundles.out`, `fullrun-7-bundles.err`.

FULLRUN: CLEAN
