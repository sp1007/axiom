# T499f Report — Public CI on GitHub Actions (ADR-0054 D1)

## Summary
Configured public GitHub Actions CI (`.github/workflows/ci.yml`), tagged Windows x64 release workflow (`.github/workflows/release.yml`), deterministic hosted test subset (`tests/ci-hosted.list`), runner/validator (`tools/ci_hosted.py` + `tools/tests/test_ci_hosted.py`), and `README.md` CI badge + "Continuous integration" section.

During local dry-run verification in `build-snap-T499f/`, two issues were identified and resolved:
1. Four tests recorded above the 120 s `--heavy-s` threshold (`opt/optir_verify_bounds/strict_probe_ipa_devirt.test` at 415 s, `run/opt_bce/opt_bce_engine.test` at 126 s, `run/opt_loops/opt_loops_engine.test` at 128 s, `run/pkg_resolver/pkg_resolver.test` at 120 s) were added to `exclude:` in `tests/ci-hosted.list`.
2. Five `conformance/p11/e11_6_async_io/*.ax` tests write scratch files under `build/` relative to repo root, which did not exist when `build_axiomc.py --out build-ci/build` was used on a fresh checkout; `tools/ci_hosted.py` now ensures `(root / "build").mkdir(exist_ok=True)` before invoking `axtest.py`.

## Verification (in `build-snap-T499f/`, after final edits)
- **Unit tests** (`python tools/tests/test_ci_hosted.py`): `SELFTEST 29 tests, 0 failures, 0 errors` (16.672 s).
- **Subset check** (`python tools/ci_hosted.py --check`): `CI-HOSTED CHECK OK` — 3065 ids selected (3 `always:`, 3 `id:`, 53 `group:`, `smoke-seed: 0`), predicted wall time 26.6 min at `-j 2` (bound 60 min).
- **Dry run** (`python tools/ci_hosted.py --dry-run`): `DRY_RUN_IDS= 3065 PERF= 0`, 0 `perf/**` ids, 0 `_workspaces/baseline-failures.txt` ids.
- **Workflow YAML parse**: `yaml.safe_load` on `.github/workflows/ci.yml` and `.github/workflows/release.yml` -> `YAML OK`; pinned major action versions only (`actions/checkout@v4`, `msys2/setup-msys2@v2`, `actions/setup-python@v5`, `actions/upload-artifact@v4`); no secret other than `GITHUB_TOKEN`.
- **Local dry-run bootstrap** (`python tools/build_axiomc.py --out build-ci/build --root . --stage 3 --force`):
  - Exit: `0`, wall time: **911.4 s (15.2 min)**
  - Fixed-point check: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == f646e4754c93d6f5d0fb122a960f0254e86c15d6ec3b143f53e682004e7a9cf1`
- **Local dry-run hosted subset** (`python tools/ci_hosted.py --compiler build-ci/build/axiomc.exe --out-dir build-ci/logs`, with `build/` initially removed):
  - Exit: `0`, wall time: **1844.3 s (30.7 min)**
  - `axtest.py`: `TOTAL 6667 PASS 6553 FAIL 0 SKIP 114 XFAIL 0` (30.7 min)
  - `tools/archcheck.py`: `archcheck: 252 files scanned, 0 violations` (2.7 s)
- **Projected hosted time**: Local combined wall time is 45.9 min (15.2 min bootstrap + 30.7 min subset). Scaling ~2x for 4-vCPU `windows-latest` gives **~92 min**, well within the 120 min target and 240 min `timeout-minutes`.

## Files changed
- `.github/workflows/ci.yml`
- `.github/workflows/release.yml`
- `tests/ci-hosted.list`
- `tools/ci_hosted.py`
- `tools/tests/test_ci_hosted.py`
- `README.md`

## Status
STATUS: COMPLETE round=0


## Hosted CI Run Log
- **First hosted CI run (2026-12-04, `windows-latest`, `T499f` acceptance)**:
  - `ci_hosted.py` duration: `24.6 min` (`axtest` `TOTAL 6667 PASS 6552 FAIL 1 SKIP 114 XFAIL 0`, `archcheck` `1.2 s`, `252 files, 0 violations`).
  - Single failure: `CRASH conformance/p11/e11_5_executors/fiber_switch_conformance.ax [native-O1]: axiom0 build died with status 3221225477 (0xC0000005)`.
  - Follow-up fix task filed: **`T549a`** (`_workspaces/tasks/todo/T549a-fix-ci-fiber-switch-conformance-o1-crash.md`, priority 15).
