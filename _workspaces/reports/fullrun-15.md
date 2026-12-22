# Periodic Tier-1 Sweep: `fullrun-15`

- **Tier / mode**: `non-selfhost` (with `--gate -j 2 --exclude-requires axiom0-internal`)
- **HEAD**: `688222fc` (after P0 fixes T791 and T792 landed)
- **Snapshot**: `build-snap-fullrun-15/` (detached HEAD `688222fc`, removed after sweep)
- **ID file**: `_workspaces/fullrun15_ids.txt` (`4348` non-selfhost test IDs; stripped stray line 1 `bundles` from `fullrun.py non-selfhost-ids` output)
- **Artifacts kept**:
  - `_workspaces/fullrun15_stage3.log`
  - `_workspaces/fullrun15_ids.txt`
  - `_workspaces/fullrun15_axtest.stderr.log`
  - `_workspaces/artifacts/fullrun-15.json`
  - `_workspaces/reports/fullrun-15.md`

## 1. Stage-3 Fixed-Point Build

From `_workspaces/fullrun15_stage3.log`:
- **Status**: `BUILD-AXIOMC OK` / `FIXED-POINT (O1) OK` / `STAGE0-GUARD OK` (6 smoke programs byte-identical, incl. `Xin chào thế giới`)
- **Compiler**: `build/axiomc2.exe` (size `12436480` bytes)
- **Stage-3 SHA-256**: `9c273fba17e0e3fb797ec09c2e7bc0e1b6306936421bdec31392760825fca986` (`sha256(axiomc2_O1) == sha256(axiomc3_O1)`, `[seeded B==C]`)
- **Memory peaks (B5 inputs)**:
  - `STAGE1`: `wall=208.37s`, `peak_ws=3777.5MB`, `peak_commit=4156.4MB` (`sha256=dd4c98f131c59e70`)
  - `SEED-A (O1)`: `wall=277.85s`, `peak_ws=898.5MB`, `peak_commit=891.0MB` (`sha256=9c273fba17e0e3fb`)
  - `STAGE2 (O1)`: `wall=342.89s`, `peak_ws=897.5MB`, `peak_commit=891.0MB` (`sha256=9c273fba17e0e3fb`)
  - `STAGE3 (O1)`: `wall=443.69s`, `peak_ws=898.4MB`, `peak_commit=890.9MB` (`sha256=9c273fba17e0e3fb`)

## 2. `memgate` (`tools/memgate.py`, corpus `full`, milestone `M1`)

Executed from main repo root via `python .claude/skills/axiom-tasks/scripts/fullrun.py memgate --build-log ... --compiler ...` so `_workspaces/fullrun-state.json` records the result.

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.0 %) | 0.84 (+0.0 %) | 11.2 (-2.6 %) | - | PASS |
| b1_hello_O1 | 0.13 (+0.0 %) | 0.85 (+0.0 %) | 11.4 (-2.6 %) | - | PASS |
| b2_json_fmt_O1 | 13.01 (+0.0 %) | 24.58 (+0.1 %) | 38.6 (+0.0 %) | - | PASS |
| b3_intrinsic_ops_O1 | 17.59 (+0.0 %) | 45.74 (+0.0 %) | 58.8 (-0.3 %) | rss_mb<=256 | PASS |
| b4_gen_large_O1 | 8.21 (+0.0 %) | 26.94 (+0.0 %) | 60.4 (+0.2 %) | - | PASS |
| b5_axiom0_stage1 | - | - | 4156.4 (+3.5 %) | rss_mb<=4608 | PASS |
| b5_selfbuild_O1 | - | - | 898.5 (-41.2 %) | rss_mb<=2048 | PASS |

**Result**: `MEMGATE PASS (7 workload(s))`

## 3. Tier-1 `axtest.py` Sweep

Command (inside `build-snap-fullrun-15/`):
```
python tools/axtest.py --compiler build/axiomc2.exe --id-file "D:\projects\compiler\new lang\_workspaces\fullrun15_ids.txt" --gate -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json > "D:\projects\compiler\new lang\_workspaces\artifacts\fullrun-15.json" 2> "D:\projects\compiler\new lang\_workspaces\fullrun15_axtest.stderr.log"
```

- **Totals**: `TOTAL 9218 PASS 9173 FAIL 2 SKIP 43 XFAIL 0` (`XPASS 0 CRASH 0 TIMEOUT 0`)
- **Duration**: `1h56m37s`
- **Cache**: `CACHED 218 HITS 163 MISS 2656 UNCACHEABLE 1529 STORED 2440 dep_source=exact`
- **Verify sample**: `VERIFY-SAMPLE seed=1787780790 n=20 of 163 hits` (`mismatch: []`)
- **Now passing (removed from baseline)**: none
- **Weak native count**: `128`

### New failures outside `_workspaces/baseline-failures.txt`

1. `perf/build_scaling/build_scaling.test`
   - Under `-j 2` sweep: `FAIL` — `build(150)=min 0.766s (med 0.819s) build(600)=min 4.006s (med 4.358s) ratio 5.23 (med 5.32) limit 5.00`
   - Re-run alone (`-j 1 --no-cache`): **`PASS`** (load-induced failure under `-j 2`)
2. `perf/build_scaling/build_scaling_o1.test`
   - Under `-j 2` sweep: `FAIL` — `build(150)=min 0.852s (med 0.878s) build(600)=min 4.481s (med 4.767s) ratio 5.26 (med 5.43) limit 5.00`
   - Re-run alone (`-j 1 --no-cache`, run 1): **`FAIL`** (`TOTAL 2 PASS 1 FAIL 1 SKIP 0 XFAIL 0`)
   - Re-run alone (`-j 1 --no-cache`, run 2 with `--json`): **`FAIL`** — `build(150)=min 0.794s (med 0.809s) build(600)=min 4.209s (med 4.521s) ratio 5.30 (med 5.59) limit 5.00`
   - Phase breakdown (run 2):
     - `frame`: `0.207s -> 0.826s` (~4.0x)
     - `isel`: `0.110s -> 0.440s` (~4.0x)
     - `mir_build`: `0.087s -> 0.381s` (~4.4x)
     - `mir_drop`: `0.056s -> 0.242s` (~4.3x)
     - `lir`: `0.128s -> 0.826s` min (`1.139s` med, `1.187s` max) — **~6.5x–9.3x** for 4x input (superlinear contributor; note T788 may be running on the shared machine concurrently).

## 4. Cleanup

- `build-snap-fullrun-15/` removed via `git worktree remove --force build-snap-fullrun-15`.
- Did NOT call `fullrun.py finish` (orchestrator owns finish/triage).
- No source or task files modified; nothing committed or pushed.
