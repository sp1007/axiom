# T499n QA Report — Stop committing generated selfhost bundles (ADR-0054 D2)

## Audit Summary
Audited the isolated snapshot `build-snap-T499n/` (HEAD `190ee32` + 49 T499n files + 163 regenerated bundles):
1. **Forbidden paths**: 0 edits under `docs/`, `bootstrap/axiom0/`, or `.claude/settings.json`.
2. **`.gitignore` vs manifest (`tests/selfhost/generated-files.txt`)**:
   - Exact 1:1 match between the `# BEGIN SELFHOST GENERATED BUNDLES` block (164 entries: `/tests/selfhost/.bundles.stamp` + 163 manifest paths) and `tests/selfhost/generated-files.txt` (163 entries).
   - `git check-ignore --no-index` across all 5,010 files under `tests/` (excluding `__pycache__`) matched exactly the 164 expected paths (0 hand-written tests ignored, 0 `tests/selfhost/goldens/**` files ignored).
3. **Generator decoupling**:
   - All 5 golden-caching generators (`gen_backend_tests.py`, `gen_driver_tests.py`, `gen_interp_opt_tests.py`, `gen_obj_link_driver_tests.py`, `gen_own_mir_verify_tests.py`) switched from `extract_blobs_from_member` / `extract_blobs_from_bundle` to `bundle_common.load_golden_blobs` / `load_golden_ints` reading committed fixtures in `tests/selfhost/goldens/`.
   - 0 remaining `extract_blobs` / `extract_ints` references in `tests/selfhost/**/gen_*.py`.
   - `tools/gen_selfhost_bundles.py` removes previously manifested outputs before running generators (clean-state generation) and fails on empty bundles.
4. **Harness & CI integration**:
   - `taskctl.py` / `bundles.py`: delegates to `tools/gen_selfhost_bundles.py`; bundle REGATE (exit 5) removed; `untrack_ignored_bundles()` stages index-only removals via `git update-index --force-remove` while keeping working-tree files.
   - `tools/axtest.py` invokes `gen_selfhost_bundles.ensure_bundles(root)` before test discovery when selfhost/manifested tests may be selected; `tools/build_axiomc.py` does not read selfhost bundles.
   - `.github/workflows/ci.yml` and `.github/workflows/release.yml` run `python tools/gen_selfhost_bundles.py -j 3`.

## Verification Results
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499n` (recorded by `t499n-qa`): exit 0, 0 `REFUSED`, 49 staged + 163 `untrack-index`.
- `python tools/gen_selfhost_bundles.py -j 3` (in `build-snap-T499n/`): `bundles regen: up to date (stamp hit, 163 file(s), 0.48s)` (exit 0).
- `python tools/gen_selfhost_bundles.py --check -j 3` (in `build-snap-T499n/`): `bundles check: 47 generator(s), 163 file(s), 100.3s` (0 diffs, exit 0).
- `python -m unittest discover -s tools/tests -p "test_*.py"` (in `build-snap-T499n/`): `Ran 33 tests in 49.686s — OK` (exit 0).
- `python tools/ci_hosted.py --check` (in `build-snap-T499n/`): `CI-HOSTED CHECK OK` (exit 0).
- `python tools/archcheck.py` (in `build-snap-T499n/`): `archcheck: 252 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py validate` (in `build-snap-T499n/`): `OK (827 tasks)` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`:
  - In main tree (where `T499n` is in `doing/`): `HARNESS OK` (exit 0) with expected pre-accept warning `WARN 163 generated bundle(s) still tracked; T499n accept will untrack index-only`.
  - In `build-snap-T499n/` (where HEAD still has `T499n` in `todo/`): expectedly flags the 163 tracked bundles as `PROBLEM` until `taskctl accept T499n` runs `untrack_ignored_bundles()`.
- `axtest` selfhost smoke (in `build-snap-T499n/`, recorded by `t499n-qa`): `TOTAL 10 PASS 10 FAIL 0 SKIP 0 XFAIL 0` (exit 0).
- `selftest.py` (in `build-snap-T499n/`, recorded by `t499n-qa`): `153/154` (all B/C/D/T499n/T449b/T428d cases PASS; only pre-existing A4-12 overdue flake).

## Files changed
Files changed: (none)

VERDICT: PASS round=0
