# Fullrun-13 (Tier-2 `full-nocache` sweep)

- **HEAD**: `ff07b51d` (T524); phase gate T312 accepted; 57 commits since `721aafbb`
- **Mode**: `full-nocache`
- **Snapshot**: `build-snap-fullrun-13/` (detached worktree, removed after this report)
- **Status**: CLEAN (0 failing ids, 0 new failures vs baseline)

## Setup
- Selfhost bundles (`gen_selfhost_bundles.py -j 2`): 47 generators, 163 files, 59.4s.
- Stage-3 build (`build_axiomc.py --out build --stage 3`): PASS. STAGE1 OK (axiomc1 44902912 B, 218s); FIXED-POINT (O1) OK `sha256(axiomc2_O1)==sha256(axiomc3_O1)==487ff679f6053d45e5b87dde457f6d05f59b8c2e2dd85efff09e3edfa96826b8`; STAGE0-GUARD OK (6 smoke programs byte-identical). Log: `_workspaces/artifacts/fullrun-13-build.log`.
- archcheck: 278 files scanned, 0 violations.
- Baseline: main-tree `_workspaces/baseline-failures.txt` (identical to the snapshot's; contains no admissions after T575).
- axtest: 4275 unique ids (4167 non-selfhost + 108 selfhost; 8985 legs) in 17 resumable chunks `_workspaces/artifacts/fr13/chunk_{ns_000..010,sh_000..005}.ids` (driver `fr13/run.sh`), each `--no-cache -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json`.

## Results
- All 17 chunks rc=0 (chunks ran 00:43 to 04:49; about 4h). Aggregate over the 17 `chunk_*.json`: **PASS 8951, FAIL 0, SKIP 34, XFAIL 0** (8985 legs). Every chunk printed `BASELINE OK` (`new_failures: []`). All cache reads disabled (`--no-cache`), 0 CACHE-MISMATCH.
- SKIP 34 (fr12: 50): by group mc 11, unit 9, typeck 4, link 3, ui 2, conformance/encode/mir/obj/selfhost 1 each; skips are the runner's nondeterministic/async/store-skips, not failures.
- All 108 `selfhost/**` ids ran and passed (incl. `selfhost/bundles_current.test`).
- **T575 ids** (all PASS now): `run/static_items/basic_repros_and_counters.ax` interp/native/native-O1 PASS; `run/static_items/qa_nested_atomic_drop_opt.ax` interp/native/native-O1 PASS; `link/dll/gnu_ld_run.test` PASS.
- Fullrun-12 regressions (3 ids) are fixed; fullrun-11's earlier ones remained fixed.
- **WEAK-NATIVE**: 128 legs flagged (`weak_native_evidence`), identical to fullrun-12's 128 (informational, none failing).

## New failing ids
None. No culprit bisect needed.

STATUS: CLEAN
