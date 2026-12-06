# T499h QA Gate Report

VERDICT: PASS round=0

## Summary

Independent QA verification for T499h (`Split compiler/types/typeck.ax, part 1 (items/signatures, patterns, coercion + numeric lattice) into compiler/types/check/`) completed inside the isolated snapshot `build-snap-T499h/` (based on HEAD `c50b45d2`). All checks passed with zero blocking defects.

## Verification Results

1. **Diff & Verbatim-Move Audit (`build-snap-T499h/`)**:
   - `git status --short` confirms only the 11 expected T499h files are modified/untracked (`compiler/types/typeck.ax`, `compiler/types/check/{coercion,items,patterns}.ax`, `tools/refactor_equiv.py`, `tools/tests/test_refactor_equiv.py`, `tests/selfhost/bundle_common.py`, `compiler/README.md`, `tools/archcheck_rules.txt`, `tools/affected_map.txt`, `_workspaces/reports/T499h-report.md`).
   - 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or `tests/selfhost/generated-files.txt`.
   - Line counts verified: `compiler/types/typeck.ax` = 16,591 lines (`-8,866` / `+114` via `git diff --diff-algorithm=histogram --numstat`), `compiler/types/check/coercion.ax` = 1,874 lines, `compiler/types/check/items.ax` = 6,065 lines, `compiler/types/check/patterns.ax` = 1,356 lines.
   - All 9 moved `pub` items are re-exported in `compiler/types/typeck.ax` via `pub use compiler.types.check.<seam>.<name>`, and `tests/selfhost/bundle_common.py` cleanly expands `SPLIT_SUBMODULES` and applies the `diag_sink_report` shim to `compiler.types.check.*`.

2. **Unit Tests & Live Mutation Spot-Proof (`build-snap-T499h/`)**:
   - `python -m unittest discover -s tools/tests -p "test_*.py"`: `Ran 41 tests in 47.877s`, `OK` (including all 8 tests in `tools/tests/test_refactor_equiv.py`).
   - Live mutation spot-proof on `build-snap-T499h/tools/tests/test_refactor_equiv.py`: temporarily mutated `test_discover_corpus_filters_correctly`, ran `python -m unittest tools/tests/test_refactor_equiv.py` and confirmed `FAILED (failures=1)`, then restored byte-identically and confirmed `Ran 8 tests in 5.419s`, `OK`.

3. **Stage-3 Fixed-Point (`build-snap-T499h/`)**:
   - `python -u tools/build_axiomc.py --out build --stage 3`:
     - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 21cdc99a07e28753d92e71cc88844a8da69ece034beac0fd14de63afdd8e64a4` (10,405,888 bytes)
     - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`

4. **`tools/refactor_equiv.py` Spot Check (`build-snap-T499h/`)**:
   - `python -u tools/refactor_equiv.py --before "D:/projects/compiler/new lang/_workspaces/artifacts/compiler-cache/axiomc2_O1_79828b273eb0d106.exe" --after build/axiomc2.exe --sample 50 --seed 0 --jobs 2`:
     - `REFACTOR-EQUIV OK: 50 files checked (sample 50/1358 seed=0) (50 MIR, 48 exe, 1 both-failed-identically, 0 diffs) in 7.2s`

5. **Full Taskgate & Affected Map (`build-snap-T499h/`)**:
   - `python -u tools/taskgate.py --task T499h --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out _workspaces/artifacts/taskgate-T499h-qa.json`:
     - `TOTAL 667 PASS 661 FAIL 1 SKIP 5 XFAIL 0` (381 dedup ids, wall time 4979.0s)
     - `archcheck`: `256 files scanned, 0 violations`
     - `smoke-check (tests/smoke.list)`: `OK`
     - `WEAK-NATIVE`: `3 in the run; 0 in the task's own/changed tests`
     - Tool self-tests: `tools/tests/archcheck` PASS (55 tests), `tools/tests/axtest` PASS (145 tests), `tools/tests/taskgate` PASS (47 tests).
     - The single `-j 2` failure was `selfhost/stage1/stage1_bootstrap.test` (`STAGE1 step4 timed out after 300 s (scale 1)`). Rerun standalone with `-j 1`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
   - `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK`.

6. **Main Repo Hygiene**:
   - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499h`: 11 staged files, 0 `REFUSED`.
   - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed

Files changed: (none)
