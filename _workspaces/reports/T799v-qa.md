# T799v QA — E18.8 `-O1` build scaling ratio (600 / 150 units)

## Round 0

Snapshot: `build-snap-T799v/` (HEAD `cd4e3157c1a0` + T799v's 4 changed files). Build dir: `build-snap-T799v/build`.

### Checks performed

1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799v`**: exit `0`, no `REFUSED`.
   - Stages: `_workspaces/reports/T799v-report.md`, `compiler/backend/session.ax`, `compiler/mir/builder.ax`, `compiler/mir/drop.ax`.
   - Note: `ignored line in T799v-report.md Files changed: STATUS: COMPLETE round=0` (harmless trailing line).
2. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`**: 2 pre-existing problems on unrelated tasks (`T559y`, `T559z`), 0 new problems.
3. **`python ..\.claude\skills\axiom-tasks\scripts\build_locked.py -- python tools/build_axiomc.py --stage 3`** (in `build-snap-T799v`):
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == d5be6fe0e0d0f05d606dc8e1363053ac4ed000f556a466c7b930aef91812d614` (`8482816` bytes, reused).
   - `BUILD-AXIOMC OK`, exit `0`.
4. **`python tools/axiom0_parse_check.py --root build-snap-T799v`**:
   - `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`, exit `0`.
5. **`_workspaces/baseline-failures.txt`**: no `build_scaling` entry present (already removed in `e1ac110b`).
6. **`tests/perf/build_scaling` solo & loaded runs** (in `build-snap-T799v`, `build/axiomc2.exe`):
   - `-O1` solo 1: `build(150)=0.440s (med 0.483s)`, `build(600)=1.522s (med 1.710s)`, ratio `3.46 (med 3.54)`, `frame/ir=0.54`, `(frame+isel)/ir=0.97` — PASS
   - `-O1` solo 2: `build(150)=0.366s (med 0.372s)`, `build(600)=1.497s (med 1.584s)`, ratio `4.09 (med 4.26)`, `frame/ir=0.54`, `(frame+isel)/ir=0.96` — PASS
   - `-O1` solo 3: `build(150)=0.469s (med 0.479s)`, `build(600)=1.523s (med 1.531s)`, ratio `3.25 (med 3.19)`, `frame/ir=0.54`, `(frame+isel)/ir=0.97` — PASS
   - `-O0` solo 1: `build(150)=0.523s (med 0.614s)`, `build(600)=2.108s (med 2.197s)`, ratio `4.03 (med 3.58)`, `frame/ir=1.10`, `(frame+isel)/ir=1.28` — PASS
   - `-O0` solo 2: `build(150)=0.513s (med 0.517s)`, `build(600)=2.054s (med 2.108s)`, ratio `4.00 (med 4.07)`, `frame/ir=1.10`, `(frame+isel)/ir=1.27` — PASS
   - `-O0` solo 3: `build(150)=0.522s (med 0.524s)`, `build(600)=2.097s (med 2.112s)`, ratio `4.02 (med 4.03)`, `frame/ir=1.10`, `(frame+isel)/ir=1.28` — PASS
   - `-O0` loaded 1 (3 live Python CPU-burn workers): `build(150)=0.616s (med 0.709s)`, `build(600)=2.544s (med 2.805s)`, ratio `4.13 (med 3.96)` — PASS
   - `-O0` loaded 2 (3 live Python CPU-burn workers): `build(150)=0.611s (med 0.677s)`, `build(600)=2.801s (med 2.862s)`, ratio `4.58 (med 4.23)` — PASS
   - `-O0` loaded 3 (3 live Python CPU-burn workers): `build(150)=0.634s (med 0.663s)`, `build(600)=2.679s (med 2.771s)`, ratio `4.22 (med 4.18)` — PASS
   - Note: `-O1` `build(600)` is `1.497–1.523s`, faster than HEAD `1.868s`.
7. **Adversarial rehash + generic-closure drop test** (temporary scratch script `qa_t799v_adversarial.py`, cleaned up after run):
   - `rehash_150`: 150 closures capturing droppable `Guard` structs + 150 distinct `[2]i64` const arrays (forces open-addressing rehashes `64 -> 128 -> 256` in both `DropNeedsCache` and `backend_emit_const_tables_ex`). Result: `PASS [rehash_150]: interp == native -O1 (1251 bytes, 151 lines)` (also matched exact expected stdout; every drop ran once in order).
   - `generic_closures`: generic closure `call_with<T>` instantiated for 5 concrete types capturing droppable `Guard` (exercises `drop_closure_ty_fn_sym_changed`). Result: `PASS [generic_closures]: interp == native -O1 (58 bytes, 6 lines)`.
8. **Mutation check (snapshot only)**:
   - Mutated `D:\projects\compiler\axiom\build-snap-T799v\tests\perf\build_scaling\build_scaling_o1.test`: replaced `--limit 5` with `--limit 2.0`.
   - `python tools/axtest.py perf/build_scaling/build_scaling_o1.test --compiler build/axiomc2.exe --no-cache -j 1`: `FAIL perf/build_scaling/build_scaling_o1.test: exit code 1, expected 0`, `TOTAL 1 PASS 0 FAIL 1 SKIP 0 XFAIL 0` (exit `1`).
   - Restored byte-identical; `git diff --stat tests/` empty.
9. **`python tools/taskgate.py --task T799v --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\axiom\_workspaces\artifacts\axtest-cache" -j 2 --json-out "D:\projects\compiler\axiom\_workspaces\artifacts\taskgate-T799v.json"`** (in `build-snap-T799v`):

### taskgate T799v (`tools/taskgate.py`), compiler `D:/projects/compiler/axiom/build-snap-T799v/build/axiomc2.exe`

- root `D:/projects/compiler/axiom/build-snap-T799v`, HEAD `cd4e3157c1a0`, compiler `D:/projects/compiler/axiom/build-snap-T799v/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- platform `windows-x86_64`; baseline file `D:\projects\compiler\axiom\build-snap-T799v\_workspaces\baseline-failures.txt`; skipped 13 result(s); windows-only ids not selected: 0; exclude-requires axiom0-internal
- memory budget 6.6 GB (0.8 x 8.3 GB available at start); peak reserved 2.0 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 4 file(s) (working tree of build-snap-T799v vs HEAD)
  - `_workspaces/reports/T799v-report.md`
  - `compiler/backend/session.ax`
  - `compiler/mir/builder.ax`
  - `compiler/mir/drop.ax`
- planned: 634 ids (own 4, affected 598, smoke 37; deduplicated), 23 under selfhost/; ETA <= 21m34s at -j 2
- wall time: 1121.6 s (axtest 1098.0 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| affected | 598 | 1026 | 1011 | 2 | 13 | 0 | 0 |
| smoke | 37 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 634 | 1083 | 1068 | 2 | 13 | 0 | 0 |

- `Cache`: `CACHED 0, miss 257, uncacheable 377, stored 242, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE`: 18 in the run; 0 in the task's own/changed tests
- `archcheck`: clean (exit 0) `534 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 90 s
- `deferred to the periodic full run (17 ids)`: `selfhost/abi/qa_abi_lir_lower.ax`, `selfhost/driver/qa_driver_full_interp.ax`, `selfhost/driver/qa_driver_full_native.ax`, `selfhost/interp/qa_interp_all.ax`, `selfhost/interp_opt/qa_interp_opt_interp.ax`, `selfhost/interp_opt/qa_interp_opt_native.ax`, `selfhost/lir/qa_lir_from_ax.ax`, `selfhost/lir/qa_lir_from_mir_and_seam.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`, `selfhost/opt/qa_opt_pipeline.ax`, `selfhost/opt/qa_opt_unit.ax`, `selfhost/own/qa_own_init.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`, `selfhost/own_mir_verify/qa_own_mir_diff_native.ax`, `selfhost/verify/qa_verify_mir.ax`, `selfhost/verify/qa_verify_pipeline.ax`
- `memgate`: PASS (exit 0, 6.6 s, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.1 (-12.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.2 (-12.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 11.19 (-14.0 %) | 18.92 (-23.0 %) | 28.2 (-26.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.30 (-1.7 %) | 45.40 (-0.7 %) | 56.9 (-3.6 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.20 (-0.2 %) | 27.05 (+0.4 %) | 50.1 (-16.9 %) | rss_mb<=192 | PASS |

- `axtest`: `TOTAL 1083 PASS 1068 FAIL 2 SKIP 13 XFAIL 0` (exit 1)
- `Baseline`: `NEW FAILURES: selfhost/backend/qa_backend_native.ax` (modes `native`, `native-O1`) — **proven pre-existing at HEAD** (see below).

### Pre-existing failure verified at HEAD (not caused by T799v)

- `selfhost/backend/qa_backend_native.ax` (`[native]` and `[native-O1]`): fails in `qa_backend_diff_mi_mc_b` on `tests/run/native_enum/02-payload.ax`.
  - MI diff: drops `mov rax, [frame#0 + 0]; ret` in unreachable `bb1`/`bb7` and emits `(null)` in `bb4` — matching T599v (`940b57c2`, merged via `eebc79a6`).
  - Repro against pre-T799v HEAD compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_586a044c41713cee.exe`, `sha256=4e3f6be3d1a2e3ac`):
    `OK qa_backend_unit`, `OK qa_backend_edge`, `OK qa_backend_diff_lir_a`, `OK qa_backend_diff_mi_mc_a`, `OK qa_backend_diff_lir_b`, `tests/run/native_enum/02-payload.ax`, `FAIL qa_backend_diff_mi_mc_b` (`HEAD_RUN_EXIT=1`).
  - **Follow-up for architect:** file a fix task to update the `tests/run/native_enum/02-payload.ax` golden MI expectation in `selfhost/backend/qa_backend_native.ax`'s source generator for T599v's unreachable-block/trap lowering.

### Findings (FAIL)

1. **F1 — Broken multiplicative hash degrades to `O(N^2)` linear probing on sequential IDs in both new hash tables**
   - `compiler/mir/drop.ax:942` (`drop_clos_slot`):
     `let mut i = ((((sym as u64) * 2654435761u64) >> 32u64) as usize) & mask;`
   - `compiler/backend/session.ax:2172` and `:2185` (`backend_emit_const_tables_ex`):
     `let mut slot = ((((old_sv as u64) * 2654435761u64) >> 32u64) as usize) & new_mask;`
     `let mut slot = ((((sv as u64) * 2654435761u64) >> 32u64) as usize) & mask;`
   - **Expected:** O(1) amortized hashing that distributes sequential `u32` IDs uniformly across `[0, cap - 1]`.
   - **Actual:** Because `2654435761 / 2^32 ≈ 0.618034`, widening a `u32` key to `u64` and shifting right by `32` discards all fractional mixing bits and computes `floor(0.618 * key) & mask`. For sequential `u32` IDs `1..N`, 100% of keys hash monotonically into `[0, 0.618 * N]` regardless of table capacity, creating a contiguous cluster of length `N` and `O(N)` linear probing per op (`O(N^2)` total).
   - **Repro (Python simulation of the exact formula on `1..N`):**
     - `N=150, cap=256`: avg `29.34` probes, max `58`
     - `N=600, cap=1024`: avg `115.28` probes, max `230`
     - `N=1200, cap=2048`: avg `229.87` probes, max `459`
     - `N=3000, cap=8192`: avg `573.64` probes, max `1146`
     - `N=5000, cap=8192`: avg `955.61` probes, max `1910`
     (By contrast, `((k * 2654435761) & 0xFFFFFFFF) >> 16` gives avg `1.00–1.39`, max `1–2`; 64-bit golden-ratio multiply `wrapping_mul_u64(k, 11400714819323198485u64) >> 32` gives avg `1.00–1.31`, max `1–3`.)
   - Note: `build_scaling.py` happens to mask this because `SymbolId` advances by ~5 per unit (where `floor(0.618 * 5k)` spreads across the table by coincidence), but the hash function itself is wrong and quadratic on stride-1 symbol sequences.
   - **Fix:** use the low-32 mixing bits (e.g. `(((((sym as u64) * 2654435761u64) & 0xFFFFFFFFu64) >> 16u64) as usize) & mask` or `wrapping_mul_u64(sym as u64, 11400714819323198485u64) >> 32u64` — matching `compiler/opt/lto/mod.ax:431` / `compiler/types/check/inst_depth.ax:571`, without `>> 32` on a 32-bit multiplier) at all 3 sites.

2. **F2 — `drop_closure_ty_fn_sym_changed` violates its documented "first (lowest type ID) closure type" invariant on rebind**
   - `compiler/mir/drop.ax:1145-1156`:
     ```ax
     if new_sym != 0u32 {
         let mut known = false;
         if (unsafe { (*c).clos_cap }) > 0 {
             let slot = drop_clos_slot(c, new_sym);
             let st = drop_clos_state_at(c, slot);
             known = st == 1u8 || st == 3u8;
         }
         if !known {
             drop_clos_put(c, thir, new_sym, ty_v, 1u8);
         }
     }
     ```
   - **Expected:** As the comment states (*"the instance symbol gains the type (unless an earlier type already holds it)"*), the index always matches `drop_scan_closure_ty` (lowest `id_v` with `fn_sym == new_sym`).
   - **Actual:** When `new_sym` is already in state `1u8` with `clos_vals[slot] = ty2_v` where `ty2_v > ty_v`, `known` is `true` and `ty_v` does not replace `ty2_v`.
   - **Fix:** replace `known = st == 1u8 || st == 3u8;` with `known = st == 3u8 || (st == 1u8 && (unsafe { *u32_at((*c).clos_vals, slot) }) <= ty_v);`.

### Notes / Follow-ups

- `sub:consts` in the report is still super-linear (`9.56x` at `-O1`, `9.44x` at `-O0` from 150→600, though tiny: `0.0009s → 0.0086s → 0.0237s`), and `time:typeck` remains `7.89x` (outside T799v's `build` paths).
- `a64bc7c4` compiler comparison was not performed (binary not in cache; HEAD `32f1f33` measured directly).
- `selfhost/backend/qa_backend_native.ax` (`qa_backend_diff_mi_mc_b` on `tests/run/native_enum/02-payload.ax`) is a pre-existing failure at HEAD (`4e3f6be3d1a2e3ac`) from T599v `940b57c2` — architect should file a follow-up to update its golden MI expectation.
- No files were added or modified by QA; no commits/pushes made.

VERDICT: FAIL round=0

## Round 1

Snapshot: `build-snap-T799v/` (HEAD `cd4e3157c1a0` + T799v round-1 changes, bundles regenerated). Build dir: `build-snap-T799v/build`.

### Round-0 findings verified fixed

1. **F1 (`compiler/mir/drop.ax`, `compiler/backend/session.ax`) — FIXED**
   - All 3 hash sites (`drop_clos_hash` in `compiler/mir/drop.ax`; rehash and lookup in `backend_emit_const_tables_ex` in `compiler/backend/session.ax`) now use the identical 32-bit multiplicative avalanche:
     ```ax
     let mut h: u64 = ((k as u64) * 2654435761u64) & 0xFFFFFFFFu64;
     h = ((h ^ (h >> 16u64)) * 2246822519u64) & 0xFFFFFFFFu64;
     (h ^ (h >> 13u64)) as usize
     ```
   - Overflow/UB check: verified in Python for `0, 1, 2, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE, 0xFFFFFFFF` (`OVERFLOW CHECK OK`; max product `0xFFFFFFFF * 0x9E3779B1 < 2^64`, masks to 32 bits before the second multiply, shift amounts `16` and `13` are `< 64`).
   - Probe distribution simulation (linear probing, 60–61% load):
     - `stride=1`: `N=150/cap=256` avg `1.53` max `8`; `N=600/cap=1024` avg `1.75` max `22`; `N=1200/cap=2048` avg `1.64` max `25`; `N=3000/cap=8192` avg `1.32` max `14`; `N=5000/cap=8192` avg `1.84` max `36` (was avg `29.34–955.61`, max `58–1910`).
     - `stride=2, 4, 5, 16`: avg `1.28–1.85`, max `6–37` across all sizes.
   - Confirmed O(1) amortized probing across sequential and strided `u32` IDs.

2. **F2 (`compiler/mir/drop.ax`) — FIXED**
   - `drop_closure_ty_fn_sym_changed` now sets:
     `known = st == 3u8 || (st == 1u8 && (unsafe { *u32_at((*c).clos_vals, slot) }) <= ty_v);`
   - Verified all 4 states (`0`, `1` with `val <= ty_v` vs `val > ty_v`, `2`, `3`) and interaction with `drop_clos_extend`: rebinding with a lower `ty_v` replaces any higher recorded `ty_v` for `new_sym`, preserving the lowest-type-ID invariant matching `drop_scan_closure_ty`.

### Checks performed

1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799v`**: exit `0`, no `REFUSED`.
   - Stages: `_workspaces/reports/T799v-qa.md`, `_workspaces/reports/T799v-report.md`, `compiler/backend/session.ax`, `compiler/mir/builder.ax`, `compiler/mir/drop.ax`.
   - Note: `ignored line in T799v-report.md Files changed: STATUS: COMPLETE round=1` (harmless trailing line).
2. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`**: 2 pre-existing problems (`T559y`, `T559z`), 0 new problems.
3. **`python tools/axiom0_parse_check.py --root build-snap-T799v`**: `AXIOM0-PARSE OK: axiom0 reads the Windows compiler bundle`, exit `0`.
4. **`_workspaces/baseline-failures.txt`**: no `build_scaling` entry present (already removed in `e1ac110b`).
5. **`python ..\.claude\skills\axiom-tasks\scripts\build_locked.py -- python tools/build_axiomc.py --stage 3`** (in `build-snap-T799v`):
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == f0ac2f02129797da2266b3d7fc785c26e3715f99b8157209f091f18e2d947508` (`8483328` bytes, reused).
   - `BUILD-AXIOMC OK`, exit `0`.
6. **`tests/perf/build_scaling` solo & loaded runs** (in `build-snap-T799v`, `build/axiomc2.exe`):
   - `-O1` solo 1: `build(150)=0.435s (med 0.460s)`, `build(600)=1.675s (med 1.784s)`, ratio `3.85 (med 3.88)`, `frame/ir=0.54`, `(frame+isel)/ir=0.97` — PASS
   - `-O1` solo 2: `build(150)=0.404s (med 0.471s)`, `build(600)=1.670s (med 1.708s)`, ratio `4.14 (med 3.63)`, `frame/ir=0.54`, `(frame+isel)/ir=0.98` — PASS
   - `-O1` solo 3: `build(150)=0.419s (med 0.442s)`, `build(600)=1.684s (med 1.705s)`, ratio `4.01 (med 3.86)`, `frame/ir=0.55`, `(frame+isel)/ir=0.98` — PASS
   - `-O0` solo 1: `build(150)=0.616s (med 0.629s)`, `build(600)=2.322s (med 2.394s)`, ratio `3.77 (med 3.80)`, `frame/ir=1.14`, `(frame+isel)/ir=1.32` — PASS
   - `-O0` solo 2: `build(150)=0.583s (med 0.611s)`, `build(600)=2.449s (med 2.577s)`, ratio `4.20 (med 4.22)`, `frame/ir=1.14`, `(frame+isel)/ir=1.32` — PASS
   - `-O0` solo 3: `build(150)=0.589s (med 0.596s)`, `build(600)=2.327s (med 2.372s)`, ratio `3.95 (med 3.98)`, `frame/ir=1.12`, `(frame+isel)/ir=1.30` — PASS
   - `-O0` loaded 1 (3 live Python CPU-burn workers): `build(150)=0.873s (med 0.929s)`, `build(600)=3.644s (med 3.690s)`, ratio `4.17 (med 3.97)` — PASS
   - `-O0` loaded 2 (3 live Python CPU-burn workers): `build(150)=0.887s (med 0.914s)`, `build(600)=3.542s (med 3.710s)`, ratio `3.99 (med 4.06)` — PASS
   - `-O0` loaded 3 (3 live Python CPU-burn workers): `build(150)=0.747s (med 0.798s)`, `build(600)=3.594s (med 3.665s)`, ratio `4.81 (med 4.59)` — PASS
   - Note: `-O1` `build(600)` is `1.670–1.684s`, faster than HEAD `1.868s`.
7. **Adversarial rehash + generic-closure drop test** (scratch script outside repo, `qa_t799v_adv.py`, temp dirs cleaned up):
   - `PASS [rehash_150]: interp == native -O1 (800 bytes, 151 lines)` (150 closures capturing droppable `Guard` structs + 150 distinct `[2]i64` const arrays; exact expected stdout matched).
   - `PASS [generic_closures]: interp == native -O1 (27 bytes, 6 lines)` (5 mono instantiations of `call_with<T>` capturing droppable `Guard`; exact expected stdout matched).
8. **`python tools/taskgate.py --task T799v --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\axiom\_workspaces\artifacts\axtest-cache" -j 2 --json-out "D:\projects\compiler\axiom\_workspaces\artifacts\taskgate-T799v-r1.json"`** (in `build-snap-T799v`):

### taskgate T799v (`tools/taskgate.py`), compiler `D:/projects/compiler/axiom/build-snap-T799v/build/axiomc2.exe`

- root `D:/projects/compiler/axiom/build-snap-T799v`, HEAD `cd4e3157c1a0`, compiler `D:/projects/compiler/axiom/build-snap-T799v/build/axiomc2.exe`, `-j 2` (explicit upper bound)
- platform `windows-x86_64`; baseline file `D:\projects\compiler\axiom\build-snap-T799v\_workspaces\baseline-failures.txt`; skipped 13 result(s); windows-only ids not selected: 0; exclude-requires axiom0-internal
- memory budget 6.1 GB (0.8 x 7.6 GB available at start); peak reserved 2.0 GB, max 2 tests in flight, 0 oversize test(s) ran alone
- change set: 5 file(s) (working tree of build-snap-T799v vs HEAD)
  - `_workspaces/reports/T799v-qa.md`
  - `_workspaces/reports/T799v-report.md`
  - `compiler/backend/session.ax`
  - `compiler/mir/builder.ax`
  - `compiler/mir/drop.ax`
- planned: 635 ids (own 4, affected 598, smoke 38; deduplicated), 23 under selfhost/; ETA <= 21m07s at -j 2
- wall time: 1106.3 s (axtest 1078.0 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 4 | 4 | 4 | 0 | 0 | 0 | 0 |
| affected | 598 | 1026 | 1011 | 2 | 13 | 0 | 0 |
| smoke | 38 | 59 | 59 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 635 | 1084 | 1069 | 2 | 13 | 0 | 0 |

- `Cache`: `CACHED 0, miss 258, uncacheable 377, stored 243, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE`: 18 in the run; 0 in the task's own/changed tests
- `archcheck`: clean (exit 0) `534 files scanned, 0 violations`
- `smoke-check (tests/smoke.list)`: OK; est. worst-case draw 90 s
- `memgate`: PASS (exit 0, 7.5 s, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.1 (-12.2 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (-1.8 %) | 0.85 (+0.1 %) | 10.2 (-12.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 11.19 (-14.0 %) | 18.92 (-23.0 %) | 28.2 (-26.9 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.30 (-1.7 %) | 45.40 (-0.7 %) | 56.8 (-3.7 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.20 (-0.2 %) | 27.05 (+0.4 %) | 50.1 (-16.9 %) | rss_mb<=192 | PASS |

- `axtest`: `TOTAL 1084 PASS 1069 FAIL 2 SKIP 13 XFAIL 0` (exit 1)
- `Baseline`: `NEW FAILURES: selfhost/backend/qa_backend_native.ax` (modes `native`, `native-O1`) — compared JSON `failures` directly against round 0 (`taskgate-T799v.json` vs `taskgate-T799v-r1.json`): **identical `id`, `mode`, and `stderr`** (`same_stderr=True` for both modes), already proven pre-existing at pre-T799v HEAD `cd4e315` (`4e3f6be3d1a2e3ac`) from T599v `940b57c2`. **Zero new failures introduced by T799v.**

### Notes

- Round-0 mutation check on `build_scaling_o1.test` remains valid (`tests/perf/build_scaling/` untouched in round 1).
- No files were added or modified outside `_workspaces/reports/T799v-qa.md`; no commits/pushes made.

VERDICT: PASS round=1
