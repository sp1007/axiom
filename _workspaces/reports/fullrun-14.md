# Periodic Tier-1 Sweep: `fullrun-14`

- **Tier / mode**: `non-selfhost` (with `--gate -j 2 --exclude-requires axiom0-internal`)
- **HEAD**: `24e8357f42c57f9379e854c3a897f0bc62dd5663` (`24e8357f`, 25 tasks accepted since `ff07b51d`)
- **Snapshot**: `build-snap-fullrun-14/` (removed after sweep)
- **ID file**: `_workspaces/fullrun14_ids_clean.txt` (`4346` non-selfhost test IDs; stripped stray line 1 `bundles` from `_workspaces/fullrun14_ids.txt`; `tests/selfhost/bundles_current.test` does not exist at HEAD)
- **Artifacts kept**:
  - `_workspaces/fullrun14_stage3.log`
  - `_workspaces/artifacts/fullrun-14.json`
  - `_workspaces/reports/fullrun-14.md`

## 1. Stage-3 Fixed-Point Build

From `_workspaces/fullrun14_stage3.log`:
- **Status**: `BUILD-AXIOMC OK` / `FIXED-POINT (O1) OK` / `STAGE0-GUARD OK` (6 smoke programs byte-identical, incl. `Xin chào thế giới`)
- **Compiler**: `build/axiomc2.exe` (size `12358656` bytes)
- **Stage-3 SHA-256**: `e6aa2863fc88d0546e69fa12d555945d9eff13949a8b83ed69ef05b726b6be6d` (`sha256(axiomc2_O1) == sha256(axiomc3_O1)`, `[seeded B==C]`)
- **Memory peaks (B5 inputs)**:
  - `STAGE1`: `wall=285.14s`, `peak_ws=3758.7MB`, `peak_commit=4133.2MB` (`sha256=cc441c8cd7bf487a`)
  - `SEED-A (O1)`: `wall=515.57s`, `peak_ws=1548.0MB`, `peak_commit=1555.1MB`
  - `STAGE2 (O1)`: `wall=425.17s`, `peak_ws=1547.9MB`, `peak_commit=1555.0MB`
  - `STAGE3 (O1)`: `wall=315.22s`, `peak_ws=1547.8MB`, `peak_commit=1555.0MB`

## 2. `memgate` (`tools/memgate.py`, corpus `full`, milestone `M1`)

Command (run inside `build-snap-fullrun-14/`):
```text
python .claude/skills/axiom-tasks/scripts/fullrun.py memgate --build-log "D:\projects\compiler\new lang\_workspaces\fullrun14_stage3.log" --compiler "D:\projects\compiler\new lang\build-snap-fullrun-14\build\axiomc2.exe"
```

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+0.1 %) | 0.85 (+0.0 %) | 11.2 (-2.6 %) | - | PASS |
| b1_hello_O1 | 0.13 (+0.1 %) | 0.85 (+0.0 %) | 11.4 (-2.6 %) | - | PASS |
| b2_json_fmt_O1 | 13.07 (+0.0 %) | 52.68 (+0.0 %) | 64.2 (+0.0 %) | - | PASS |
| b3_intrinsic_ops_O1 | 17.65 (+0.0 %) | 95.48 (+0.0 %) | 109.3 (-0.1 %) | rss_mb<=256 | PASS |
| b4_gen_large_O1 | 8.21 (+0.0 %) | 30.00 (+0.0 %) | 64.0 (-0.2 %) | - | PASS |
| b5_axiom0_stage1 | - | - | 4133.2 (+3.0 %) | rss_mb<=4608 | PASS |
| b5_selfbuild_O1 | - | - | 1555.1 (+1.7 %) | rss_mb<=2048 | PASS |

**Result**: `MEMGATE PASS (7 workload(s))`
*(Note: run from inside snapshot so `fullrun.py memgate` printed `no sweep is running; the result is not recorded` to avoid touching `_workspaces/fullrun-state.json` in the main tree.)*

## 3. `axtest.py` Tier-1 Sweep

