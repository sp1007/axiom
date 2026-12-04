---
id: T499f
title: E12.6 — Public CI on GitHub Actions (windows-latest bootstrap + fixed point + hosted subset), release on tags, README badge
phase: P12-numeric-floating-point-simd
owner: axiom-qa
reviewer: axiom-architect
model: sonnet
gate_model: sonnet
depends: []
priority: 145
status: done
attempts: 1
paths: [.github/workflows, tests/ci-hosted.list, tools/ci_hosted.py, tools/tests/test_ci_hosted.py]
locks: [README.md]
spec: [spec/decisions/ADR-0054-external-review-remediation.md, spec/ROADMAP.md]
covers: []
started: 2026-12-04 01:11:03
finished: 2026-12-04 08:48:20
---
# T499f — Public CI (ADR-0054 D1)

## Goal
The public repo shows a green CI badge backed by a GitHub Actions run that anyone can inspect: axiom0 → axiomc bootstrap
with the Stage-2 = Stage-3 fixed point, and a fixed deterministic test subset that finishes well inside the 6 h hosted
job limit. Tags `v*` publish a Windows x64 archive.

## Scope
1. `.github/workflows/ci.yml` — triggers: push to `main`, `pull_request`, `workflow_dispatch`; `runs-on: windows-latest`;
   `timeout-minutes: 240`; `concurrency: { group: ci-${{ github.ref }}, cancel-in-progress: true }`;
   `permissions: contents: read`. Steps: `actions/checkout@v4`, `msys2/setup-msys2@v2` (ucrt64: gcc, cmake, ninja),
   `actions/setup-python@v5` (3.12), then:
   - `python tools/build_axiomc.py --out build-ci/build --stage 3 --force` (full chain axiom0, Stage-1, Stage-2,
     Stage-3). `--stage 3` is required: the default `--stage 2` never builds Stage-3 and `--force` disables the seeded
     B==C check. The step fails unless the output contains `FIXED-POINT (` … `) OK` from `tools/bootstrap.py`
     (grep the log; do not re-implement the bootstrap);
   - `python tools/ci_hosted.py --compiler build-ci/build/axiomc.exe` which runs the subset below;
   - `actions/upload-artifact@v4` (`if: always()`) of the bootstrap logs, the axtest output and the hashes.
2. `tests/ci-hosted.list` — the hosted subset, same line format as `tests/smoke.list` (`always: <id>`, `group: <dir>`):
   every `always:` id of `tests/smoke.list`; the smoke draw with `--seed 0`; whole groups chosen for value per minute
   (at least `run/basic`, `run/str`, `ui/typeck`, `diff`, `mir`, `lex`, plus the light selfhost ids of the smoke pool).
   Size it with the local `durations.json` so the predicted wall time at `-j 2 --timeout-scale 3` is ≤ 60 min. Budget for
   the whole job: ≤ 120 min target (local Stage-1/2/3 alone ≈ 19 min; the hosted runner is slower).
3. `tools/ci_hosted.py` — reads the list, expands groups through `axtest.py --list`, removes by rule `perf/**`, every id
   in `_workspaces/baseline-failures.txt`, heavy selfhost bundles (as smoke.list classifies them) and ids that need GNU
   ld / WSL / QEMU, then runs `axtest.py -j 2 --timeout-scale 3 --no-cache` on the result plus `tools/archcheck.py`.
   `--check` validates the list (ids exist, no excluded id, predicted time bound) and exits; `--dry-run` prints the ids.
   Unit test in `tools/tests/test_ci_hosted.py`.
4. `.github/workflows/release.yml` — on `push: tags: ['v*']`: same bootstrap, then zip
   `axiom-<tag>-windows-x64.zip` (`axiomc.exe`, `std/`, `LICENSE`, `NOTICE`, `README.md`) and attach it to the release
   (`gh release create`/`upload` with `GITHUB_TOKEN`; `permissions: contents: write` on that job only).
5. README: CI badge at the top and a "Continuous integration" paragraph saying exactly what the hosted job runs and that
   the full suite (Tier-1/Tier-2 full runs) runs locally.

## Acceptance
- `python tools/ci_hosted.py --check` passes; `--dry-run` lists no `perf/**` id and no baseline id.
- Local dry run of the same commands as the workflow (`build_axiomc.py --stage 3 --force` printing `FIXED-POINT ... OK`
  + `ci_hosted.py`) passes on the dev machine; record the measured wall time of each step in the report (bootstrap and
  subset separately) and the projected hosted time; if the projection exceeds 120 min, shrink the list (never below
  the `always:` ids) and say so.
- Both workflow files parse (`python -c "import yaml"` if available, else review); pinned major versions only; no secret
  other than `GITHUB_TOKEN`.
- The orchestrator pushes after accept; the first hosted run's URL and duration are recorded by the next tick in the
  report's Log (a hosted failure becomes a fix task for this area, never a weakened list).

## Out of scope
Linux and qemu jobs (T066a, T680a). Running the full suite or `tests/selfhost/**` heavy bundles on a hosted runner.
Changing `tools/ci.ps1` / `tools/ci.sh`. Self-hosted runners.

## Notes
- If T499n has landed (bundles no longer committed), add a `python tools/gen_selfhost_bundles.py` step before the tests;
  otherwise T499n adds it (it depends on this task and locks the workflow).
- The axtest durations come from the local cache directory; the hosted machine is slower (4 vCPU), hence
  `--timeout-scale 3` and the 60 min prediction bound.

## Log
- 2026-12-04 01:11:03 started (attempt 1) 
- 2026-12-04 08:48:20 accepted by QA -> done
