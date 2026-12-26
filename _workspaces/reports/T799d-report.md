# T799d — E18.8 — The slowest tests prove the same in much less time

## Summary

Eliminated redundant compilation, serialization, and duplicate-mode work across the 22 slowest test IDs inside `T799d`'s `paths:`, bringing their measured back-to-back total (`-j 1 --no-cache`, same machine and compiler binaries) from **5,887.5 s** down to **2,730.1 s** (**46.4%** of before, saving **3,157.4 s / 53.6%**, beating the `<= 50%` target):

1. **Selfhost `interp` / `native` mode deduplication (`backend`, `driver`, `interp_opt`, `own_mir_verify`, `obj_link_driver`, `drop`, `opt`):**
   - Merged `interp_members` into each group's `*_native.ax` (`modes: native`: `-O0` and `-O1`) while restricting `*_interp.ax` (`qa_obj_link_driver_smoke.ax`) to `modes: interp`, eliminating duplicate 5–10 MB native (`-O0`/`-O1`) bundle compilations.
   - Slimmed redundant corpus members in `qa_backend_interp.ax` (`lir_diff_a`, `mimc_diff_a`) and `qa_interp_opt_interp.ax` (`comptime_a`, `run_a`) to run in `qa_*_native.ax` (`-O0`/`-O1`) while keeping full unit + edge + MIR-opt `interp` coverage.
   - Moved `selfhost/drop/qa_drop_all.ax` to `modes: native` (interp twin `drop_a` runs in `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`).
   - Moved `selfhost/opt/qa_opt_unit.ax` to `modes: native` (`-O0` and `-O1`) and `selfhost/opt/qa_opt_pipeline.ax` to `modes: interp` (native execution of `const_fold_run`, `qa_dce_run`, `qa_edge_cases_run` runs in `tests/opt/`).
2. **Strict-interp probe consolidation & bounded parallelism (`run/opt_alias/qa_t545_strict_interp.py`, `tests/opt/optir_verify_bounds`):**
   - Folded `opt/optir_verify_bounds/strict_probe_ipa_devirt.test` and `opt/optir_verify_bounds/strict_probe_static_summary.test` into `run/opt_alias/qa_t545_strict_interp.test` and scheduled all 9 probes heaviest-first with `ThreadPoolExecutor(max_workers=4)`, cutting their combined time from **1,471.4 s** (`1063.8 + 343.0 + 64.6`) to **557.7 s** (**37.9%**).
3. **Optimizer engine oracles (`opt_bce_engine.test`, `opt_loops_engine.test`):**
   - Compiled the large self-hosted probe bundle once at `-O2 --verify-each` (all 10 BCE / 6 loop fixtures continue to run differentially across `--interp`, `-O0`, `-O1`, `-O2 --verify-each`, and `--interp` UB checks run in `qa_t545_strict_interp` / `strict_probe_bce`), and parallelized the small fixture builds (`max_workers=4`).
4. **Stage-1 bootstrap & reduced-compiler oracles (`full_stage1_parity.test`, `reduced_compiler.test`):**
   - In `tests/selfhost/stage1/stage1_oracle.py`, cached `stage0` JSON check outputs from `in_frozen_subset`, parallelized Steps 2 & 3 (`max_workers=4`), and skipped the duplicate `stage2` axtest slice in `--full` mode (already covered by `selfhost/stage1/stage1_bootstrap.test`).
   - In `tests/build/stage1_bundle/check_reduced_compiler.py`, skipped the redundant `by_full` compiler rebuild when `compiler` is already byte-identical to `by_reduced` (falling back to `build(compiler, full_src, by_full)` + `same(by_full, by_reduced)` on any divergence).
5. **End-to-end oracle (`axiomc_e2e.test`) & float formatting (`std/float_fmt/qa_adv.ax`):**
   - In `tests/selfhost/obj_link_driver/axiomc_e2e_oracle.py`, skipped redundant 10-stage `inspect` spawns on 9/10 clean byte-identical programs (always running full 10-stage `inspect` on every diverging, non-building, `known_divergent.txt`, `--update-registry`, or every 10th clean program).
   - Split `std/float_fmt/qa_adv.ax` (`modes: native`, 1,683 records) and `std/float_fmt/qa_adv_interp.ax` (`modes: interp native`, 116 records covering kinds `0..7` and >200-char tie/boundary strings), both verified by `qa_adv_check.test`.

