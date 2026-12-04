# T499n Report — Stop committing generated selfhost bundles (ADR-0054 D2)

## Summary
Converted all 163 generated live-source selfhost/std/conformance/perf bundles (`tests/selfhost/generated-files.txt`, ~121 MB) from committed files into on-demand, stamped build products:

1. **Decoupled 5 generators from reading their own previous output**:
   - Extracted the 25 cached `axiom0` golden blobs/exits from the committed HEAD bundles into `tests/selfhost/goldens/{backend,driver,interp_opt,obj_link_driver,own_mir_verify}/*.json` (~1.07 MB total).
   - Added `golden_fixture_path`, `load_golden_fixture`, `load_golden_blobs`, `load_golden_ints`, `save_golden_fixture` to `tests/selfhost/bundle_common.py` (with unit test in `tests/selfhost/bundle_common_selftest.py`), and switched `gen_backend_tests.py`, `gen_driver_tests.py`, `gen_interp_opt_tests.py`, `gen_obj_link_driver_tests.py`, and `gen_own_mir_verify_tests.py` to read from `tests/selfhost/goldens/` instead of their own `.ax` output.
2. **Single generator entry point (`tools/gen_selfhost_bundles.py`)**:
   - Runs all 47 generators (`tests/selfhost/**/gen_*.py` + `EXTRA_GENERATORS`) with `-j 3` from a clean state (deletes previous outputs before running so generators never read their own previous output, fails loudly on empty output).
   - Computes `tests/selfhost/.bundles.stamp` = sha256 over `tools/gen_selfhost_bundles.py`, `tests/selfhost/generated-files.txt`, generator scripts, helpers/templates/goldens under `tests/selfhost/`, and `compiler/**` + `std/**`.
   - Supports `--force`, `--check` (regenerates into a clean temp dir and compares byte-for-byte), `--clean`, `--list`, `--quiet`.
   - Unit tested in `tools/tests/test_gen_selfhost_bundles.py` (4 tests).
3. **Wired into test runner, CI, and docs**:
   - `tools/axtest.py` calls `gen_selfhost_bundles.ensure_bundles(root)` before test discovery whenever `selfhost` / manifested tests may be selected.
   - `.github/workflows/ci.yml` and `.github/workflows/release.yml` run `python tools/gen_selfhost_bundles.py -j 3` explicitly.
   - `README.md` documents that the first test run generates selfhost bundles (~70 s).
4. **Harness & `.gitignore` untrack mechanism**:
   - `.gitignore` lists `/tests/selfhost/.bundles.stamp` and all 163 exact manifest paths (verified via `git check-ignore --no-index`: 164/164 ignored, 0 non-manifest `tests/` files ignored).
   - `.claude/skills/axiom-tasks/scripts/bundles.py` delegates to `tools/gen_selfhost_bundles.py`.
   - `.claude/skills/axiom-tasks/scripts/taskctl.py` removes bundle staging and the REGATE (exit 5) path; `untrack_ignored_bundles()` stages index-only removals (`git update-index --force-remove`) for any manifest entry still tracked and now git-ignored while keeping the working-tree file on disk.
   - `.claude/skills/axiom-tasks/scripts/harness_check.py` enforces `.gitignore` coverage and untracked status (`WARN` while T499n is in `doing/`, `PROBLEM` after).
   - Updated `.claude/skills/axiom-tasks/scripts/selftest.py` (repo D rewritten + new T499n untrack/no-bundle-commit cases), `SKILL.md` (`axiom-tasks`, `axiom-testing`, `axiom-compiler`), `.claude/agents/axiom-qa.md`, and `CLAUDE.md`.

## Pre-condition proof & timings
- `--clean` then `--force -j 3`: `bundles clean: removed 163 generated file(s)` -> `bundles regen: 47 generator(s), 163 file(s), 43.0s` (0 failures).
- Clean-state byte-identity (`--check -j 3` regenerating into a clean temp dir and comparing all 163 files byte-for-byte): `bundles check: 47 generator(s), 163 file(s), 118.0s` (0 diffs). Note: comparing against initial HEAD showed 18 expected diffs in bundles embedding `compiler/types/typeck.ax` due to T549a's concurrent uncommitted edit in the shared working tree.
- Stamp-hit timing (`python tools/gen_selfhost_bundles.py -j 3`): `bundles regen: up to date (stamp hit, 163 file(s), 0.25s)`.

## Verification
- `python -m unittest discover -s tools/tests -p "test_*.py"`: `Ran 33 tests in 66.483s — OK`.
- `python tests/selfhost/bundle_common_selftest.py`: `11 + 11 checks passed`; `python tests/selfhost/bundle_common_selftest_qa.py`: `8 checks passed`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate`: `OK (827 tasks)`.
- `python .claude/skills/axiom-tasks/scripts/selftest.py`: `153/154 checks passed` (all B, C, and D/T499n checks passed; 1 pre-existing `A4-12 per-task timeout_min 400: T009 at 390 min not overdue` in test A unrelated to bundles).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (checked in `selftest.py` B copy + direct run).
- `python tools/axtest.py --list selfhost/kernel/bundles_current.test`: `selfhost/kernel/bundles_current.test` (exit 0).

## Files changed
- .claude/agents/axiom-qa.md
- .claude/skills/axiom-compiler/SKILL.md
- .claude/skills/axiom-tasks/SKILL.md
- .claude/skills/axiom-tasks/scripts/bundles.py
- .claude/skills/axiom-tasks/scripts/harness_check.py
- .claude/skills/axiom-tasks/scripts/selftest.py
- .claude/skills/axiom-tasks/scripts/taskctl.py
- .claude/skills/axiom-testing/SKILL.md
- .github/workflows/ci.yml
- .github/workflows/release.yml
- .gitignore
- CLAUDE.md
- README.md
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/bundle_common.py
- tests/selfhost/bundle_common_selftest.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/goldens/backend/qa_backend_diff_lir_a.json
- tests/selfhost/goldens/backend/qa_backend_diff_lir_b.json
- tests/selfhost/goldens/backend/qa_backend_diff_mi_mc_a.json
- tests/selfhost/goldens/backend/qa_backend_diff_mi_mc_b.json
- tests/selfhost/goldens/backend/qa_backend_unit.json
- tests/selfhost/goldens/driver/qa_driver_boundary_edges.json
- tests/selfhost/goldens/driver/qa_driver_cli_and_project.json
- tests/selfhost/goldens/driver/qa_driver_commands_a.json
- tests/selfhost/goldens/driver/qa_driver_commands_b.json
- tests/selfhost/goldens/driver/qa_driver_inspect_diff_a.json
- tests/selfhost/goldens/driver/qa_driver_inspect_diff_b.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_comptime_a.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_comptime_b.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_mir_a.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_mir_b.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_run_a.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_run_b.json
- tests/selfhost/goldens/obj_link_driver/qa_obj_link_driver_diff.json
- tests/selfhost/goldens/obj_link_driver/qa_obj_link_driver_smoke.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_build_a.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_build_b.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_diag_cap_ptr.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_diag_init.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_diag_own_a.json
- tests/selfhost/goldens/own_mir_verify/qa_own_mir_diff_diag_own_b.json
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py
- tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py
- tools/axtest.py
- tools/gen_selfhost_bundles.py
- tools/tests/test_gen_selfhost_bundles.py
- _workspaces/reports/T499n-report.md

STATUS: COMPLETE round=0
