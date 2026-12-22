# Full run 9 — Tier 1 (`non-selfhost`)

- **HEAD**: `09abd63b` (`doing/` empty)
- **Date**: 2026-12-06
- **Runner**: `fullrun-9`

## 1. Stage-3 Fixed-Point Build
Command:
```powershell
python tools/build_axiomc.py --out build --stage 3
```
Result: **PASS**
- `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == c756fc378bce6f167b30450fb46a80224dce8c4ad992016127b62adcf04e9003` (`10236416` bytes)
- `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke program(s) (`O1`, incl. `Xin chào thế giới`)
- `BUILD-AXIOMC OK`: `build/axiomc2.exe` (`build/axiomc.exe`)

## 2. Tier-1 Non-Selfhost `axtest.py` Sweep
ID list: `python .claude/skills/axiom-tasks/scripts/fullrun.py non-selfhost-ids _workspaces/artifacts/fullrun-9-ids.txt` (3586 IDs).

Command:
```powershell
python -u tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --id-file _workspaces/artifacts/fullrun-9-ids.txt --gate --baseline _workspaces/baseline-failures.txt --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" -j 4
```
Totals:
- **TOTAL**: `7702`
- **PASS**: `7515`
- **FAIL**: `2` (`--gate` exited with code `1`)
- **SKIP**: `185`
- **XFAIL**: `0`
- **Cache**: `CACHED 1206 HITS 519 MISS 1912 UNCACHEABLE 1155 STORED 1819 dep_source=exact` (`VERIFY-SAMPLE seed=630387736 n=26 of 519 hits`, `CACHE-REJECTED origin-local=10`, `WEAK-NATIVE 131`)

### Failures & Baseline Comparison
- `_workspaces/baseline-failures.txt`: `0` active baseline IDs.
- **NEW FAILURES**: `link/extern_method_name_clash/bind_shutdown_vs_methods.ax` (`[native]` and `[native-O1]` both `CRASH: program died with status 3221225477` / `0xC0000005`).
- Standalone verification (`-j 1`):
  `python -u tools/axtest.py --compiler build/axiomc2.exe --build-dir build --filter link/extern_method_name_clash/bind_shutdown_vs_methods.ax -j 1`
  → `TOTAL 2 PASS 0 FAIL 2 SKIP 0 XFAIL 0` (reproduces deterministically, not a `-j 4` contention flake).
- **Important working-tree note (`git status -u --short tests/`)**:
  - `?? tests/link/extern_method_name_clash/bind_shutdown_vs_methods.ax` — untracked leftover file in `tests/` (not part of `HEAD 09abd63b`; left untouched per instructions).
  - ` M tests/selfhost/generated-files.txt`
- **Tracked `HEAD 09abd63b` regressions**: `0 regressions` across all committed Tier-1 non-selfhost tests (`7515 PASS`, `185 SKIP`, `0 XFAIL`).

## 3. Hygiene Checks
- `python tools/archcheck.py`: **PASS** (`256 files scanned, 0 violations`, exit `0`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: **PASS** (`HARNESS OK`, exit `0`; optional warning: `guard.py` not enabled in `.claude/settings.json`)
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: **PASS** (`requirements: 32309`, `gaps: 0`, `COVERAGE OK`, exit `0`)
- `python tools/ci_hosted.py --check`: **PASS** (`3095 ids`, `predicted wall time 34.4 min at -j 2`, `CI-HOSTED CHECK OK`, exit `0`)

## Verdict
Committed `HEAD 09abd63b` has **0 regressions** on Tier-1 `non-selfhost`; the only failing ID (`link/extern_method_name_clash/bind_shutdown_vs_methods.ax`, 2 crashes) is an untracked leftover file in `tests/`.
