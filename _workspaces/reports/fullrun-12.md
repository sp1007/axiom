# Fullrun-12 (Tier-2 `full-nocache` sweep)

- **HEAD**: `76e63d69` (T552)
- **Mode**: `full-nocache` (phase gate T312 accepted; 37 tasks accepted since `721aafbb`)
- **Snapshot**: `build-snap-fullrun-12/` (detached git worktree, removed after the run)
- **Status**: REGRESSIONS FOUND (3 ids, one root cause, all covered by fix task T575)

## Setup
- Selfhost bundles (`gen_selfhost_bundles.py -j 2`): `47 generator(s), 163 file(s), 62.9s`.
- Stage-3 build (`build_axiomc.py --out build --stage 3`): PASS. STAGE1 OK (axiomc1 44486144 B, 311s); FIXED-POINT (O1) OK `sha256(axiomc2_O1)==sha256(axiomc3_O1)==b14366b7e1dcd45fe410de20d24e1dcfb8d761204223c6aeeb8dc3a5305906ae`; STAGE0-GUARD OK (6 smoke programs byte-identical). Log: `_workspaces/artifacts/fullrun-12-build.log`.
- archcheck: `278 files scanned, 0 violations`.
- axtest: 4223 unique ids (4115 non-selfhost + 108 selfhost; 8853 legs) split into 22 resumable chunks (`_workspaces/artifacts/fr12/chunkNNN.ids`, driver `fr12/run.sh` skips chunks that have a `.done` file; per-chunk `.json`/`.err`), each `--no-cache -j 2 --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json`.


## Results (axtest `--no-cache -j 2`, 22 chunks, 0 cache hits by construction)
- Chunk wall time 17:53 to 22:42 (about 4h50m). Chunks 000-010 = 4115 non-selfhost ids; 011-021 = 108 `selfhost/**` ids (all ran, none skipped).
- Aggregate over all 22 `chunkNNN.json` (8853 legs): **PASS 8796, FAIL 7 legs (3 ids), SKIP 50, XFAIL 0**. CACHE: all `reads disabled: --no-cache`, 0 CACHE-MISMATCH.
- WEAK-NATIVE: 128 legs flagged (same count as fullrun-11; informational, none among failing ids).
- Chunk rc: 000-001,003-005,007-021 rc=0; 002 rc=1 (gnu_ld_run), 006 rc=1 (static_items).
- Per-chunk TOTAL lines: 943/767/630/912/1113/1146/1067/990/517/424/125 (non-selfhost) then 19/23/18/21 + 7 more small selfhost chunks, all FAIL 0 except 002 and 006.
- archcheck: 278 files scanned, 0 violations.
- Baseline: the snapshot is at HEAD 76e63d69, so its `_workspaces/baseline-failures.txt` does not yet contain the T575 admissions that the orchestrator added in the main tree; hence these 3 ids print as NEW FAILURES.

## New failing ids outside the baseline (all reproducible, one root cause)
| id | legs | standalone re-run (`--no-cache -j 1`) | culprit | owner | fix task |
|----|------|------|---------|-------|----------|
| `run/static_items/basic_repros_and_counters.ax` | interp, native, native-O1 | FAIL 3/3 (`AX_CTM_RESOURCE_ESCAPE` at line 29 `static IMM_GUARD: Guard = Guard { id: 77i64 };`) | `76e63d69` T552 | axiom-semantics | T575 (board: doing) |
| `run/static_items/qa_nested_atomic_drop_opt.ax` | interp, native, native-O1 | FAIL 3/3 (`AX_CTM_RESOURCE_ESCAPE` at line 72 `static IMM_HOLDER: DropHolder = DropHolder {...}`) | `76e63d69` T552 | axiom-semantics | T575 |
| `link/dll/gnu_ld_run.test` | 1 | FAIL standalone: `ValidationError: 2/1381 GNU ld cross-linked tests failed` and exactly those two static_items tests ("self build failed ... AX_CTM_RESOURCE_ESCAPE"); 1379/1381 pass | cascade of the two above (`76e63d69`) | axiom-semantics | T575 |

Culprit derivation: `git log -S"AX_CTM_RESOURCE_ESCAPE" 721aafbb..76e63d69` lists only `76e63d69` (the diagnostic and the resource no-escape barrier are introduced by T552); the orchestrator's T575 file records both static_items tests passing at `c2829c14`. With a single candidate commit in the range for the diagnostic, no further bisection was needed (a bisect would need 2 more stage-3 builds at about 20 min each).

## Comparison with fullrun-11 regressions
- `conformance/stress/e003.ax`: **PASS** now (fixed since fullrun-11).
- `run/concurrency/disjoint/disjoint_struct_fields_and_slices.ax` (interp/native/native-O1): **PASS** now.
- `perf/build_scaling/build_scaling.test`: PASS.
- The gnu_ld_run failure of fullrun-11 (caused by disjoint_*) is gone, but gnu_ld_run fails again here for a different reason (T552 static_items).
- New in this run: the two `run/static_items/*` ids (+ gnu_ld_run cascade), already covered by T575; **no failing id lacks a fix task**.
- Selfhost: all 108 `tests/selfhost/**` ids PASS (incl. `selfhost/bundles_current.test`).

FULLRUN: REGRESSIONS 3
