# T799v Report — E18.8 `-O1` build scaling ratio (600 / 150 units)

## Summary

Measured HEAD `32f1f33` on Windows (`build-snap-T799v/build/axiomc2.exe`, `FIXED-POINT (O1) OK`) at 150, 600, and 1200 units for both `-O0` and `-O1`. Two super-linear scans in the `build` phase were confirmed and fixed:

1. **`compiler/mir/drop.ax` (+ rebind hook in `compiler/mir/builder.ax`)**: `drop_collect_flag_adopts` scanned every interned type for every body (`bodies × types`) to locate a closure body's closure type. On Windows at HEAD `32f1f33`, `sub:mir_drop` grew **12.07×** (`-O0`) and **9.97×** (`-O1`) from 150 → 600 units, and **36.37× / 37.76×** from 150 → 1200 units (~1.45 s at 1200 units). Fixed with a per-compile open-addressing index in `DropNeedsCache` (folded incrementally in id order so the first closure type for a symbol is preserved; `drop_closure_ty_fn_sym_changed` keeps the index exact across `mb_bind_closure_mono_in_ty`). Synthetic THIR without a cache still uses the original full scan.
2. **`compiler/backend/session.ax`**: `backend_emit_const_tables_ex` deduplicated const symbols by scanning every symbol collected so far per const local (`const locals × distinct consts`). Fixed with an open-addressing hash set while preserving first-seen order in `syms`, so emitted tables are byte-identical.

After the fix:
- `sub:mir_drop` dropped from `1.4536 s` to **`0.1389 s`** at 1200 units (`-O1`, **10.5× faster**), scaling **3.99×** (`600/150`) and **2.01×** (`1200/600`).
- `time:build` at `-O1` dropped from `1.8682 s` to **`1.4279 s`** at 600 units (**24% faster**), ratio **4.03** (was 4.89).
- `time:build` at `-O0` dropped from `2.9208 s` to **`1.9530 s`** at 600 units, ratio **4.05** (was 5.44).
- Self-hosting compiler build time dropped **2×**: stage 2 `100.64 s → 49.49 s`, stage 3 `101.50 s → 44.31 s`.
- `build_scaling.py` and its limits were **not** changed.

## Measurement table (Windows, min of 3 runs, seconds)

Compiler HEAD: `build-snap-T799v/build/axiomc2.exe` built from `32f1f33` (`sha256=4e3f6be3d1a2e3ac...`).
Compiler FIXED: `build-snap-T799v/build/axiomc2.exe` built with T799v changes (`sha256=d5be6fe0e0d0f05d...`).

### `-O1` (`build --time-passes -O1`)

