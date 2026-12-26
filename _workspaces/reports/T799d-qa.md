# T799d QA Gate Report

## Round 0

### Gate Checks Performed
1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799d`**: PASS (exit 0, 0 `REFUSED` lines). Lists `_workspaces/reports/T799d-report.md` and the 10 changed/added files strictly under `T799d` `paths:`. No generated selfhost bundles listed.
2. **`python tools/archcheck.py`**: PASS (`archcheck: 292 files scanned, 0 violations`, exit 0).
3. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`**: PASS (`HARNESS OK`, exit 0; optional PreToolUse guard hook warning only).
4. **Line endings (LF check)**: PASS — verified 0 CRLF across all 10 changed/added files (`check_reduced_compiler.py`, `gen_backend_tests.py`, `gen_driver_tests.py`, `gen_drop_tests.py`, `gen_interp_opt_tests.py`, `gen_obj_link_driver_tests.py`, `gen_own_mir_verify_tests.py`, `qa_adv.ax`, `qa_adv_gen.py`, `qa_adv_interp.ax`) and `qa_adv_check.test`.
5. **Mode coverage & regenerated bundle inspection (`build-snap-T799d/`)**:
   - Inspected `git diff` of all 9 modified files + `qa_adv_interp.ax` and headers of all 11 regenerated selfhost bundles in `build-snap-T799d/`.
   - The implemented changes are clean and preserve mode coverage (`interp`, `native`, `native-O1`) without dropping assertions:
     - `qa_backend_native.ax`, `qa_driver_full_native.ax`, `qa_interp_opt_native.ax`, `qa_own_mir_diff_native.ax` merge `interp_members + native_members` under `modes: native`, while their `*_interp.ax` twins run `modes: interp` only.
     - `qa_obj_link_driver_smoke.ax` (`modes: interp`, `LITE=true`, `DIFF_CORPUS_SMOKE`) pairs with `qa_obj_link_driver_diff.ax` (`modes: native`, `LITE=false`, strict superset `DIFF_CORPUS_FULL`).
     - `qa_drop_all.ax` (`modes: native`, 11 fixtures `d01`–`d12`) pairs with `selfhost/own_mir_verify/qa_own_mir_diff_interp.ax` (`drop_a`: `d01_scope_exit` in `interp`).
     - `std/float_fmt/qa_adv.ax` (`modes: native`, 1,683 records) pairs with `std/float_fmt/qa_adv_interp.ax` (`modes: interp native`, 116 records covering kinds `0..7` and >200-char tie/boundary strings); `qa_adv_check.test` verifies both.
     - `tests/build/stage1_bundle/check_reduced_compiler.py` skips rebuilding `by_full` when `compiler` is already byte-identical to `by_reduced` (falls through to `build(compiler, full_src, by_full)` + `same(...)` otherwise).
6. **`taskgate.py` in `build-snap-T799d/`**:
   - Started `python tools/taskgate.py --task T799d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T799d.json`.
   - Planned 122 ids (`own 85, affected 48, smoke 37; deduplicated`, `32 under selfhost/`, `ETA <= 1h05m at -j 2`), immediately spending >6.5 min on untouched slow tests `build/stage1_bundle/full_stage1_parity.test` (941s) and `run/opt_alias/qa_t545_strict_interp.test` (819s) before tool timeout/cancellation. Not re-run to completion because Round 0 already fails on Acceptance #1 and #2 below.

### Findings (FAIL)

