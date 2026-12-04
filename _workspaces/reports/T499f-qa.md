# T499f QA Report — Round 0

## Audit Summary
- **Scope & Acceptance**:
  - `.github/workflows/ci.yml`: triggers (`push: branches: [main]`, `pull_request`, `workflow_dispatch`), `runs-on: windows-latest`, `timeout-minutes: 240`, `concurrency: { group: ci-${{ github.ref }}, cancel-in-progress: true }`, `permissions: contents: read`, pinned major action versions (`actions/checkout@v4`, `msys2/setup-msys2@v2`, `actions/setup-python@v5`, `actions/upload-artifact@v4`), `GITHUB_TOKEN` only. Runs `python tools/build_axiomc.py --out build-ci/build --stage 3 --force` and gates on `FIXED-POINT \(.*\) OK`, runs `python tools/ci_hosted.py --compiler build-ci/build/axiomc.exe --out-dir build-ci/logs`, uploads `build-ci/logs/` with `if: always()`.
  - `.github/workflows/release.yml`: triggers on `push: tags: ["v*"]`, repeats the `--stage 3 --force` bootstrap + `FIXED-POINT \(.*\) OK` check, packs `axiom-${TAG}-windows-x64.zip` (`axiomc.exe`, `std`, `LICENSE`, `NOTICE`, `README.md`), smoke-tests the unpacked compiler, and creates/uploads the release asset with `permissions: contents: write` scoped to `windows-x64-release` and `GH_TOKEN: ${{ secrets.GITHUB_TOKEN }}`.
  - `tests/ci-hosted.list`: includes all 3 `always:` IDs from `tests/smoke.list`, `smoke-seed: 0`, 3 light `selfhost/` IDs from the smoke pool, and 53 `group:` entries (including `run`, `ui`, `diff`, `mir`, `lex`). Predicted wall time at `-j 2`: 27.6 min (<= 60 min bound); 0 `perf/**` and 0 `_workspaces/baseline-failures.txt` IDs.
  - `tools/ci_hosted.py` & `tools/tests/test_ci_hosted.py`: excludes `perf/**`, baseline IDs, heavy `selfhost/` bundles, `exclude:` heavy IDs (>120 s), `requires: axiom0-internal`, non-Windows targets, and GNU ld/gcc/clang/objdump/WSL/QEMU tests; ensures `build/` exists; runs `axtest.py -j 2 --timeout-scale 3.0 --no-cache` and `tools/archcheck.py`.
  - `README.md`: CI badge at top (`[![CI](...)]`) and `## Continuous integration` section accurately describing the hosted job, local Tier-1/Tier-2 full runs, and `Release` workflow.
  - Dry-run artifacts in `build-snap-T499f/`: `build-ci/build/axiomc2.exe` SHA256 `f646e4754c93d6f5d0fb122a960f0254e86c15d6ec3b143f53e682004e7a9cf1` matches `build-ci/logs/bootstrap.log` (`FIXED-POINT (O1) OK`); `build-ci/logs/axtest.log` records `TOTAL 6667 PASS 6553 FAIL 0 SKIP 114 XFAIL 0`; `build-ci/logs/archcheck.log` records `archcheck: 252 files scanned, 0 violations`.
  - Out-of-scope check: `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499f` lists only the 7 staged files (`0` `REFUSED`).

## Independent Verification (in `build-snap-T499f/`)
- **Workflow YAML parse** (`yaml.safe_load` on `.github/workflows/ci.yml` and `.github/workflows/release.yml`): `YAML OK`.
- **Unit tests** (`python tools/tests/test_ci_hosted.py`): `Ran 29 tests in 26.534s`, `SELFTEST 29 tests, 0 failures, 0 errors`.
- **List validation** (`python tools/ci_hosted.py --check`): `CI-HOSTED CHECK OK` (3065 ids, predicted wall time 27.6 min at `-j 2`, bound 60 min).
- **Dry-run postcondition** (`python tools/ci_hosted.py --dry-run`): `DRY_RUN_IDS=3065 PERF=0 BASELINE=0`.
- **Live mutation spot-proof** (in `build-snap-T499f/tests/ci-hosted.list`): appending `id: perf/qa_mutation_probe.ax` caused `python tools/ci_hosted.py --check` to fail (`MUTATION_EXIT=1`, `CI-HOSTED CHECK FAILED (1 problem(s))`); restoring the file returned `CI-HOSTED CHECK OK` (`exit=0`).
- **Taskgate** (`python tools/taskgate.py --task T499f --compiler build-ci/build/axiomc2.exe --build-dir build-ci/build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T499f.json`): `TASKGATE T499f exit=0`, `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`, `archcheck: 252 files scanned, 0 violations`, `smoke-check (tests/smoke.list): OK`, `BASELINE OK`.
- **Harness check** (main repo root, `python .claude/skills/axiom-tasks/scripts/harness_check.py`): `HARNESS OK`.

## Files changed
- (none)

## Verdict
VERDICT: PASS round=0
