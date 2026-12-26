# T066a Report — Public CI on `ubuntu-latest` & Linux Release Archive

## Summary
Implemented the Linux x86-64 public CI job, cross-host hash comparison job, Linux release archive job, and dual-list support in `tools/ci_hosted.py` per `ADR-0068` and `SPEC-80`:

1. **`tools/ci_hosted.py`:**
   - Supports both `tests/ci-hosted.list` (Windows) and `tests/ci-hosted-linux.list` (Linux) with the same exclusion rules and `--check` validation as T499f.
   - Added `LINUX_LIST_REL = "tests/ci-hosted-linux.list"`, `NON_LINUX_TARGET_RE`, `infer_platform(list_path, explicit=None)`, and `--platform {auto,windows,linux}` (default `auto`: infers `linux` when the list filename contains `linux`, else `windows`).
   - Kept full backward compatibility for existing callers (`exclusion(...)`, `select_ids(...)`, and `tools/tests/test_ci_hosted.py`).
   - Reported the actual list label (`list_label`) in problem messages and printed `CI-HOSTED list <label> (platform <platform>)`.
   - Note: on Linux, `tools/axtest.py` automatically loads `tests/windows-only.list` and reports matching tests as `SKIP (windows-only: ...)`.

2. **`tests/ci-hosted-linux.list`:**
   - Mirrors the structure, `always:` ids, `smoke-seed: 0`, light `selfhost/` ids, 53 `group:` entries, and 12 `exclude:` entries (> 120 s on dev machine) of `tests/ci-hosted.list`.

3. **`.github/workflows/ci.yml`:**
   - Updated `windows-x64` to also cross-build the Linux compiler via `--target x86_64-linux`, verify `build-ci/build/linux/axiomc` exists, and record its SHA-256 hex digest in `build-ci/logs/linux-axiomc.sha256` (and in `build-ci/logs/hashes.txt`).
   - Added independent `linux-x86_64` job (`runs-on: ubuntu-latest`, `timeout-minutes: 90`, no `needs:`): checks out, sets git config, sets up Python 3.12, runs `test_ci_hosted.py` and `ci_hosted.py --check --list-file tests/ci-hosted-linux.list`, bootstraps from `bootstrap/seed/axiomc-x86_64-linux.xz` with `python3 tools/build_axiomc.py --out build-ci/build --stage 3 --force`, enforces `FIXED-POINT (...) OK`, records `linux-axiomc.sha256`, generates selfhost test bundles, runs `ci_hosted.py --list-file tests/ci-hosted-linux.list --compiler build-ci/build/axiomc --out-dir build-ci/logs` (step `timeout-minutes: 60`), and uploads `ci-logs-linux-x86_64`.
   - Added `compare-linux-hash` job (`needs: [windows-x64, linux-x86_64]`): downloads both log artifacts and verifies exact equality of `linux-axiomc.sha256`.

4. **`.github/workflows/release.yml`:**
   - Added `linux-x64-release` job (`runs-on: ubuntu-latest`, `timeout-minutes: 90`, `permissions: contents: write`): bootstraps from the repository seed with `--stage 3 --force`, verifies `FIXED-POINT (...) OK`, packs deterministic `dist/axiom-${TAG}-linux-x64.tar.gz` (`axiomc`, `std/`, `LICENSE`, `NOTICE`, `README.md`) with `.sha256`, smoke-tests `Xin chào thế giới\n` through the unpacked compiler, attaches to the GitHub release, and uploads `release-logs-linux-x64`.
   - Added `|| gh release upload ... --clobber` fallback to `gh release create` on both release jobs to prevent parallel release-creation races on a fresh tag.

## Verification (in `build-snap-T066a/`, HEAD `10717f7` + only T066a changes)
- **YAML syntax:** `yaml.safe_load` succeeded for both workflows:
  - `.github/workflows/ci.yml`: `jobs=['windows-x64', 'linux-x86_64', 'compare-linux-hash']`
  - `.github/workflows/release.yml`: `jobs=['windows-x64-release', 'linux-x64-release']`