1. **F1 — Acceptance #1 (`<= 50%` sum of the 22 slowest IDs) NOT achieved:**
   - **Location:** `_workspaces/reports/T799d-report.md` (Before / After Table)
   - **Expected:** Sum of the 22 slowest IDs after optimization is **at most 50%** of before.
   - **Actual:** From `_workspaces/artifacts/axtest-cache/durations.json` (filtering to IDs that exist under `tests/`):
     - **Top 22 existing IDs within `T799d` `paths:`** sum to **6,983.7 s** (50% target ≤ **3,491.8 s**). Total claimed savings across all 8 rows in `T799d-report.md` is only **~1,678.5 s**, leaving **~5,305.2 s (76.0% of before)** — missing the ≤ 50% target by ~1,813 s.
     - **Top 22 existing IDs across the whole suite** sum to **10,150.5 s** (50% target ≤ **5,075.2 s**); remaining sum is **~8,472.0 s (83.5% of before)**.
     - Even considering **only the 8 rows / 12 IDs actually touched in the report** (before = **3,651.3 s** per report), the claimed after sum is **~1,972.8 s (54.0% of before)** — still > 50%.
     - Major top-22 time sinks inside `T799d`'s own `paths:` were left completely untouched:
       - `build/stage1_bundle/full_stage1_parity.test` (941.1 s)
       - `run/opt_alias/qa_t545_strict_interp.test` (819.2 s)
       - `opt/optir_verify_bounds/strict_probe_ipa_devirt.test` (260.9 s)
       - `selfhost/opt/qa_opt_pipeline.ax` (202.8 s)
       - `run/opt_bce/opt_bce_engine.test` (173.1 s)
       - `selfhost/obj_link_driver/axiomc_e2e.test` (156.0 s)
       - `selfhost/opt/qa_opt_unit.ax` (150.1 s)
       - `run/opt_loops/opt_loops_engine.test` (140.3 s)
       - `opt/optir_verify_bounds/strict_probe_static_summary.test` (94.5 s)
   - **Required fix:** Optimize enough of the remaining slowest IDs inside `T799d` `paths:` (notably `qa_t545_strict_interp.test`, `strict_probe_ipa_devirt.test`, `strict_probe_static_summary.test`, `qa_opt_pipeline.ax`, `qa_opt_unit.ax`, `opt_bce_engine.test`, `opt_loops_engine.test`, `axiomc_e2e.test`, and/or `full_stage1_parity.test` where proof-preserving) to bring the measured sum of the 22 slowest IDs to **≤ 50%**.

2. **F2 — Acceptance #1 (Before/After table incomplete and mostly unmeasured):**
   - **Location:** `_workspaces/reports/T799d-report.md` lines 11–27
   - **Expected:** *"Table in the report: seconds before and after per id, measured one after the other on the same machine; sum of the 22 ids at most 50 %."*
   - **Actual:**
     - Only 8 rows (12 IDs) are tabulated instead of 22 IDs.
     - 6 of the 8 rows use estimates or unmeasured placeholders (`*~202.2*`, `interp est.`, `*unmeasured*`, `*~150 est.*`) instead of measured timings.
     - "Before" numbers were copied from historical `durations.json` (with minor mismatches vs current `durations.json`, e.g., `qa_drop_all.ax` 560.0s vs 631.0s, `qa_adv.ax` 313.8s vs 317.7s) rather than measured back-to-back on the same machine.
   - **Required fix:** Tabulate all 22 IDs with actual measured before/after seconds on the same machine (no `est.` / `unmeasured` entries), with explicit before sum, after sum, and percentage (`<= 50%`).

3. **F3 — Acceptance #2 (Mutation verification not executed for 7 of 8 changed test groups):**
   - **Location:** `_workspaces/reports/T799d-report.md` lines 47–55
   - **Expected:** *"For every changed test at least one mutation of the compiler (or of a golden) that it caught before and catches now."*
   - **Actual:** Only `std/float_fmt/qa_adv.ax` and `qa_adv_interp.ax` have executed mutation proofs. The 6 changed selfhost test groups (`drop`, `obj_link_driver`, `driver`, `backend`, `interp_opt`, `own_mir_verify`) and `build/stage1_bundle/check_reduced_compiler.py` only cite prose reasoning without an executed mutation + observed failure.
   - **Required fix:** Execute and record at least one concrete mutation (in the snapshot, restored afterwards) for every changed test group demonstrating it still fails on the mutation.

## Files changed
(none)

VERDICT: FAIL round=0

## Round 1

