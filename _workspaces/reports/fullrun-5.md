# Fullrun-5 — Periodic Tier-1 Sweep (`non-selfhost`)

- **Commit:** `61bf135201add129ed3607d2873b1e59ccbfa61c` (`61bf1352`)
- **Previous fullrun:** `10154138` (`fullrun-4`, 5 regressions — all 4 P0 fix tasks `T423i`, `T498i`, `T498j`, `T539` now landed)
- **Previous clean fullrun:** `3b705825` (`fullrun-3`, commit `096fe966`)
- **Mode:** `non-selfhost` (Tier 1: all non-selfhost tests + `selfhost/bundles_current.test`, 2,840 IDs)
- **Worktree:** `build-snap-fullrun-5/` (detached at `61bf1352`, clean)
- **Compiler:** `build-snap-fullrun-5/build/axiomc2.exe`
  - **Build:** `BUILD-AXIOMC OK` (Fixed-point O1 `sha256(axiomc2_O1) == sha256(axiomc3_O1)`, Stage0-guard OK on 6 smoke programs)
  - **Size:** `8687104` bytes
  - **SHA-256:** `e3e39aba18d21b40a5daffd9c5f7f79c090271f7504155c1240b2f958b549558`
- **Baseline:** `_workspaces/baseline-failures.txt` (0 active entries)
- **Artifacts:**
  - ID list: `_workspaces/artifacts/fullrun-5-ids.txt` (2,840 IDs)
  - JSON results: `_workspaces/artifacts/fullrun-5.json`

## Summary Counts

- **Suite total:** `TOTAL 6161 PASS 6128 FAIL 0 SKIP 26 XFAIL 7` (`xpass=0`, `crash=0`, `timeout=0`, `weak_native=131`, `cached=55`)
- **Baseline check:** `BASELINE OK` (`new_failures: []`, `now_passing: []`)
- **Failing IDs (outside baseline):** `0`
- **Cache summary:**
  - `CACHED 55 HITS 57 MISS 2135 UNCACHEABLE 648 STORED 2054 dep_source=exact`
  - `VERIFY-SAMPLE seed=703783736 n=20 of 57 hits`
  - **`CACHE-MISMATCH`:** `0` (`mismatch: []`)
- **Timeouts:** `0` (no tests needed `--timeout-scale 6` re-run)
- **`archcheck.py`:** `archcheck: 232 files scanned, 0 violations` (exit 0)
- **`harness_check.py`:** `HARNESS OK` (exit 0; optional PreToolUse guard hook warning only)

## Verification of `fullrun-4` Regression IDs

All 5 failing IDs (`7` mode results) from `fullrun-4` are now **PASS**:

| Test ID | Mode(s) | Result | Fixed By | Notes |
|---|---|---|---|---|
| `conformance/stress/f001.ax` | `interp`, `native`, `native-O1` | **PASS** (3/3) | `T498i` (`0107fecf`) | Fresh run (57 ms / 51 ms / 59 ms) |
| `conformance/stress/f002.ax` | `ui` | **PASS** | `T498i` (`0107fecf`) | Fresh run (50 ms) |
| `link/dll/gnu_ld_run.test` | `exec` | **PASS** | `T423i` (`ae9a5e4c`) | Fresh run (102,900 ms) |
| `ui/backend_ice/sat_u128_emit_mc.test` | `exec` | **PASS** | `T498j` (`c9e00e22`) | Fresh run (10 ms) |
| `ui/method/inherent_methods_err.ax` | `ui` | **PASS** | `T539` (`61bf1352`) | Cache hit in sweep; additionally spot-verified fresh with `--no-cache` (`PASS`, `TOTAL 1 PASS 1 FAIL 0`) |

## Commit Range Since `fullrun-4` (`10154138..61bf1352`)

- `61bf1352` T539: Fix — fullrun-4 R4 ordinary non-address integer type mismatch to `view<T>`/`*Cap` hijacked by `AX_SEC_CAPABILITY_FORGERY` (`Point.sum(10)`)
- `c9e00e22` T498j: Fix — fullrun-4 R3 `ui/backend_ice/sat_u128_emit_mc.test` RBP displacement after T498h 8B `sret` slot shrink
- `0107fecf` T498i: Fix — fullrun-4 R1 `conformance/stress/f001.ax` and `f002.ax` declare immutable `let p` before taking `mut_view(p.x)`
- `ae9a5e4c` T423i: Fix — fullrun-4 R2 `link/dll/gnu_ld_run.test` cross-linking `--emit=obj` tests that call `std.core.host.*` intrinsics
- `e4af877c` T423c: Fix — a generic fn called without type arguments inside a closure body fails with `AX_TYPE_UNKNOWN` (`g(1i64)` in `|| -> i64 { .. }`)
- `4ab65154` arch: triage fullrun-4 regressions — file T498i, T423i, T498j, T539

FULLRUN_VERDICT: CLEAN
