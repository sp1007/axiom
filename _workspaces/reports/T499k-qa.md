# T499k QA

## Round 0

### Summary
All T499k acceptance criteria pass on the snapshot `build-snap-T499k/` (HEAD `2f0ae77c` + T499k's 13 changed files, bundles regenerated).

### Scope & `taskctl.py changes T499k`
- Command: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499k` (from repo root)
- Exit code: `0`, **0 `REFUSED` lines**. Staged files (13):
  - `_workspaces/reports/T499k-report.md`
  - `compiler/README.md`
  - `compiler/mir/builder.ax`
  - `compiler/mir/lower/calls.ax`
  - `compiler/mir/lower/consts.ax`
  - `compiler/mir/lower/control.ax`
  - `compiler/mir/lower/drops.ax`
  - `compiler/mir/lower/mono.ax`
  - `compiler/mir/lower/patterns.ax`
  - `compiler/mir/lower/places.ax`
  - `compiler/mir/lower/rvalues.ax`
  - `tools/affected_map.txt`
  - `tools/archcheck_rules.txt`

### Checks & Evidence

1. **Verbatim move check** (against `HEAD:compiler/mir/builder.ax` in `build-snap-T499k/`):
   - `HEAD:compiler/mir/builder.ax`: `15832` lines -> `compiler/mir/builder.ax`: `4157` lines
   - New modules under `compiler/mir/lower/`: `drops.ax` (643), `patterns.ax` (1886), `control.ax` (3140), `calls.ax` (3544), `mono.ax` (3210) — total `12423` lines
   - Non-empty lines in `HEAD:compiler/mir/builder.ax` missing exact: `78` (visibility `pub` additions only); missing after stripping leading `pub `: **`0`**
   - Existing Part 1 modules (`compiler/mir/lower/{consts,places,rvalues}.ax`): **`0`** non-`use` changed lines each

2. **Docs, archcheck, map-check & harness_check**:
   - `compiler/README.md`: added module map rows for `compiler/mir/lower/{calls,control,drops,mono,patterns}.ax`
   - `tools/archcheck_rules.txt`: updated comment to cite T499j + T499k
   - `tools/affected_map.txt`: updated comment to cite T499j + T499k
   - `python tools/archcheck.py` (in `build-snap-T499k`): `archcheck: 293 files scanned, 0 violations` (exit 0)
   - `python tools/axtest_affected.py --check-map` (in `build-snap-T499k`): `MAP-CHECK OK` (exit 0)
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0)

3. **Fixed-point rebuild on exact HEAD `2f0ae77c` + T499k** (note: snapshot `build/axiomc2.exe` was previously built on `HEAD~1` `19e99729`, so rebuilt Stage-3 in `build-snap-T499k/` before equivalence & gate runs):
   - Command: `python .claude/skills/axiom-tasks/scripts/build_locked.py -- python tools/build_axiomc.py --root build-snap-T499k --out build-snap-T499k/build --stage0 build-snap-T499k/build/axiom0.exe --stage 3 --cache-dir _workspaces/artifacts/compiler-cache`
   - Seed: `axiomc2_O1_e891638d0386e40b.exe` (exact HEAD `2f0ae77c` cache hit, `sha256=f9b6f058063b38e3`)
   - Reduced stage-1 bundle hit stub `#00457`; `build_axiomc.py` automatically rebuilt stage 1 from the complete bundle (`STAGE1 OK`, 51,336,704 bytes, `sha256=6b01263a5af5cab9`)
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == e9a6fe9a8d4e0a0205db82d6580073121930ebfeac706fbd5c3f1968504c624d` (11,347,456 bytes)
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
   - `BUILD-AXIOMC OK: build-snap-T499k/build/axiomc2.exe`

4. **Full-corpus refactor equivalence (`tools/refactor_equiv.py`)**:
   - Command: `python build-snap-T499k/tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_e891638d0386e40b.exe --after build-snap-T499k/build/axiomc2.exe --root build-snap-T499k --jobs 2`
   - Result: `REFACTOR-EQUIV OK: 1814 files checked (1814 MIR, 1720 exe, 1 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 301.8s`

5. **Full `taskgate.py` in `build-snap-T499k/`**:
   - Command: `cd build-snap-T499k; python tools/taskgate.py --task T499k --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" --json-out "D:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T499k.json"`
   - Planned: 501 ids (own 0, affected 465, smoke 38; deduplicated), 18 under `selfhost/`
   - Cache: `CACHED 0, miss 208, uncacheable 293, stored 194, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
   - `WEAK-NATIVE: 19 in the run; 0 in the task's own/changed tests`
   - Baseline: `BASELINE OK` (`Failing ids: none`)
   - Tool self-tests: `tools/tests/archcheck` PASS (55/55, 3.9 s); `tools/tests/axtest` PASS (177/177, 221.4 s); `tools/tests/taskgate` PASS (57/57, 109.3 s)
   - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 53 s`
   - `axtest: TOTAL 929 PASS 927 FAIL 0 SKIP 2 XFAIL 0 (exit 0)`
   - `TASKGATE T499k exit=0`

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

MEMGATE PASS (5 workload(s))

### Findings
None.

### Follow-ups
- Reduced stage-1 stub list still hits `#00457` (auto-recovered by rebuilding stage 1 from the complete bundle); refresh separately with `python tools/bootstrap.py --record-stage1-stubs --seed <axiomc2.exe>`.

### Files changed
None (QA added no test files).

VERDICT: PASS round=0