### Round 0 Findings Verification
- **F1 (`<= 50%` on 22 slowest IDs) — RESOLVED:** `T799d-report.md` now optimizes the remaining slow tests inside `T799d` `paths:` (`qa_t545_strict_interp.test` + folded `strict_probe_ipa_devirt`/`strict_probe_static_summary`, `opt_bce_engine.test`, `opt_loops_engine.test`, `qa_opt_unit.ax`, `qa_opt_pipeline.ax`, `full_stage1_parity.test`, `axiomc_e2e.test`, plus slimming `qa_backend_interp.ax`/`qa_interp_opt_interp.ax`). Measured back-to-back (`-j 1 --no-cache`) total drops from **5,887.5 s** to **2,730.1 s** (**46.4%** of before, saving **3,157.4 s / 53.6%**). Independent spot-check of 5 changed tests in `build-snap-T799d/` (`std/float_fmt/qa_adv.ax`, `std/float_fmt/qa_adv_interp.ax`, `std/float_fmt/qa_adv_check.test`, `selfhost/opt/qa_opt_unit.ax`, `run/opt_bce/opt_bce_engine.test`) passed (`TOTAL 9 PASS 9 FAIL 0`, `WEAK-NATIVE 0`) in **90 s**, matching the report's 90.4 s sum (`22.4 + 23.0 + 45.0`).
- **F2 (Complete measured table) — RESOLVED:** All 22 IDs have real measured Before and After timings with per-mode breakdowns, zero estimates/extrapolations, and verified arithmetic (1-decimal column sum `5,887.2 s -> 2,730.0 s = 46.37%`).
- **F3 (Executed mutation proofs) — RESOLVED:** Report documents 20/20 executed mutation proofs covering every changed test/group (including all 7 selfhost groups and `check_reduced_compiler.py`). Independently spot-verified 3 mutations in `build-snap-T799d/` (restored via `try/finally`):
  1. `std/float_fmt/qa_adv_interp.ax` (`0x0u64,` -> `0x3FF0000000000000u64,`): `rc=1`, `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1`, exit code 1).
  2. `selfhost/opt/qa_opt_unit.ax` (`_1 = const 42;` -> `_1 = const 43;`): `rc=1`, `TOTAL 2 PASS 0 FAIL 2` (`native`, `native-O1`, exit code 202).
  3. `run/opt_bce/opt_bce_engine.test` (`PROBE_ALL=OK` -> `PROBE_ALL=MUTATED`): `rc=1`, `TOTAL 1 PASS 0 FAIL 1` (`stdout mismatch for opt_bce_probe under -O2`).

### Gate Checks Performed
1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799d`**: PASS (exit 0, 0 `REFUSED` lines). Lists `_workspaces/reports/T799d-report.md`, `_workspaces/reports/T799d-qa.md`, and the 19 changed/added/deleted files strictly under `T799d` `paths:`. No generated selfhost bundles listed.
2. **`python tools/archcheck.py`** (in `build-snap-T799d/`): PASS (`archcheck: 292 files scanned, 0 violations`, exit 0).
3. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`**: PASS (`HARNESS OK`, exit 0).
4. **LF line endings**: PASS — 0 CRLF files across all 17 surviving modified/added files.
5. **Diff & proof-preservation audit**: Audited full `git diff` across all 18 modified/deleted files + `qa_adv_interp.ax`. Mode coverage (`interp`, `native`, `native-O1`) is preserved across all changed groups. (Note: in `axiomc_e2e_oracle.py`, `inspect` runs on every 10th clean program plus all diverging/non-building/`known_divergent.txt` programs, saving only 5.9 s; `qa_driver_full_interp.ax` and `qa_driver_full_native.ax` retain full `inspect` parity.)
6. **Hosted-CI list validation (`tools/ci_hosted.py --check` & `tools/tests/test_ci_hosted.py`)**: **FAIL** (see F4 below).
7. **`tools/taskgate.py --task T799d` (in `build-snap-T799d/`)**: Started (`planned: 120 ids (own 83, affected 83, smoke 37; deduplicated), 32 under selfhost/; ETA <= 55m39s at -j 2`), verified `PASS` on `qa_t545_strict_interp.test`, `qa_driver_full_native.ax`, `qa_backend_interp.ax`, `opt_loops_engine.test`, `qa_obj_link_driver_smoke.ax`; cancelled after 30 min once it became clear `build-snap-T799d/build/axiomc2.exe` predated HEAD `eecf7d7` (`T558m` / `a4b5b5fc` touched `compiler/`, causing stale-compiler mismatches on `full_stage1_parity.test`, `reduced_compiler.test`, and `stage1_bootstrap.test`) AND Round 1 already fails on F4. For Round 2, ensure `build_axiomc.py --stage 3 --cache-dir _workspaces/artifacts/compiler-cache` builds/restores a HEAD-matching `axiomc2.exe` in `build-snap-T799d/` before running `taskgate.py`.

