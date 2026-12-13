# T514i QA Gate Report

## Round 0

### 1. Scope, Hygiene, and Freeze Checks
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514i` (re-run after QA test extension): exit `0`, 0 `REFUSED` lines, stages exactly the 7 files in `paths:` plus `_workspaces/reports/T514i-report.md`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit `0`; no `bootstrap/axiom0` edits).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T514i`: refreshed cleanly at `HEAD 299a1d8 + 8 changed, 0 deleted file(s) of T514i`; bundles regenerated (`47 generator(s), 163 file(s), 27.4s`, exit `0`).
- Grep for stale `39` pins (`EXPLAIN_REGISTRY_COUNT|entries=39|== 39u32`) across `tests/**/*.ax`, `tests/**/*.ax.in`, `tests/**/*.py` inside `build-snap-T514i`: 0 matches.

### 2. Fixed-Point & Acceptance Criteria Verification
- Fixed-point stage-2 / stage-3 binaries in `build-snap-T514i/build` (no commits between `8a56ab7` and `299a1d8` touched `compiler/` or `bootstrap/axiom0/`):
  - `Get-FileHash build\axiomc2.exe, build\axiomc3.exe -Algorithm SHA256`: both `851B5B3ED68C2337717EC6BD1A260C427D26357ECED29AAD4319837644046696` (11,210,240 bytes), matching `FIXED-POINT (O1) OK`.
- Spec check (`compiler/diag/explain/mod.ax:637-647` vs `spec/SPEC-52-freestanding-runtime-composition.md`, `spec/invariants.md`, `spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md`, `compiler/diag/code.ax`):
  - Code `AX_CAP_DMA_ACTIVE_CONFLICT` (id `324u32`), area `CAP`, severity `error`, rules `SPEC-52 AXS-FRE-005` and `SPEC-52 AXS-FRE-050`, invariant `INV-FRE-003` (verified at `spec/invariants.md:768`), related code `AX_MOVE_USE_AFTER_MOVE`.
  - Erroneous example includes `//~ error: AX_CAP_DMA_ACTIVE_CONFLICT`; canonical fix uses `=` bindings, `.` paths, `start_transfer`, `wait_complete`, and `as_mut_view`.
  - `EXPLAIN_REGISTRY_COUNT` raised `39u32` → `40u32`; all three probe pins (`diag_ux2_probe.ax.in`, `qa_t497_probe.ax.in`, `e19_4_diagnostics_ai_probe.ax.in`), both Python oracle stdout pins (`diag_ux2_oracle.py`, `e19_4_diagnostics_ai_oracle.py`), and `tests/conformance/p19/e19_4_diagnostics_ai/README.md` updated to `40`.
- Explicit `run/diag_code_names` check inside `build-snap-T514i`:
  - `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 run/diag_code_names`: `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.

### 3. QA Boundary Cross-Check & Adversarial Test Added
Extended `tests/run/diag_ux2/qa_t497_probe.ax.in` (executed under `--interp`, native `-O0`, and native `-O1` with exact stdout comparison via `qa_t497_oracle.py`) to additionally verify:
1. Cross-seam agreement between `compiler.diag.code` (`AX_CAP_DMA_ACTIVE_CONFLICT == 324u32`, `diag_code_name`), `compiler.diag.format` (`diag_buf_push_code_name`), and `compiler.diag.explain` (`explain_lookup_code`).
2. Registry uniqueness: `AX_CAP_DMA_ACTIVE_CONFLICT` appears exactly once across `0..40` and `explain_get_entry(40)` is empty; exact field check for `area`, `severity`, `spec_rule_0`, `spec_rule_1`, `invariant_0`, `related_code_0`.
3. `explain_cmd_execute` with `AX_CAP_DMA_ACTIVE_CONFLICT --json` (exit `0`, JSON contains code, area `CAP`, `INV-FRE-003`) and `--list --area CAP --json` (exit `0`, lists `AX_CAP_DMA_ACTIVE_CONFLICT`).
4. Negative edge case: passing numeric `"324"` to `explain_cmd_execute` cleanly returns exit `2` with `AX_DRIVER_USAGE` on stderr (consistent with the registry's canonical-name + alias design; no crash or wrong-entry match).

### 4. Native-Evidence Spot-Proof
In `build-snap-T514i` only, mutated `tests/run/diag_ux2/qa_t497_probe.ax.in` (`total == 40u32` → `total == 39u32`) and ran:
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache run/diag_ux2/qa_t497_code.test` → **FAIL** (`exit 1`, `count_ok=false`).
- Restored `qa_t497_probe.ax.in` and re-ran the same command → **PASS** (`TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`). All three probes (`diag_ux2.test`, `qa_t497_code.test`, `e19_4_diagnostics_ai_oracle.test`) compare exact stdout bytes and exit code `0` across `--interp`, `-O0`, and `-O1`.

