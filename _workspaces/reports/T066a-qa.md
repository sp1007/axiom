# T066a QA Report

## Round 0

Reviewer: `axiom-architect` (acting as gate because `T066a` is owned by `axiom-qa`).
Snapshot tested: `build-snap-T066a/` (HEAD `10717f7` + T066a changes only).
No files in the main working tree were built or edited.

### 1. Change-set hygiene (`taskctl.py changes T066a`)
Command (repo root):
```
python .claude/skills/axiom-tasks/scripts/taskctl.py changes T066a
```
Result: exit 0, no `REFUSED` lines. Staged set:
- `.github/workflows/ci.yml`
- `.github/workflows/release.yml`
- `_workspaces/reports/T066a-report.md`
- `tests/ci-hosted-linux.list`
- `tools/ci_hosted.py`

### 2. Workflow YAML & adversarial cross-build parity audit
YAML syntax check:
```
python -c "import yaml; [print(p, list(yaml.safe_load(open(p))['jobs'].keys())) for p in ['build-snap-T066a/.github/workflows/ci.yml', 'build-snap-T066a/.github/workflows/release.yml']]"
```
Output:
- `build-snap-T066a/.github/workflows/ci.yml ['windows-x64', 'linux-x86_64', 'compare-linux-hash']`
- `build-snap-T066a/.github/workflows/release.yml ['windows-x64-release', 'linux-x64-release']`

Checks:
- **`.github/workflows/ci.yml`**:
  - `linux-x86_64` runs independently on `ubuntu-latest` (`timeout-minutes: 90`, no `needs:`), builds from the repository seed with `python3 tools/build_axiomc.py --out build-ci/build --stage 3 --force`, enforces `FIXED-POINT \(.*\) OK`, records `linux-axiomc.sha256`, generates selfhost bundles, runs `tools/ci_hosted.py --list-file tests/ci-hosted-linux.list --compiler build-ci/build/axiomc --out-dir build-ci/logs` (step `timeout-minutes: 60`), and uploads `ci-logs-linux-x86_64`.
  - `windows-x64` passes `--target x86_64-linux` to `tools/build_axiomc.py --out build-ci/build --stage 3 --force`, verifies `build-ci/build/linux/axiomc`, and records `linux-axiomc.sha256`.
  - `compare-linux-hash` (`needs: [windows-x64, linux-x86_64]`) downloads both log artifacts and enforces exact SHA-256 equality.
  - **Adversarial flag-parity check (`tools/build_axiomc.py` + `tools/bootstrap.py`)**: both Windows cross-build (`--target x86_64-linux`) and Linux native `--stage 3 --force` default to `--opt O1`, `stack_reserve=DEFAULT_STACK_RESERVE`, `clean_bootstrap_env()`, `SOURCE_DATE_EPOCH=0`, and `load_bundle_text(root, "x86_64-linux")`. No flag or optimization-level mismatch between the two hosts.
- **`.github/workflows/release.yml`**:
  - `linux-x64-release` runs on `ubuntu-latest` (`timeout-minutes: 90`, `permissions: contents: write`), bootstraps with `--stage 3 --force`, enforces `FIXED-POINT \(.*\) OK`, sets `chmod 0755 dist/stage/axiomc`, packs deterministic `axiom-${TAG}-linux-x64.tar.gz` (`tar --sort=name --mtime='UTC 1970-01-01'`) with `axiomc`, `std`, `LICENSE`, `NOTICE`, `README.md`, writes `.sha256`, and smoke-tests `Xin chào thế giới\n` through the unpacked compiler.
  - Both `windows-x64-release` and `linux-x64-release` guard against parallel `gh release create` races on a fresh tag with `|| gh release upload "$TAG" ... --clobber`.

### 3. `tools/ci_hosted.py` & `tests/ci-hosted-linux.list` (Windows & WSL)
- **Windows (`build-snap-T066a/`)**:
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list`: `CI-HOSTED CHECK OK` (`4264` ids, platform `linux`, predicted wall time `45.4 min` at `-j 2`, bound `60 min`).
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted.list`: `CI-HOSTED CHECK OK`.
  - `python tools/tests/test_ci_hosted.py`: `Ran 29 tests in 13.665s — OK (SELFTEST 29 tests, 0 failures, 0 errors)`.