| Timer | HEAD 150 | HEAD 600 | HEAD 1200 | HEAD 600/150 | HEAD 1200/600 | FIXED 150 | FIXED 600 | FIXED 1200 | FIXED 600/150 | FIXED 1200/600 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `time:source` | 0.0351 | 0.1343 | 0.2722 | 3.83 | 2.03 | 0.0346 | 0.1292 | 0.2570 | 3.73 | 1.99 |
| `time:lex` | 0.0195 | 0.0782 | 0.1561 | 4.01 | 2.00 | 0.0191 | 0.0746 | 0.1506 | 3.91 | 2.02 |
| `time:parse` | 0.0179 | 0.0719 | 0.1461 | 4.02 | 2.03 | 0.0174 | 0.0696 | 0.1388 | 4.00 | 1.99 |
| `time:resolve` | 0.0071 | 0.0294 | 0.0618 | 4.14 | 2.10 | 0.0071 | 0.0287 | 0.0573 | 4.04 | 2.00 |
| `time:hir` | 0.0106 | 0.0433 | 0.1025 | 4.08 | 2.37 | 0.0103 | 0.0442 | 0.0890 | 4.29 | 2.01 |
| `time:typeck` | 0.0747 | 0.5889 | 2.0440 | 7.88 | 3.47 | 0.0721 | 0.5691 | 1.8255 | 7.89 | 3.21 |
| `time:own` | 0.2144 | 1.3266 | 3.7224 | 6.19 | 2.81 | 0.1915 | 0.9092 | 2.2018 | 4.75 | 2.42 |
| `time:build` | 0.3819 | 1.8682 | 4.6404 | **4.89** | **2.48** | 0.3547 | 1.4279 | 2.9094 | **4.03** | **2.04** |
| `sub:async` | 0.0001 | 0.0009 | 0.0019 | n/a | 2.11 | 0.0001 | 0.0006 | 0.0015 | n/a | 2.50 |
| `sub:mir_build` | 0.0680 | 0.2882 | 0.5998 | 4.24 | 2.08 | 0.0659 | 0.2632 | 0.5342 | 3.99 | 2.03 |
| `sub:mir_drop` | 0.0385 | 0.3838 | 1.4536 | **9.97** | **3.79** | 0.0173 | 0.0691 | 0.1389 | **3.99** | **2.01** |
| `sub:mir_opt` | 0.0070 | 0.0288 | 0.0602 | 4.11 | 2.09 | 0.0068 | 0.0267 | 0.0538 | 3.93 | 2.01 |
| `sub:mir_callty` | 0.0006 | 0.0031 | 0.0071 | 5.17 | 2.29 | 0.0006 | 0.0026 | 0.0051 | 4.33 | 1.96 |
| `sub:collect` | 0.0292 | 0.1352 | 0.3065 | 4.63 | 2.27 | 0.0285 | 0.1268 | 0.2859 | 4.45 | 2.25 |
| `sub:consts` | 0.0009 | 0.0100 | 0.0284 | 11.11 | 2.84 | 0.0009 | 0.0086 | 0.0237 | 9.56 | 2.76 |
| `sub:lir` | 0.0594 | 0.2508 | 0.5035 | 4.22 | 2.01 | 0.0587 | 0.2339 | 0.4671 | 3.98 | 2.00 |
| `sub:abi` | 0.0030 | 0.0130 | 0.0252 | 4.33 | 1.94 | 0.0029 | 0.0116 | 0.0233 | 4.00 | 2.01 |
| `sub:isel` | 0.0544 | 0.2290 | 0.4602 | 4.21 | 2.01 | 0.0539 | 0.2099 | 0.4216 | 3.89 | 2.01 |
| `sub:frame` | 0.0684 | 0.2909 | 0.5750 | 4.25 | 1.98 | 0.0677 | 0.2674 | 0.5365 | 3.95 | 2.01 |
| `sub:mverify` | 0.0201 | 0.0861 | 0.1689 | 4.28 | 1.96 | 0.0197 | 0.0782 | 0.1562 | 3.97 | 2.00 |
| `sub:encode` | 0.0183 | 0.0771 | 0.1621 | 4.21 | 2.10 | 0.0180 | 0.0687 | 0.1406 | 3.82 | 2.05 |
| `sub:obj_final` | 0.0039 | 0.0177 | 0.0361 | 4.54 | 2.04 | 0.0037 | 0.0161 | 0.0342 | 4.35 | 2.12 |
| `sub:link_rest` | 0.0097 | 0.0393 | 0.0834 | 4.05 | 2.12 | 0.0092 | 0.0368 | 0.0738 | 4.00 | 2.01 |

### `-O0` (`build --time-passes`)

| Timer | HEAD 150 | HEAD 600 | HEAD 1200 | HEAD 600/150 | HEAD 1200/600 | FIXED 150 | FIXED 600 | FIXED 1200 | FIXED 600/150 | FIXED 1200/600 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `time:source` | 0.0358 | 0.1413 | 0.3124 | 3.95 | 2.21 | 0.0343 | 0.1299 | 0.2741 | 3.79 | 2.11 |
| `time:lex` | 0.0203 | 0.0800 | 0.1807 | 3.94 | 2.26 | 0.0187 | 0.0747 | 0.1526 | 3.99 | 2.04 |
| `time:parse` | 0.0190 | 0.0815 | 0.1590 | 4.29 | 1.95 | 0.0171 | 0.0691 | 0.1395 | 4.04 | 2.02 |
| `time:resolve` | 0.0075 | 0.0468 | 0.0726 | 6.24 | 1.55 | 0.0066 | 0.0284 | 0.0573 | 4.30 | 2.02 |
| `time:hir` | 0.0106 | 0.0474 | 0.0975 | 4.47 | 2.06 | 0.0101 | 0.0435 | 0.0883 | 4.31 | 2.03 |
| `time:typeck` | 0.0779 | 0.7425 | 1.9341 | 9.53 | 2.60 | 0.0702 | 0.5585 | 1.8520 | 7.96 | 3.32 |
| `time:own` | 0.2269 | 1.5650 | 3.9452 | 6.90 | 2.52 | 0.1886 | 0.9160 | 2.2251 | 4.86 | 2.43 |
| `time:build` | 0.5367 | 2.9208 | 5.7084 | **5.44** | 1.95 | 0.4818 | 1.9530 | 4.0178 | **4.05** | **2.06** |
| `sub:mir_build` | 0.0697 | 0.3232 | 0.5887 | 4.64 | 1.82 | 0.0633 | 0.2623 | 0.5285 | 4.14 | 2.01 |
| `sub:mir_drop` | 0.0395 | 0.4769 | 1.4368 | **12.07** | **3.01** | 0.0166 | 0.0686 | 0.1365 | **4.13** | **1.99** |
| `sub:collect` | 0.0302 | 0.1417 | 0.3040 | 4.69 | 2.15 | 0.0278 | 0.1269 | 0.2844 | 4.56 | 2.24 |
| `sub:consts` | 0.0010 | 0.0112 | 0.0279 | 11.20 | 2.49 | 0.0009 | 0.0085 | 0.0236 | 9.44 | 2.78 |
| `sub:lir` | 0.0618 | 0.2869 | 0.5039 | 4.64 | 1.76 | 0.0576 | 0.2318 | 0.4697 | 4.02 | 2.03 |
| `sub:abi` | 0.0031 | 0.0169 | 0.0248 | 5.45 | 1.47 | 0.0029 | 0.0113 | 0.0228 | 3.90 | 2.02 |
| `sub:isel` | 0.0247 | 0.1162 | 0.1946 | 4.70 | 1.67 | 0.0228 | 0.0864 | 0.1763 | 3.79 | 2.04 |
| `sub:frame` | 0.1450 | 0.7162 | 1.2063 | 4.94 | 1.68 | 0.1375 | 0.5517 | 1.1160 | 4.01 | 2.02 |
| `sub:mverify` | 0.0875 | 0.4332 | 0.7321 | 4.95 | 1.69 | 0.0830 | 0.3330 | 0.6742 | 4.01 | 2.02 |
| `sub:encode` | 0.0525 | 0.2567 | 0.4330 | 4.89 | 1.69 | 0.0483 | 0.1906 | 0.3884 | 3.95 | 2.04 |
| `sub:obj_final` | 0.0038 | 0.0242 | 0.0338 | 6.37 | 1.40 | 0.0035 | 0.0174 | 0.0387 | 4.97 | 2.22 |
| `sub:link_rest` | 0.0152 | 0.0955 | 0.1439 | 6.28 | 1.51 | 0.0145 | 0.0582 | 0.1279 | 4.01 | 2.20 |