### 5. `taskgate.py` Output (inside `build-snap-T514i`)
Command:
```
python tools/taskgate.py --task T514i --compiler build/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T514i.json
```

### taskgate T514i (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T514i`, HEAD `299a1d84530d`, compiler `D:/projects/compiler/new lang/build-snap-T514i/build/axiomc2.exe`, `-j 2`
- change set: 8 file(s) (working tree of build-snap-T514i vs HEAD)
  - `_workspaces/reports/T514i-report.md`
  - `compiler/diag/explain/mod.ax`
  - `tests/conformance/p19/e19_4_diagnostics_ai/README.md`
  - `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_oracle.py`
  - `tests/conformance/p19/e19_4_diagnostics_ai/e19_4_diagnostics_ai_probe.ax.in`
  - `tests/run/diag_ux2/diag_ux2_oracle.py`
  - `tests/run/diag_ux2/diag_ux2_probe.ax.in`
  - `tests/run/diag_ux2/qa_t497_probe.ax.in`
- planned: 100 ids (own 0, affected 64, smoke 36; deduplicated), 5 under selfhost/; ETA <= 2m12s at -j 2
- wall time: 286.6 s (axtest 264.1 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 64 | 84 | 83 | 0 | 1 | 0 | 0 |
| smoke | 36 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 100 | 143 | 142 | 0 | 1 | 0 | 0 |

Skipped (1):
- requires axiom0-internal (excluded for this compiler): `unit/diag/diag_unit.test` []

Counts per group:
- `conformance`: 6 (0 failing; affected, smoke)
- `run`: 7 (0 failing; affected, smoke)
- `selfhost`: 5 (0 failing; affected, smoke)
- `ui`: 51 (0 failing; affected, smoke)
- `unit`: 2 (0 failing; affected, smoke)
- 28 other smoke groups (`abi`, `build_native`, `diff`×2, `driver`, `encode`, `examples`, `ffi`, `fuzz`, `hir`, `inspect`, `lex`, `link`, `link2`, `lir`, `mc`, `mir`, `modules`, `obj`, `opt`, `opt2`, `parse`, `perf`, `programs`, `resolve`, `std`, `tools`, `typeck`, `verify`): 1 each (2 for `diff`), 0 failing.

Affected-set derivation:
- `compiler/diag/explain/mod.ax` -> `selfhost/diag/*`, `ui/lex/*`, `ui/parse/*`, `unit/diag/diag_unit.test`
- `tests/run/diag_ux2/*` -> 5 tests in `run/diag_ux2`
- `tests/conformance/p19/e19_4_diagnostics_ai/*` -> 5 tests in `conformance/p19/e19_4_diagnostics_ai`
- `_workspaces/reports/T514i-report.md` -> no-op; unmatched changed files: none.

Smoke: `seed=606142968` (always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 33 group picks).
Cache: `CACHED 0, miss 19, uncacheable 61, stored 19, dep_source exact, verification sample seed=1961882805 n=20 of 20 hits, mismatch none, rejected {}, producer snapshot`.
WEAK-NATIVE: `1 in the run; 0 in the task's own/changed tests`.
Baseline: `BASELINE OK`; Failing ids: `none`.
archcheck: `clean (exit 0) archcheck: 271 files scanned, 0 violations`.
smoke-check: `OK; est. worst-case draw 29 s`.
axtest: `TOTAL 143 PASS 142 FAIL 0 SKIP 1 XFAIL 0` (exit 0).
`TASKGATE T514i exit=0`.

## Files changed
- tests/run/diag_ux2/qa_t497_probe.ax.in

## Findings
none

## Follow-ups
- Informational note: `explain` is currently exercised via `compiler.driver.explain_cmd` (not yet dispatched as a top-level subcommand in `axiomc2.exe`), and `explain_normalize_code` maps canonical `AX_*` names + 8 SPEC-103 legacy shorthands rather than numeric code IDs like `324` (which return exit 2 `AX_DRIVER_USAGE`). Both match the existing design of the other 39 entries and are out of T514i's scope.

VERDICT: PASS round=0
