# Fullrun-6 — Periodic Tier-1 Sweep (`non-selfhost`)

- **Commit:** `3cd5e448e92814564d4c43a56c9a25dd1bfa08dc` (`3cd5e448`, 35 commits since `fullrun-5` at `61bf1352`)
- **Previous clean fullrun:** `61bf135201add129ed3607d2873b1e59ccbfa61c` (`fullrun-5`)
- **Mode:** `non-selfhost` (Tier 1: all non-selfhost tests via `fullrun-6-ids.txt`, 3,136 IDs, plus `--filter bundles_current`)
- **Worktree:** `build-snap-fullrun-6/` (detached at `3cd5e448`, clean — `git status --short` empty)
- **Compiler:** `build-snap-fullrun-6/build/axiomc2.exe`
  - **Size:** `9346560` bytes
  - **SHA-256:** `ab15b62bbfdd21dc70f505f948585436c395b28d444d97e139f26fb20feac744`
- **Baseline:** `_workspaces/baseline-failures.txt` (2 active entries, both `T428g` `regression:typeck-bare-name-type`)
- **Artifacts:**
  - ID list: `_workspaces/artifacts/fullrun-6-ids.txt` (3,136 IDs)
  - JSON results: `_workspaces/artifacts/fullrun-6.json`
  - Stderr log: `_workspaces/artifacts/fullrun-6.err`

## Summary Counts

- **Tier-1 suite total (`--id-file fullrun-6-ids.txt --gate -j 2 --baseline _workspaces/baseline-failures.txt`):**
  - `TOTAL 6733 PASS 6683 FAIL 6 SKIP 37 XFAIL 7` (`xpass=0`, `crash=0`, `timeout=0`, `weak_native=131`, `cached=108`)
- **Baseline check:** `BASELINE OK` (`new_failures: []`, `now_passing: []`)
- **Unexpected failing IDs (outside baseline):** `0`
- **Baseline IDs now passing:** `0`
- **`bundles_current` (`--filter bundles_current -j 2`):**
  - `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0` (`CACHED 0 HITS 0 MISS 0 UNCACHEABLE 34 STORED 0 dep_source=exact`, `WEAK-NATIVE 0`, exit 0)
- **Cache summary:**
  - `CACHED 108 HITS 90 MISS 2190 UNCACHEABLE 856 STORED 2092 dep_source=exact`
  - `VERIFY-SAMPLE seed=1982185840 n=20 of 90 hits`
  - **`CACHE-MISMATCH`:** `0` (`mismatch: []`)
- **Timeouts:** `0`
- **`archcheck.py`:** `archcheck: 252 files scanned, 0 violations` (exit 0)

## Baseline Failures (Expected — All in `_workspaces/baseline-failures.txt`)

All 6 `FAIL` results correspond to the 2 active baseline entries admitted on 2026-11-26 (`T428g`, `regression:typeck-bare-name-type`):

| Test ID | Modes Failing | Diagnostic | Baseline Task |
|---|---|---|---|
| `conformance/p11/e11_5_executors/fiber_in_async_and_threads.ax` | `interp`, `native`, `native-O1` (3) | `error[AX_TYPE_MISMATCH]` at line 5305:16 | `T428g` |
| `conformance/p11/e11_5_executors/spawn_affinity_vs_migration.ax` | `interp`, `native`, `native-O1` (3) | `error[AX_TYPE_MISMATCH]` at line 4065:16 | `T428g` |

FULLRUN_VERDICT: CLEAN
STATUS: CLEAN