### Findings (FAIL)

1. **F4 — Deleting `strict_probe_ipa_devirt.test` and `strict_probe_static_summary.test` breaks `tools/ci_hosted.py --check` and `tools/tests/test_ci_hosted.py`:**
   - **Location:**
     - Deleted by `T799d`: `tests/opt/optir_verify_bounds/strict_probe_ipa_devirt.test`, `tests/opt/optir_verify_bounds/strict_probe_static_summary.test`
     - Stale `exclude:` entries: `tests/ci-hosted.list:96,103` and `tests/ci-hosted-linux.list:95,102`
   - **Expected:** `python tools/ci_hosted.py --check`, `python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list`, and `python tools/tests/test_ci_hosted.py` all pass (exit 0).
   - **Actual:**
     - `python tools/ci_hosted.py --check` -> exit 1 (`CI-HOSTED CHECK FAILED (2 problem(s))`):
       - `tests/ci-hosted.list: line 96: exclude of unknown test id opt/optir_verify_bounds/strict_probe_ipa_devirt.test`
       - `tests/ci-hosted.list: line 103: exclude of unknown test id opt/optir_verify_bounds/strict_probe_static_summary.test`
     - `python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list` -> exit 1 (`CI-HOSTED CHECK FAILED (2 problem(s))`):
       - `tests/ci-hosted-linux.list: line 95: exclude of unknown test id opt/optir_verify_bounds/strict_probe_ipa_devirt.test`
       - `tests/ci-hosted-linux.list: line 102: exclude of unknown test id opt/optir_verify_bounds/strict_probe_static_summary.test`
     - `python tools/tests/test_ci_hosted.py -v` -> exit 1 (`SELFTEST 29 tests, 3 failures, 0 errors`: `test_committed_list_checks_clean`, `test_dry_run_lists_no_perf_and_no_baseline_id`, `test_run_refuses_without_compiler`).
   - **Required fix:** Add `locks: [tests/ci-hosted.list, tests/ci-hosted-linux.list]` to `T799d`'s task front-matter and remove the 2 stale `exclude:` lines (`opt/optir_verify_bounds/strict_probe_ipa_devirt.test` and `opt/optir_verify_bounds/strict_probe_static_summary.test`) from both `tests/ci-hosted.list` and `tests/ci-hosted-linux.list` (and verify `ci_hosted.py --check` on both lists and `tools/tests/test_ci_hosted.py` pass).

## Files changed
(none)

VERDICT: FAIL round=1

## Round 2