### Analysis

- **What caused `-O1` (4.89) and `-O0` (5.44) ratios to exceed/crowd 5.0**: `sub:mir_drop` was strongly quadratic (`bodies × types`, 9.97×–12.07× for 4× input, 36×–38× for 8× input). Removing it brought `mir_drop` to strictly linear (`3.99×`–`4.13×` for 4× input, `1.99×`–`2.01×` for 2× input).
- **What gives `-O0` its margin now**: `frame` is the largest sub-timer (`0.1375 s` at 150u, `0.5517 s` at 600u, `1.1160 s` at 1200u) and scales `4.01×` / `2.02×`; total `time:build` scales `4.05×` (solo `3.99–4.07`, loaded `3.45–4.23`), well under the `5.00` limit.
- **Note on `sub:consts` (remaining small term)**: `consts` is still ~0.0086 s at 600u and ~0.0237 s at 1200u (9.5× for 4× input, ~0.4% of `build` time) — likely from emitting/hashing the growing const tables themselves; out of scope once `mir_drop` is linear, since `time:build` is 4.03×/4.05× overall.
- **Note on `time:typeck` and `time:own`**: both are outside T799v's `build` phase paths. `time:own` improved significantly as a side benefit (`1.3266 s → 0.9092 s` at 600u `-O1`, `3.7224 s → 2.2018 s` at 1200u `-O1`). `time:typeck` remains super-linear (7.89× for 4× input).

## Verification (`build-snap-T799v`, Windows)

- `build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, `sha256=d5be6fe0e0d0f05d606dc8e1363053ac4ed000f556a466c7b930aef91812d614`, size `8482816` bytes (`STAGE0-GUARD OK`).
  - Self-build wall times: stage 2 `100.64 s → 49.49 s`, stage 3 `101.50 s → 44.31 s`.
- 3 solo runs `build_scaling_o1.test` (`-O1`):
  - Run 1: `build(150)=0.352 s`, `build(600)=1.412 s`, ratio `4.02` (med `4.02`), `frame/ir=0.54`, `(frame+isel)/ir=0.96` — PASS
  - Run 2: `build(150)=0.353 s`, `build(600)=1.415 s`, ratio `4.00` (med `3.98`), `frame/ir=0.54`, `(frame+isel)/ir=0.95` — PASS
  - Run 3: `build(150)=0.349 s`, `build(600)=1.412 s`, ratio `4.04` (med `4.00`), `frame/ir=0.54`, `(frame+isel)/ir=0.96` — PASS
- 3 solo runs `build_scaling.test` (`-O0`):
  - Run 1: `build(150)=0.487 s`, `build(600)=1.943 s`, ratio `3.99` (med `4.01`) — PASS
  - Run 2: `build(150)=0.482 s`, `build(600)=1.953 s`, ratio `4.05` (med `4.06`) — PASS
  - Run 3: `build(150)=0.485 s`, `build(600)=1.971 s`, ratio `4.07` (med `4.07`) — PASS
- 3 loaded runs `build_scaling.test` (`-O0`, alongside background CPU burn threads):
  - Run 1: `build(150)=0.680 s`, `build(600)=2.878 s`, ratio `4.23` (med `4.11`) — PASS
  - Run 2: `build(150)=0.688 s`, `build(600)=2.374 s`, ratio `3.45` (med `3.69`) — PASS
  - Run 3: `build(150)=0.549 s`, `build(600)=2.255 s`, ratio `4.11` (med `4.00`) — PASS
- `python tools/axtest.py perf/build_scaling --compiler build/axiomc2.exe --no-cache -j 1`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0`.
  - Note: running `perf/build_scaling` with `-j 6` (all 4 scaling tests fighting for CPU cores simultaneously) failed `build_scaling_o1.test` once due to contention jitter (`units=150` samples `[0.568, 0.385, 0.404]`).
