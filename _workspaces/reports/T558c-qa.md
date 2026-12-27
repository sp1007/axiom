# T558c — QA Gate Report

## Round 0

### Summary
All T558c acceptance criteria verified cleanly inside the isolated snapshot `build-snap-T558c/` (HEAD `bb0a5f6` + T558c's 4 changed compiler files, bundles regenerated).

- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558c`: clean (exit 0, no `REFUSED` lines):
  - `_workspaces/reports/T558c-report.md`
  - `compiler/kernel/id.ax`
  - `compiler/mir/mir.ax`
  - `compiler/source/span.ax`
  - `compiler/types/derive_check.ax`
  - Note: report listed 4 changed files (`tests/selfhost/bundle_common.py` needed no edit since it has no source rewriting for these 7 structs).
- Retired shortcut grep in `build-snap-T558c/compiler/`:
  - `Select-String -Path (Get-ChildItem -Path build-snap-T558c\compiler -Recurse -File).FullName -Pattern 'dc_is_bootstrap_copy_pod|BOOTSTRAP-SHORTCUT \(T558'` → **0 matches**.
- `@derive(Copy)` added to all 7 compiler POD integer structs (verified in `git -C build-snap-T558c diff`):
  - `Span` (`compiler/source/span.ax`)
  - `StrId`, `FileId`, `NodeId`, `SymbolId`, `TypeId` (`compiler/kernel/id.ax`)
  - `MirBbId` (`compiler/mir/mir.ax`)
  - `dc_is_bootstrap_copy_pod`, its unused helper `dc_sv_eq_lit`, and its call site in `dc_adt_satisfies_trait` deleted from `compiler/types/derive_check.ax`.
- `tests/ui/derive` (not auto-selected by `taskgate.py`, run explicitly inside `build-snap-T558c/`):
  - `python tools/axtest.py --compiler build/axiomc2.exe --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" -j 2 ui/derive` → **`TOTAL 45 PASS 45 FAIL 0 SKIP 0 XFAIL 0`** (includes `qa_user_pod_name_err.ax`).
- Fixed-point & stage-0 artifacts in `build-snap-T558c/build/`:
  - `axiomc1.exe` present (built by `axiom0`; see Follow-ups note on stage-1 stub fallback).
  - `sha256(axiomc2_O1.exe) == sha256(axiomc3_O1.exe) == 8d2d3e5b7b3aaafbc0a59f36068ad0a8ef7b1604256a231c2273ddfdd8cbe6a0` (`9751552` bytes) — `FIXED-POINT (O1) OK`.
- `python tools/archcheck.py` (inside `build-snap-T558c/`): `archcheck: 293 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (inside `build-snap-T558c/`): `HARNESS OK` (exit 0; pre-existing warning that optional `guard.py` hook is not enabled).

### Full `taskgate.py` Output (run once in `build-snap-T558c/`)
Command:
```powershell
python tools/taskgate.py --task T558c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "d:\projects\compiler\new lang\_workspaces\artifacts\compiler-cache" -j 2 --json-out "d:\projects\compiler\new lang\_workspaces\artifacts\taskgate-T558c.json"
```

- Planned: `601 ids (own 0, affected 569, smoke 38; deduplicated), 49 under selfhost/; ETA <= 7m10s at -j 2 (history for 577 of 601 ids)`
- Wall time: `409.3 s` (`axtest`: `388.7 s`)
- Groups: `abi`(1), `build`(2), `build_native`(1), `conformance`(28), `diff`(2), `driver`(1), `encode`(1), `examples`(1), `ffi`(1), `fmt`(1), `fuzz`(1), `hir`(1), `inspect`(1), `lex`(1), `link`(1), `link2`(1), `lir`(1), `mc`(1), `mir`(171), `modules`(1), `obj`(1), `opt`(1), `opt2`(1), `parse`(1), `perf`(1), `programs`(1), `resolve`(1), `run`(191), `selfhost`(49), `std`(1), `tools`(1), `typeck`(35), `ui`(60), `unit`(9), `verify`(29) — all 0 failing.
- Deferred to periodic full run: 45 ids (see JSON `affected.deferred`).
- Smoke: `seed=2866809994` (`run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`, plus 35 group picks).
- Cache: `CACHED 0, miss 250, uncacheable 351, stored 235, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`.
- `WEAK-NATIVE: 19 in the run; 0 in the task's own/changed tests`
- Baseline: `BASELINE OK`; failing ids: `none`
- `archcheck: clean (exit 0) archcheck: 293 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 76 s`
- `memgate: PASS (exit 0, 9.4 s, milestone M2)`

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.4 (-9.6 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.6 (-9.4 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.31 (-0.2 %) | 24.69 (+0.5 %) | 37.0 (-4.1 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.5 (-2.5 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.07 (+0.5 %) | 51.1 (-15.3 %) | rss_mb<=192 | PASS |

- `MEMGATE PASS (5 workload(s))`
- `axtest: TOTAL 1056 PASS 1042 FAIL 0 SKIP 14 XFAIL 0 (exit 0)`
- `TASKGATE T558c exit=0`

(All 14 SKIPs are expected: 10 `requires axiom0-internal` excluded for `axiomc2.exe`, and 4 `native after T472` in `typeck/simd/const_selector/`.)

### Findings
None.

### Follow-ups
- As noted in `T558c-report.md`, the reduced stage-1 bundle hit `axiomc1: stage-1 stub reached #00457` when compiling `tests/run/str/hello.ax` and `build_axiomc.py` automatically fell back to the complete stage-1 bundle (passing `FIXED-POINT (O1) OK` and `STAGE0-GUARD OK`). Regenerating the stage-1 stub list (`tools/bootstrap.py --record-stage1-stubs`) is outside T558c's `paths:` and can be scheduled as a maintenance task.
- `taskgate.py` did not auto-select `tests/ui/derive` for changes to `compiler/types/derive_check.ax`; it was run manually here. Consider adding `compiler/types -> tests/ui/derive` (or `compiler/types/derive_check.ax`) to `tools/affected_map.txt`.

### Files changed
- _workspaces/reports/T558c-qa.md

VERDICT: PASS round=0