Command (run inside `build-snap-fullrun-14/`):
```text
python tools/axtest.py --compiler build/axiomc2.exe --id-file "D:\projects\compiler\new lang\_workspaces\fullrun14_ids_clean.txt" --gate -j 2 --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt --json --progress > "D:\projects\compiler\new lang\_workspaces\artifacts\fullrun-14.json"
```
*(Note: `--json` is a boolean flag in `axtest.py`, so stdout was redirected to `fullrun-14.json`.)*

- **Duration**: `1h57m49s`
- **Totals**: `TOTAL 9216 PASS 9170 FAIL 3 SKIP 43 XFAIL 0`
- **Cache**: `CACHED 187 HITS 118 MISS 2699 UNCACHEABLE 1529 STORED 2483 dep_source=exact`
- **Verification sample**: `VERIFY-SAMPLE seed=887345205 n=20 of 118 hits` (`0` mismatches)
- **Baseline**: `_workspaces/baseline-failures.txt` — `ok: False`, `now_passing: []`
- **New failures (3)**:
  - `link/dll/qa_dll_boundary.test`
  - `perf/build_scaling/build_scaling_o1.test`
  - `run/opt_alias/qa_t545_strict_interp.test`

## 4. Exact Failure Details

### 1. `link/dll/qa_dll_boundary.test` (FAIL, `rc=1`, `3.0s`)
```text
Traceback (most recent call last):
  File "D:\projects\compiler\new lang\build-snap-fullrun-14\tests\link\dll\qa_dll_boundary_oracle.py", line 922, in <module>
    sys.exit(main())
             ^^^^^^
  File "D:\projects\compiler\new lang\build-snap-fullrun-14\tests\link\dll\qa_dll_boundary_oracle.py", line 677, in main
    raise ValidationError(f"expected sole bare export ['bare_impl_fn'], got {bare_info['exports']}")
ValidationError: expected sole bare export ['bare_impl_fn'], got [('bare_impl_fn_2147483648', 1, 4480)]
```
Real regression: bare DLL export received suffix `_2147483648` (`0x80000000`).

### 2. `run/opt_alias/qa_t545_strict_interp.test` (FAIL, `rc=1`, `1355.4s`)
```text
--- stdout ---
alias: rc=0 ub=False ok_lines=5 -> ok
loops: rc=0 ub=False ok_lines=10 -> ok
loop_vec: rc=0 ub=False ok_lines=7 -> ok
scalar: rc=0 ub=False ok_lines=8 -> ok
slp_vec: rc=0 ub=False ok_lines=7 -> ok
static_atomic: rc=125 ub=True ok_lines=0 -> BAD
escape: rc=0 ub=False ok_lines=7 -> ok
```
Real failure in `static_atomic` subcase (`rc=125 ub=True ok_lines=0`; `1 error, 24 warnings` in `strict_static_atomic.ax`).

### 3. `perf/build_scaling/build_scaling_o1.test` (FAIL in `-j 2` sweep, `rc=1`, `61.3s`; PASS alone `-j 1`)
During `-j 2` sweep:
```text
units=150 build samples=[0.832, 0.776, 0.799] min=0.776s med=0.799s wall_total=5.952s
units=150 lir samples=[0.136, 0.131, 0.127] min=0.127s med=0.131s
units=600 build samples=[4.716, 4.319, 4.141] min=4.141s med=4.319s wall_total=54.887s
units=600 lir samples=[1.348, 1.080, 1.087] min=1.080s med=1.087s
build(150)=min 0.776s (med 0.799s) build(600)=min 4.141s (med 4.319s) ratio 5.34 (med 5.40) limit 5.00
--- stdout ---
FAIL build scaling: build(150)=0.776s build(600)=4.141s ratio 5.34 > 5.00
```
Isolated re-run (`python tools/axtest.py --compiler build/axiomc2.exe perf/build_scaling/build_scaling_o1.test -j 1 --no-cache -v`):
- `PASS perf/build_scaling/build_scaling_o1.test` (`TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `1m4s`). Likely load contention under `-j 2`, though `lir` scaling (`0.127s -> 1.080s`) is worth watching.

## 5. Summary

`FULLRUN-14 FAILURES: link/dll/qa_dll_boundary.test perf/build_scaling/build_scaling_o1.test run/opt_alias/qa_t545_strict_interp.test`
*(memgate PASS; `perf/build_scaling/build_scaling_o1.test` passed when re-run alone with `-j 1 --no-cache`.)*