- `python tools/axtest.py --smoke --compiler build/axiomc2.exe --no-cache`: `TOTAL 60 PASS 60 FAIL 0 SKIP 0`, `WEAK-NATIVE 0`.
- `python tools/archcheck.py`: `535 files scanned, 0 violations`.
- `python tools/axiom0_parse_check.py --root build-snap-T799v`: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: 2 pre-existing problems on unrelated tasks (`T559y`, `T559z`).
- `_workspaces/baseline-failures.txt`: no `build_scaling` line is present at HEAD (it was already removed in commit `e1ac110b`), so the file was not modified.

## Not verified

- `a64bc7c4` compiler comparison (binary not in cache; HEAD `32f1f33` was measured directly instead).
- Full `taskgate.py` (deferred to QA stage per `AGENTS.md`).
- Full `run/closure` and `ui/closure` suites (deferred to QA stage).

## Round 1 (fixes for QA round 0 findings)

- **F1 (`compiler/mir/drop.ax`, `compiler/backend/session.ax`)**: replaced the broken `((k as u64) * 2654435761u64) >> 32u64` hash at all 3 sites (`drop_clos_slot` via new helper `drop_clos_hash`, and both insert/rehash sites in `backend_emit_const_tables_ex`) with a non-overflowing 32-bit multiplicative avalanche:
  ```ax
  let mut h: u64 = ((k as u64) * 2654435761u64) & 0xFFFFFFFFu64;
  h = ((h ^ (h >> 16u64)) * 2246822519u64) & 0xFFFFFFFFu64;
  (h ^ (h >> 13u64)) as usize
  ```
  Verified in Python on stride-1 sequential IDs `1..N`:
  - `N=150, cap=256`: avg `1.53`, max `8` (was avg `29.34`, max `58`)
  - `N=600, cap=1024`: avg `1.75`, max `22` (was avg `115.28`, max `230`)
  - `N=1200, cap=2048`: avg `1.64`, max `25` (was avg `229.87`, max `459`)
  - `N=3000, cap=8192`: avg `1.32`, max `14` (was avg `573.64`, max `1146`)
  - `N=5000, cap=8192`: avg `1.84`, max `36` (was avg `955.61`, max `1910`)
- **F2 (`compiler/mir/drop.ax`)**: in `drop_closure_ty_fn_sym_changed`, changed `known = st == 1u8 || st == 3u8;` to:
  ```ax
  known = st == 3u8 || (st == 1u8 && (unsafe { *u32_at((*c).clos_vals, slot) }) <= ty_v);
  ```
  so rebinding a closure type with a lower `ty_v` replaces any higher recorded `ty_v` for `new_sym`, preserving the lowest-type-ID invariant. (`drop_clos_extend` was kept unchanged since it iterates in ascending `id_v` order.)

### Round 1 verification (`build-snap-T799v`, Windows)

- `build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, `sha256=f0ac2f02129797da2266b3d7fc785c26e3715f99b8157209f091f18e2d947508`, size `8483328` bytes (`STAGE0-GUARD OK`).
  - Self-build wall times: stage 2 `55.53 s`, stage 3 `54.62 s`.
- `python tools/axtest.py perf/build_scaling --compiler build/axiomc2.exe --no-cache -j 1`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --smoke --compiler build/axiomc2.exe --no-cache`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/archcheck.py`: `536 files scanned, 0 violations`.
- `python tools/axiom0_parse_check.py --root build-snap-T799v`: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799v`: exit `0`.

## Files changed

- compiler/backend/session.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- _workspaces/reports/T799v-report.md

STATUS: COMPLETE round=1
