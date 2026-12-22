# Full run 10 — Tier 1 (`non-selfhost`)

- **HEAD**: `721aafbb` (36 commits since last clean reference `09abd63b`)
- **Date**: 2026-12-09
- **Snapshot**: `build-snap-fullrun-10/` (`git worktree add --detach`, clean HEAD, no main-tree work). Bundles generated with `python tools/gen_selfhost_bundles.py -j 2` (60 s; it rewrites only the header of the tracked manifest `tests/selfhost/generated-files.txt`).

## 1. Stage-3 fixed-point build (PASS)
`python -u tools/build_axiomc.py --out build --stage 3` in the snapshot (44 min, log `_workspaces/artifacts/fullrun-10-build.log`):
- `FIXED-POINT (O1) OK`: sha256(axiomc2_O1) == sha256(axiomc3_O1) == `f83012f563928192c0bdf6e157a5ce4f865093da40cee8e348671d0ab1630f` (11030016 bytes)
- `STAGE0-GUARD OK` (6 smoke programs, incl. `Xin chào thế giới`)
- `BUILD-AXIOMC OK`: `build-snap-fullrun-10/build/axiomc2.exe`

## 2. Tier-1 non-selfhost sweep
ID list: `python .claude/skills/axiom-tasks/scripts/fullrun.py non-selfhost-ids _workspaces/artifacts/fullrun-10-ids.txt --root build-snap-fullrun-10` (3734 ids).
Command (run from inside the snapshot, 113 min wall):
`python -u tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --id-file ../_workspaces/artifacts/fullrun-10-ids.txt --gate -j 2 --baseline _workspaces/baseline-failures.txt --cache-dir "<main>/_workspaces/artifacts/axtest-cache"`
(Output `_workspaces/artifacts/fullrun-10.out/.err`. A first attempt that passed `--json <path>` selected 0 tests, because `--json` is a bare flag and the path became a filter; it was discarded and re-run without it.)

Totals: `TOTAL 7987 PASS 7953 FAIL 1 SKIP 33 XFAIL 0`; `WEAK-NATIVE 131` (same count as runs 7 and 9).
Cache: `CACHED 100 HITS 85 MISS 2409 UNCACHEABLE 1240 STORED 2249 dep_source=exact`, `VERIFY-SAMPLE seed=1588999962 n=20 of 85 hits`, no `CACHE-MISMATCH`.

## 3. Baseline comparison
`_workspaces/baseline-failures.txt` has no active entries. One failing id outside it:

- `conformance/p18/e18_6_separate_compilation/e18_6_separate_compilation_oracle.test`
  `exit code 1; FAIL: no-op artifact check failed or exceeded 100 ms (141783300 ns)`.
  - Rerun alone, `-j 1 --no-cache`, three times in a row: PASS, PASS, PASS (`TOTAL 1 PASS 1`). The failure came from the 100 ms wall-clock budget being exceeded under `-j 2` with other agents loading the machine (141.8 ms measured). It is load flakiness, not a regression.
  - Nothing in the test or its fixtures changed since T776 (`e7133e80`, 2026-11-08), and it passed in run 9 (`09abd63b`). None of the 36 commits since `09abd63b` touches `tests/conformance/p18/e18_6_separate_compilation`, so there is no culprit to name and no bisect was needed.
  - Follow-up for the architect: the oracle has a hard 100 ms wall-clock threshold that is not scaled for load. Give it a tolerance or `--timeout-scale` awareness, or retire the wall-clock check in favour of a deterministic no-op signal (such as comparing artifact mtimes or hashes).

Verdict on regressions: 0 new failing ids that reproduce. Everything else (7953 tests) passed, including the T473b/T514/T476 range.

## 4. Housekeeping
No compiler source, `docs/`, baseline file or main-tree edits and no commit. The snapshot `build-snap-fullrun-10/` is left in place (clean apart from the regenerated manifest header). No axiomc2 or axtest processes were left running.

RESULT: CLEAN