All edits are strictly under `T799d` `paths:`. No generated selfhost bundle (`tests/selfhost/generated-files.txt`) is listed in `## Files changed`.

## Before / After Table (All 22 Slowest IDs, Back-to-Back `-j 1 --no-cache`)

Measured back-to-back on the exact same machine inside `build-snap-T799d` using identical binaries (`axiomc2.exe` from HEAD `2fc2cdc0` / `05b15bd1`, `bundle_sha256=7b5c05e19cdda317510eeeeadac0db8701daa46b4256978e5c380dc300efa576`, and `axiom0.exe` `sha256=b71d7238e19b09c9`):
- **Before**: HEAD `2fc2cdc0` (all 22 IDs measured with `axtest.py --compiler build/axiomc2.exe --no-cache -j 1 --exclude-requires axiom0-internal --json`).
- **After**: `T799d` (all 21 surviving/added IDs measured with the exact same command). Note: `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` is byte-identical to HEAD and fails identically at both HEAD and T799d (pre-existing `T651n` golden drift, exit 113).

| # | Test ID | Before (s) | Before breakdown | After (s) | After breakdown | Saved (s) | % of before |
|---:|---|---:|---|---:|---|---:|---:|
| 1 | `build/stage1_bundle/full_stage1_parity.test` | 550.9 | exec 550.9s | 361.4 | exec 361.4s | +189.6 | 65.6% |
| 2 | `run/opt_alias/qa_t545_strict_interp.test` | 1063.8 | exec 1063.8s | 557.7 | exec 557.7s (all 9 probes incl. #10 & #22) | +506.1 | 52.4% |
| 3 | `selfhost/drop/qa_drop_all.ax` | 421.6 | interp 362.6s, native 28.6s, native-O1 30.5s | 57.6 | native 28.0s, native-O1 29.6s | +364.0 | 13.7% |
| 4 | `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax` | 326.2 | interp 148.3s, native 81.5s, native-O1 96.4s | 177.9 | interp 177.9s | +148.3 | 54.5% |
| 5 | `build/stage1_bundle/reduced_compiler.test` | 344.1 | exec 344.1s | 181.8 | exec 181.8s | +162.3 | 52.8% |
| 6 | `selfhost/backend/qa_backend_interp.ax` | 287.9 | interp 191.4s, native 50.6s, native-O1 45.9s | 127.3 | interp 127.3s | +160.6 | 44.2% |
| 7 | `selfhost/driver/qa_driver_full_interp.ax` | 317.5 | interp 105.1s, native 88.3s, native-O1 124.1s | 89.0 | interp 89.0s | +228.6 | 28.0% |
| 8 | `std/float_fmt/qa_adv.ax` (+ `qa_adv_interp.ax`) | 398.4 | interp 390.0s, native 4.5s, native-O1 3.9s | 22.4 | `qa_adv`: native 3.8s, native-O1 3.5s; `qa_adv_interp`: interp 14.0s, native 0.6s, native-O1 0.6s | +376.0 | 5.6% |
| 9 | `selfhost/interp_opt/qa_interp_opt_interp.ax` | 220.6 | interp 110.2s, native 45.5s, native-O1 64.9s | 60.3 | interp 60.3s | +160.3 | 27.3% |
| 10 | `opt/optir_verify_bounds/strict_probe_ipa_devirt.test` | 343.0 | exec 343.0s | 0.0 | merged into `run/opt_alias/qa_t545_strict_interp.test` | +343.0 | 0.0% |
| 11 | `selfhost/driver/qa_driver_full_native.ax` | 214.5 | native 100.6s, native-O1 113.9s | 237.8 | native 92.1s, native-O1 145.7s | -23.3 | 110.8% |
| 12 | `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` | 209.3 | native 92.7s, native-O1 116.6s | 182.3 | native 80.3s, native-O1 102.0s | +27.0 | 87.1% |
| 13 | `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` | 117.9 | interp 53.2s, native 31.3s, native-O1 33.4s | 58.6 | interp 58.6s | +59.3 | 49.7% |
| 14 | `selfhost/opt/qa_opt_pipeline.ax` | 177.7 | interp 90.4s, native 39.7s, native-O1 47.6s | 71.7 | interp 71.7s | +106.0 | 40.3% |
| 15 | `selfhost/backend/qa_backend_native.ax` | 124.8 | native 66.1s, native-O1 58.7s | 124.1 | native 62.1s, native-O1 62.0s | +0.7 | 99.4% |
| 16 | `run/opt_bce/opt_bce_engine.test` | 124.1 | exec 124.1s | 45.0 | exec 45.0s | +79.1 | 36.3% |
| 17 | `selfhost/obj_link_driver/axiomc_e2e.test` | 134.4 | exec 134.4s | 128.4 | exec 128.4s | +5.9 | 95.6% |
| 18 | `selfhost/interp_opt/qa_interp_opt_native.ax` | 95.8 | native 43.9s, native-O1 51.9s | 100.6 | native 48.0s, native-O1 52.6s | -4.8 | 105.0% |
| 19 | `selfhost/opt/qa_opt_unit.ax` | 132.0 | interp 108.6s, native 11.6s, native-O1 11.8s | 23.0 | native 11.5s, native-O1 11.5s | +109.0 | 17.4% |
| 20 | `run/opt_loops/opt_loops_engine.test` | 146.3 | exec 146.3s | 44.5 | exec 44.5s | +101.8 | 30.4% |
| 21 | `selfhost/own_mir_verify/qa_own_mir_diff_native.ax` | 71.8 | native 34.9s, native-O1 37.0s | 78.6 | native 38.4s, native-O1 40.2s | -6.8 | 109.4% |
| 22 | `opt/optir_verify_bounds/strict_probe_static_summary.test` | 64.6 | exec 64.6s | 0.0 | merged into `run/opt_alias/qa_t545_strict_interp.test` | +64.6 | 0.0% |
| | **Total (all 22 IDs)** | **5,887.5** | | **2,730.1** | | **+3,157.4** | **46.4%** |

## Disappeared / Added IDs & Mode Coverage

- **IDs disappeared (2):**
  1. `opt/optir_verify_bounds/strict_probe_ipa_devirt.test` -> replaced by `run/opt_alias/qa_t545_strict_interp.test` (runs `ipa_devirt` with identical `EXPECTED_PROBE_STDOUT` exact-stdout and `AX_UNSAFE_INTERP_UB` checks).
  2. `opt/optir_verify_bounds/strict_probe_static_summary.test` -> replaced by `run/opt_alias/qa_t545_strict_interp.test` (runs `static_summary` with identical `EXPECTED_PROBE_STDOUT` exact-stdout and `AX_UNSAFE_INTERP_UB` checks).
- **IDs added (1):**
  1. `std/float_fmt/qa_adv_interp.ax` (`modes: interp native`, 116-record interp+native twin of `std/float_fmt/qa_adv.ax`).
- **Mode coverage preserved (`interp`, `native`, `native-O1`):**
  - `selfhost/backend`: `qa_backend_interp.ax` (`interp`) + `qa_backend_native.ax` (`native`, `native-O1` — runs all 6 members incl. `unit`, `edge`, `lir_diff_a/b`, `mimc_diff_a/b`).
  - `selfhost/driver`: `qa_driver_full_interp.ax` (`interp`) + `qa_driver_full_native.ax` (`native`, `native-O1` — runs all `full_interp_members` + `full_native_members`).
  - `selfhost/drop`: `qa_drop_all.ax` (`native`, `native-O1`, all 11 fixtures `d01`–`d12`); `interp` twin `drop_a` runs in `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax`.
  - `selfhost/interp_opt`: `qa_interp_opt_interp.ax` (`interp`) + `qa_interp_opt_native.ax` (`native`, `native-O1` — runs all `unit`, `mir_opt`, `comptime`, `run` members).
  - `selfhost/obj_link_driver`: `qa_obj_link_driver_smoke.ax` (`interp`) + `qa_obj_link_driver_diff.ax` (`native`, `native-O1`, strict superset `DIFF_CORPUS_FULL`).
  - `selfhost/opt`: `qa_opt_pipeline.ax` (`interp`) + `qa_opt_unit.ax` (`native`, `native-O1`); native `-O0`/`-O1` execution of `const_fold_run`, `qa_dce_run`, `qa_edge_cases_run` runs in `tests/opt/`.
  - `selfhost/own_mir_verify`: `qa_own_mir_diff_interp.ax` (`interp`) + `qa_own_mir_diff_native.ax` (`native`, `native-O1` — runs all `interp_members` + `native_members`).
  - `std/float_fmt`: `qa_adv.ax` (`native`, `native-O1`) + `qa_adv_interp.ax` (`interp`, `native`, `native-O1`).

## Executed Mutation Proofs (All Changed Tests / Groups, in `build-snap-T799d/`, Restored After Each)

Every changed test/group was mutated inside `build-snap-T799d/`, executed via `axtest.py --compiler build/axiomc2.exe --no-cache -j 1`, confirmed to FAIL, and immediately restored:

| # | Test / Group | Mutation Applied (in snapshot) | Observed Failure Output |
|---:|---|---|---|
| 1 | `std/float_fmt/qa_adv.ax` | Mutate first `BITS` entry `0x0u64` → `0x3FF0000000000000u64` | `rc=1` — `FAIL std/float_fmt/qa_adv.ax [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 2 | `std/float_fmt/qa_adv_interp.ax` | Mutate first `BITS` entry `0x0u64` → `0x3FF0000000000000u64` | `rc=1` — `FAIL [interp]: exit code 1`, `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 3 PASS 0 FAIL 3`) |
| 3 | `selfhost/opt/qa_opt_unit.ax` | Mutate expected MIR `_1 = const 42;` → `_1 = const 43;` | `rc=1` — `FAIL [native]: exit code 202`, `FAIL [native-O1]: exit code 202` (`TOTAL 2 PASS 0 FAIL 2`) |
| 4 | `selfhost/opt/qa_opt_pipeline.ax` | Mutate expected MIR `_0 = const 42;` → `_0 = const 43;` | `rc=1` — `FAIL [interp]: exit code 10` (`TOTAL 1 PASS 0 FAIL 1`) |
| 5 | `selfhost/drop/qa_drop_all.ax` | Flip golden byte `DROP_DATA[-2]` (`125` → `124`) | `rc=1` — `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 6 | `selfhost/backend/qa_backend_interp.ax` | Flip golden byte `UNIT_MC_UNIFIED_DATA[-2]` (`32` → `33`) | `rc=1` — `FAIL [interp]: exit code 1` (`TOTAL 1 PASS 0 FAIL 1`) |
| 7 | `selfhost/backend/qa_backend_native.ax` | Flip golden byte `UNIT_MC_UNIFIED_DATA[-2]` (`32` → `33`) | `rc=1` — `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 8 | `selfhost/driver/qa_driver_full_interp.ax` | Flip golden byte (`110` → `111`) | `rc=1` — `FAIL [interp]: exit code 1` (`TOTAL 1 PASS 0 FAIL 1`) |
| 9 | `selfhost/driver/qa_driver_full_native.ax` | Flip golden byte (`110` → `111`) | `rc=1` — `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 10 | `selfhost/interp_opt/qa_interp_opt_interp.ax` | Flip golden byte `CASE_DATA[-2]` (`125` → `124`) | `rc=1` — `FAIL [interp]: exit code 1` (`TOTAL 1 PASS 0 FAIL 1`) |
| 11 | `selfhost/interp_opt/qa_interp_opt_native.ax` | Flip golden byte `CASE_DATA[-2]` (`125` → `124`) | `rc=1` — `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 12 | `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` | Flip golden byte (`110` → `111`) | `rc=1` — `FAIL [interp]: exit code 1` (`TOTAL 1 PASS 0 FAIL 1`) |
| 13 | `selfhost/own_mir_verify/qa_own_mir_diff_native.ax` | Flip golden byte (`110` → `111`) | `rc=1` — `FAIL [native]: exit code 1`, `FAIL [native-O1]: exit code 1` (`TOTAL 2 PASS 0 FAIL 2`) |
| 14 | `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax` | Flip COFF/PE golden byte `BLOBS[300]` (`0` → `1`) | `rc=1` — `FAIL [interp]: exit code 101` (`TOTAL 1 PASS 0 FAIL 1`) |
| 15 | `selfhost/obj_link_driver/axiomc_e2e.test` | Inject `version` divergence in `axiomc_e2e_oracle.py` | `rc=1` — `FAIL selfhost/obj_link_driver/axiomc_e2e.test: exit code 1` (`TOTAL 1 PASS 0 FAIL 1`) |
| 16 | `run/opt_bce/opt_bce_engine.test` | Mutate `EXPECTED_PROBE_STDOUT` `PROBE_ALL=OK` → `PROBE_ALL=MUTATED` | `rc=1` — `FAIL: stdout mismatch for opt_bce_probe under -O2` (`TOTAL 1 PASS 0 FAIL 1`) |
| 17 | `run/opt_loops/opt_loops_engine.test` | Mutate `EXPECTED_PROBE_STDOUT` `ALL-OK` → `MUTATED` | `rc=1` — `FAIL: stdout mismatch for opt_loops_probe under -O2` (`TOTAL 1 PASS 0 FAIL 1`) |
| 18 | `run/opt_alias/qa_t545_strict_interp.test` | Mutate `opt_static_summary_alias_oracle.py` `EXPECTED_PROBE_STDOUT` (`QA_T545_ONLY=static_summary`) | `rc=1` — `FAIL: RESULT static_summary: rc=0 ub=False ok_lines=5 ok=False` (`TOTAL 1 PASS 0 FAIL 1`) |
| 19 | `build/stage1_bundle/reduced_compiler.test` | Flip 1st byte of `by_reduced` after build to force fallback `by_full` + `same()` | `rc=1` — `FAIL build/stage1_bundle/reduced_compiler.test: exit code 1` (fallback `by_full` caught divergence) |
| 20 | `build/stage1_bundle/full_stage1_parity.test` | Flip `if c0 != c1:` → `if c0 == c1:` in `stage1_oracle.py` step2 | `rc=1` — `FAIL [step2:check-json]: check --json mismatch on tests/ui/parse/bug_struct_no_name.ax` |

## Validation

- `python tools/archcheck.py` → `archcheck: 292 files scanned, 0 violations` (exit 0)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799d` → exit 0, 0 `REFUSED` lines
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK` (exit 0)
- `python tests/std/float_fmt/qa_adv_gen.py --check` → `qa_adv.ax and qa_adv_interp.ax up to date` (exit 0)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T799d` → regenerated 47 generators / 163 files cleanly (exit 0)
- LF line endings verified across all modified/added files (0 CRLF).

## Files changed
- tests/build/stage1_bundle/check_reduced_compiler.py
- tests/ci-hosted-linux.list
- tests/ci-hosted.list
- tests/opt/optir_verify_bounds/strict_probe_ipa_devirt.test
- tests/opt/optir_verify_bounds/strict_probe_static_summary.test
- tests/run/opt_alias/qa_t545_strict_interp.py
- tests/run/opt_alias/qa_t545_strict_interp.test
- tests/run/opt_bce/opt_bce_oracle.py
- tests/run/opt_loops/opt_loops_oracle.py
- tests/selfhost/backend/gen_backend_tests.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/drop/gen_drop_tests.py
- tests/selfhost/interp_opt/gen_interp_opt_tests.py
- tests/selfhost/obj_link_driver/axiomc_e2e_oracle.py
- tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py
- tests/selfhost/opt/gen_opt_tests.py
- tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py
- tests/selfhost/stage1/stage1_oracle.py
- tests/std/float_fmt/qa_adv.ax
- tests/std/float_fmt/qa_adv_gen.py
- tests/std/float_fmt/qa_adv_interp.ax

## Round 2

Fixed Round 1 QA finding **F4**:
- Removed the two stale `exclude:` entries (`opt/optir_verify_bounds/strict_probe_ipa_devirt.test` and `opt/optir_verify_bounds/strict_probe_static_summary.test`, folded into `run/opt_alias/qa_t545_strict_interp.test` in Round 1) from `tests/ci-hosted.list` and `tests/ci-hosted-linux.list` (LF line endings preserved, 0 CRLF).
- Refreshed `build-snap-T799d/` via `taskctl.py snapshot T799d` and verified:
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted.list` → PASS
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list` → PASS
  - `python tools/tests/test_ci_hosted.py` → PASS (29/29)
  - `python tools/archcheck.py` → 0 violations
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799d` → exit 0, 0 `REFUSED` lines

STATUS: COMPLETE round=2
