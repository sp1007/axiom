# T499j QA Report

## Round 0

### Checks performed & evidence

1. **Change-set check (`taskctl.py changes T499j`)**:
   - Command: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499j`
   - Result: clean (0 `REFUSED` lines):
     - `stage _workspaces/reports/T499j-report.md`
     - `stage compiler/README.md`
     - `stage compiler/mir/builder.ax`
     - `stage compiler/mir/lower/consts.ax`
     - `stage compiler/mir/lower/places.ax`
     - `stage compiler/mir/lower/rvalues.ax`
     - `stage tools/affected_map.txt`
     - `stage tools/archcheck_rules.txt`

2. **Verbatim move check (`compiler/mir/builder.ax` → `compiler/mir/lower/{places,rvalues,consts}.ax`)**:
   - `compiler/mir/builder.ax`: `21,253` lines (HEAD `2aec0dac`) → `15,832` lines (snapshot), delta `-5,421` (`-5,505` removed, `+84` added).
   - `compiler/mir/lower/places.ax`: `2,708` lines; `rvalues.ax`: `2,210` lines; `consts.ax`: `965` lines.
   - Removed lines from `builder.ax` matched against `lower/*.ax` (allowing `pub ` prefix): `exact=5378`, `pub_added=58`, `header/use/comment/blank=37`, and all remaining 32 removed lines are in-place `fn`/`const` declarations in `builder.ax` that gained `pub `.
   - Added lines in `builder.ax` (`84`): only `use`/`pub use`/`pub fn`/`pub const`/blank lines plus the entry comment `// Entry module (shared state + dispatch). Split seams live under compiler/mir/lower/ (ADR-0054 D3, T499j).`.
   - Non-header/use/comment/blank lines added in `compiler/mir/lower/*.ax` beyond removed lines from `builder.ax`: only the 3 `module compiler.mir.lower.<seam>` declarations. Zero hidden logic edits or renames.

3. **Docs, archcheck, map check, harness check**:
   - `compiler/README.md`: added module map rows for `compiler/mir/lower/{consts,places,rvalues}.ax` in layer `mir`.
   - `tools/archcheck_rules.txt`: documented `compiler/mir/lower/` remains in the `mir` layer.
   - `tools/affected_map.txt`: documented `compiler/mir/lower/` inherits the `compiler/mir` row.
   - `python tools/archcheck.py` (in `build-snap-T499j/`): `archcheck: 293 files scanned, 0 violations`
   - `python tools/axtest_affected.py --check-map` (in `build-snap-T499j/`): `MAP-CHECK OK`
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0; pre-existing optional `WARN .claude/settings.json` about `guard.py`).

4. **Fixed-point check (O1)**:
   - Verified in `build-snap-T499j/build/`:
     - `axiomc2.exe`: `11,340,800` bytes, `sha256=58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1`
     - `axiomc2_O1.exe`: `11,340,800` bytes, `sha256=58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1`
     - `axiomc3.exe`: `11,340,800` bytes, `sha256=58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1`
     - `axiomc3_O1.exe`: `11,340,800` bytes, `sha256=58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1`
     - `axiomc.exe`: `11,340,800` bytes, `sha256=58b1eff0fc5c1be67d7306116fdc6f2b17b673ca4954fe4f6b4f8147356ffcb1`
   - `FIXED-POINT (O1) OK`: Stage-2 == Stage-3 byte-identical.

5. **Full-corpus refactor equivalence (`tools/refactor_equiv.py`)**:
   - No cached `axiomc2_O1_*.exe` in `_workspaces/artifacts/compiler-cache/` matched exact HEAD `2aec0dac` (`1f3e09b3` is pre-T558n, `77f76a5f` is pre-T651j).
   - Built exact HEAD `2aec0dac` `axiomc2.exe` in a temporary detached worktree (`build-snap-T499j-head`, removed afterwards): `11,340,800` bytes, `sha256=2c442a91f654d0fb4f15c8cf61fc91f1518a81c51be763e7c856aff98eb672d8` (`FIXED-POINT (O1) OK`).
   - Command (inside `build-snap-T499j/`): `python tools/refactor_equiv.py --before "../build-snap-T499j-head/build/axiomc2.exe" --after "build/axiomc2.exe" --root . --jobs 2`
   - Result: `REFACTOR-EQUIV OK: 1812 files checked (1812 MIR, 1718 exe, 4 baseline-nondet-typeid MIR normalized, 10 both-failed-identically, 0 diffs) in 422.6s` (exit 0).

6. **Per-task gate (`tools/taskgate.py`)**:
   - Command (inside `build-snap-T499j/`): `python tools/taskgate.py --task T499j --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "../_workspaces/artifacts/compiler-cache" --json-out "../_workspaces/artifacts/taskgate-T499j.json"`
   - Exit: `0` (15m10s)
   - Summary:
     - Planned: 501 ids (own 0, affected 465, smoke 38; deduplicated), 18 under `selfhost/`
     - Deferred to periodic full run: 15 ids (`selfhost/backend/*`, `selfhost/driver/*`, `selfhost/interp/*`, `selfhost/interp_opt/*`, `selfhost/lir/qa_lir_from_ax.ax`, `selfhost/obj_link_driver/*`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/own/qa_own_init.ax`, `selfhost/own_mir_verify/*`, `selfhost/verify/qa_verify_pipeline.ax`)
     - Smoke: seed=`525697645`
     - Cache: `CACHED 0, miss 208, uncacheable 293, stored 193, dep_source exact, mismatch none`
     - `WEAK-NATIVE: 19 in the run; 0 in the task's own/changed tests`
     - `Baseline: BASELINE OK`, `Failing ids: none`
     - Tool self-tests: `tools/tests/archcheck` PASS (55/55, 4.7 s); `tools/tests/axtest` PASS (177/177, 247.8 s); `tools/tests/taskgate` PASS (57/57, 121.3 s)
     - `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
     - `smoke-check (tests/smoke.list): OK; est. worst-case draw 85 s`
     - `memgate: PASS (exit 0, 8.7 s, milestone M2)`
     - `axtest: TOTAL 928 PASS 926 FAIL 0 SKIP 2 XFAIL 0` (exit 0)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-5.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.75 (+0.8 %) | 37.7 (-2.3 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

### Findings

none

### Follow-ups

- None (T499k continues Part 2 of splitting `compiler/mir/builder.ax`).

## Files changed

none

VERDICT: PASS round=0