- **`tools/tests/test_ci_hosted.py -v` (Windows, snapshot):** `Ran 29 tests in 22.955s — OK (SELFTEST 29 tests, 0 failures, 0 errors)`.
- **`tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list` (Windows, snapshot):** `CI-HOSTED CHECK OK` (4264 ids, platform `linux`, predicted wall time 45.4 min at `-j 2`, bound 60 min).
- **`tools/archcheck.py` (snapshot):** `archcheck: 292 files scanned, 0 violations`.
- **WSL `tools/ci_hosted.py --check` on both lists (snapshot):**
  - `tests/ci-hosted-linux.list`: `CI-HOSTED CHECK OK` (4264 ids, platform `linux`, time bound UNVERIFIED on fresh cache).
  - `tests/ci-hosted.list`: `CI-HOSTED CHECK OK` (platform `windows`).
- **WSL stage-3 bootstrap from repository seed (snapshot):**
  - Command: `wsl --cd "/mnt/d/projects/compiler/new lang/build-snap-T066a" --exec python3 tools/build_axiomc.py --out build-ci/build --stage 3 --force`
  - `SEED-A (O1) OK`: `11526736 bytes`, `sha256=85bd73e9cdb5fb4a`, `wall=299.85s`, `peak_ws=805.1MB`
  - `STAGE2 (O1) OK`: `11526736 bytes`, `sha256=85bd73e9cdb5fb4a`, `wall=112.45s`, `peak_ws=805.5MB`
  - `STAGE3 (O1) OK`: `11526736 bytes`, `sha256=85bd73e9cdb5fb4a`, `wall=129.07s`, `peak_ws=805.4MB`
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 85bd73e9cdb5fb4a0fd340211c0fda3363f53ee5f64241fcf93f05e09fafbba4 (11526736 bytes) [seeded B==C]`
  - Total wall time: `9m12s` (exit 0).
- **WSL release archive pack + smoke test (snapshot):**
  - Packed `axiom-v0.0.0-test-linux-x64.tar.gz` (`2673097 bytes`, `sha256=e44a471e14daed9fa35a87adca044ed978ea88b77c59ff4a0e559ef1eb6b02d8`) with `tar --sort=name --mtime='UTC 1970-01-01' -czf ...` containing `axiomc`, `std`, `LICENSE`, `NOTICE`, `README.md`.
  - Unpacked and ran `Xin chào thế giới\n` via `axiomc run`: byte-exact match (`SMOKE OK: Xin chào thế giới`).
- **WSL `axtest.py` smoke on `always:` ids + `hash_native_current.test` (snapshot):**
  - Command: `python3 tools/axtest.py --compiler build-ci/build/axiomc --exclude-requires axiom0-internal --no-cache -j 2 run/str/hello.ax ui/typeck/type_unknown.ax diff/002-arithmetic.ax selfhost/kernel/hash_native_current.test`
  - Result: `WEAK-NATIVE 0`, `WINDOWS-ONLY skipped 0 (patterns 1075)`, `TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0` (43s).
- **Note on main working tree:** Two `exclude:` ids (`opt/optir_verify_bounds/strict_probe_ipa_devirt.test` and `opt/optir_verify_bounds/strict_probe_static_summary.test`) are temporarily deleted in the main tree by parallel tasks, so main-tree `ci_hosted.py --check` flags them; inside `build-snap-T066a/` (HEAD + T066a only) both lists pass cleanly.
- **Pending external step:** First hosted GitHub Actions run URL to be added to the task Log after the orchestrator pushes.

## Files changed
- .github/workflows/ci.yml
- .github/workflows/release.yml
- tests/ci-hosted-linux.list
- tools/ci_hosted.py

STATUS: COMPLETE round=0