### Round 1 Finding Verification
- **F4 (Hosted-CI list stale excludes) — RESOLVED:**
  - `tests/ci-hosted.list` and `tests/ci-hosted-linux.list` are now locked in `T799d` front-matter (`locks: [tests/ci-hosted.list, tests/ci-hosted-linux.list]`), and the two stale `exclude:` entries (`opt/optir_verify_bounds/strict_probe_ipa_devirt.test`, `opt/optir_verify_bounds/strict_probe_static_summary.test`) were cleanly removed from both lists (LF line endings verified: 0 CRLF).
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted.list` (in `build-snap-T799d/`): PASS (`CI-HOSTED CHECK OK`, exit 0, 4285 ids).
  - `python tools/ci_hosted.py --check --list-file tests/ci-hosted-linux.list` (in `build-snap-T799d/`): PASS (`CI-HOSTED CHECK OK`, exit 0, predicted wall time 45.3 min at `-j 2`).
  - `python tools/tests/test_ci_hosted.py` (in `build-snap-T799d/`): PASS (`SELFTEST 29 tests, 0 failures, 0 errors`, exit 0).
- Round 0 findings **F1**, **F2**, and **F3** remain resolved as verified in Round 1.

### Gate Checks Performed
1. **`python .claude/skills/axiom-tasks/scripts/taskctl.py changes T799d`**: PASS (exit 0, 0 `REFUSED` lines). Lists `_workspaces/reports/T799d-qa.md`, `_workspaces/reports/T799d-report.md`, and the 21 changed/added/deleted files strictly under `T799d` `paths:`/`locks:`. No generated selfhost bundles listed.
2. **`python .claude/skills/axiom-tasks/scripts/harness_check.py`**: PASS (`HARNESS OK`, exit 0).
3. **`python tools/archcheck.py`** (in `build-snap-T799d/`): PASS (`archcheck: 292 files scanned, 0 violations`, exit 0).
4. **`python tools/build_axiomc.py --stage 3 --out build --cache-dir ..\_workspaces\artifacts\compiler-cache`** (in `build-snap-T799d/`): PASS (`BUILD-AXIOMC OK`, HEAD `eecf7d75` fixed-point `axiomc2.exe`, `11334656` bytes, `sha256=08eaed4f14e972a74e81008e9cb78d60448149f6876f259d230d9bbd4f741add`, `STAGE0-GUARD OK`).
5. **`python tools/taskgate.py --task T799d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ..\_workspaces\artifacts\axtest-cache -j 2 --json-out ..\_workspaces\artifacts\taskgate-T799d.json`** (in `build-snap-T799d/`):
   - Planned: `121 ids (own 83, affected 83, smoke 38; deduplicated), 32 under selfhost/; ETA <= 55m19s at -j 2`; actual wall time `1968.6 s` (`axtest 1962.7 s`).
   - Results: `TOTAL 221 PASS 217 FAIL 3 SKIP 1 XFAIL 0` (`own: 160/164 PASS, 3 FAIL, 1 SKIP`; `smoke: 57/57 PASS`).
   - Skipped (1): `selfhost/drop/drop_oracle.test` (`requires axiom0-internal`).
   - Cache: `CACHED 0, miss 28, uncacheable 76, stored 27, dep_source exact, verification sample seed=1722568303 n=17 of 17 hits, mismatch none`.
   - `WEAK-NATIVE`: `0` in the task's own/changed tests (`1` in smoke).
   - `archcheck`: clean (`292 files scanned, 0 violations`); `smoke-check`: OK (`est. worst-case draw 68 s`); `memgate`: not run (change set touches neither `compiler/` nor `std/`).
   - **Failing IDs (2 IDs / 3 legs) — both pre-existing at HEAD `eecf7d75`:**
     1. `build/stage1_bundle/reduced_compiler.test` (exit 1, `reached stub of compiler.own.unsafe_ck.conc_copy_span`, stub `#00606`): already baselined in `_workspaces/baseline-failures.txt:32` (`harness:stage1-stub-list-stale T796`).
     2. `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` (`[native]` exit 113, `[native-O1]` exit 113): proven pre-existing at HEAD `eecf7d75` — `T799d` does not touch `compiler/` or `std/`, `axiomc2.exe` is the exact HEAD `eecf7d75` fixed-point binary, and regenerating `qa_obj_link_driver_diff.ax` from `HEAD:tests/selfhost/obj_link_driver/gen_obj_link_driver_tests.py` inside `build-snap-T799d/` produces a byte-identical file (`10948433` bytes, `sha256=d4bd79cb384604407d1a7b2d85834c50639c8ad9a9ad9d7a4c4b0709f7b7ef0d`, `BYTE_IDENTICAL: True`).

### Follow-ups
- **New pre-existing HEAD failure (not caused by `T799d`):** `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` fails with exit 113 in `[native]` and `[native-O1]` on HEAD `eecf7d75` (golden drift; `T651n` / `obj_link_driver` owner to investigate or baseline).

## Files changed
(none)

VERDICT: PASS round=2