- **WSL (`build-snap-T066a/`)**:
  - `python3 tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list`: `CI-HOSTED CHECK OK` (`4264` ids, platform `linux`, time bound UNVERIFIED on fresh cache).
  - `python3 tools/ci_hosted.py --check --list-file tests/ci-hosted.list`: `CI-HOSTED CHECK OK`.
  - `python3 tools/tests/test_ci_hosted.py`: `Ran 29 tests in 123.874s — OK (SELFTEST 29 tests, 0 failures, 0 errors)`.
- Verified snapshot Linux compiler `build-ci/build/axiomc`: `11526736 bytes`, `sha256=85bd73e9cdb5fb4a0fd340211c0fda3363f53ee5f64241fcf93f05e09fafbba4`.

### 4. `taskgate.py` in WSL (`build-snap-T066a/`)
Because `git` inside WSL cannot resolve the Windows gitdir file in `build-snap-T066a/.git`, `--changed` was passed with T066a's 4 changed paths:
```
wsl --cd "/mnt/d/projects/compiler/new lang/build-snap-T066a" --exec python3 tools/taskgate.py --task T066a --changed "@/mnt/c/Users/sp/.gemini/antigravity/brain/514c29f6-b306-43f5-8b9f-07ae2e153fa7/scratch/t066a-changed.txt" --compiler build-ci/build/axiomc --build-dir build-ci/build --exclude-requires axiom0-internal -j 2 --cache-dir "/mnt/d/projects/compiler/new lang/_workspaces/artifacts/compiler-cache" --json-out _workspaces/artifacts/taskgate-T066a.json
```
Result: **exit 0** (`175.5 s`, axtest `81.7 s`).

### taskgate T066a (`tools/taskgate.py`), compiler `/mnt/d/projects/compiler/new lang/build-snap-T066a/build-ci/build/axiomc`

- root `/mnt/d/projects/compiler/new lang/build-snap-T066a`, HEAD `?`, compiler `/mnt/d/projects/compiler/new lang/build-snap-T066a/build-ci/build/axiomc`, `-j 2` (explicit upper bound)
- memory budget 5.6 GB (0.8 x 7.0 GB available at start); peak reserved 2.0 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 4 file(s) (`t066a-changed.txt`)
  - `.github/workflows/ci.yml`
  - `.github/workflows/release.yml`
  - `tests/ci-hosted-linux.list`
  - `tools/ci_hosted.py`
- planned: 38 ids (own 0, affected 0, smoke 38; deduplicated), 1 under selfhost/; ETA <= 1m04s at -j 2 (history for 35 of 38 ids)
- wall time: 175.5 s (axtest 81.7 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| smoke | 38 | 61 | 56 | 0 | 5 | 0 | 0 |
| **total (dedup)** | 38 | 61 | 56 | 0 | 5 | 0 | 0 |

Skipped (5, all `windows-only`):
- `obj/determinism/string_symbols.test`
- `fmt/if_comptime/if_comptime.test`
- `ffi/win64_abi_oracle/win64_layout_offsetof.test`
- `link/lib/coff_lib.test`
- `tools/build_axiomc_fallback/stage1_failure_is_not_a_seed_failure.test`

- Affected-set derivation: no-op `tests/ci-hosted-linux.list`; unmatched `.github/workflows/ci.yml`, `.github/workflows/release.yml`, `tools/ci_hosted.py`.
- Smoke: seed=3237370635.
- Cache: `CACHED 0, miss 26, uncacheable 12, stored 26, dep_source exact`.
- `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`.
- `BASELINE OK`; failing ids: none.
- `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`.
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 64 s`.
- `memgate: not run (the change set touches neither compiler/ nor std/)`.
- `axtest: TOTAL 61 PASS 56 FAIL 0 SKIP 5 XFAIL 0 (exit 0)`.

### Findings
None blocking.

### Notes / Follow-ups
- `tools/ci_hosted.py`: `NON_LINUX_TARGET_RE` uses `\b` word boundaries, so a hypothetical target spelling like `pe64` or `x86_64_windows` would not match. Currently no `// target:` or `# target:` directives exist in `tests/`, and `tests/windows-only.list` handles the real skips on Linux; consider tightening the regex if `target:` directives are introduced.
- First hosted GitHub Actions run URL should be appended to the task `Log` after the orchestrator pushes.

## Files changed
(none)

VERDICT: PASS round=0
