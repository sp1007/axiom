# T504g QA Gate Report (`round=0`)

VERDICT: FAIL round=0

## Blocking Findings

1. **F-1 (`selfhost/backend/qa_backend_interp.ax` fails to compile in `[interp]`, `[native]`, `[native-O1]`)**:
   - `compiler/backend/session.ax` changed the public signature of `pub fn backend_emit_const_tables(...)` from 9 arguments to 11 arguments (adding `data_sec_id_v: mut_view<u32>` and `placed_slots: mut_view<LirPlacedSlotList>`).
   - `tests/selfhost/backend/harness_backend_edge.ax.in:534` (which generates `tests/selfhost/backend/qa_backend_interp.ax:134326`) calls `backend_emit_const_tables(...)` with the original 9-argument signature, failing with:
     - `error[AX_TYPE_ARG_COUNT]: wrong number of arguments` at `tests/selfhost/backend/qa_backend_interp.ax:134326:18`
     - cascading `error[AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP]` at `tests/selfhost/backend/qa_backend_interp.ax:134337:45`
   - **Recommended fix (no lock widening required)**: Keep `pub fn backend_emit_const_tables(...)` with its original 9-argument signature as a thin forwarding wrapper to a new `pub fn backend_emit_const_tables_ex(...)` (passing local `data_sec_id_v` and `placed_slots`), and update `session_emit_objmodel_hir` (`compiler/backend/session.ax`) and `driver_emit_objmodel_filtered_ex` (`compiler/driver/pipeline.ax`) to call `backend_emit_const_tables_ex`. (Verified via repo-wide search of `tests/**/*.ax.in` and `tests/**/*.py`: `harness_backend_edge.ax.in:534` is the only test caller of `backend_emit_const_tables`, and there are no test callers of `backend_emit_one_static_item`.)

## Verification Summary (all executed inside `build-snap-T504g/`)

1. **Diff & Spec Audit**: PASS
   - Audited all 10 changed files (`compiler/backend/session.ax`, `compiler/driver/pipeline.ax`, `compiler/interp_opt/session.ax`, `compiler/lir/builder.ax`, `compiler/mir/builder.ax`, `spec/SPEC-50-unsafe-ub-ffi.md`, and 4 tests under `tests/run/unsafe/addr_native/static_const_placed_fn/`) plus `_workspaces/reports/T504g-report.md`.
   - Verified `fixed_unhosted` (`--profile freestanding` / `kernel` / `system`) is untouched; `__ax_init_placed_fn_slots` runs before `main`/`@entry` in hosted mode only when `placed_count > 0`; `__ax_redirect_placed_callee` covers all defined `@addr`/`@at` functions including literal `@addr(C) fn`; scalar & aggregate `const` `TY_FN` preserve `MIR_CONST_FN` identity and relocate placed slots in writable `.data`.
   - Verified `spec/SPEC-50-unsafe-ub-ffi.md` updates `AXS-UNS-027`, `AXS-UNS-023(c)`, `AXS-UNS-025` rule 2, and `## Tóm tắt` without renumbering `AXS-UNS-026` or `AXS-UNS-027`; `SPEC-00 §9` compliant; 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated bundles.
2. **Stage-3 Fixed-Point Build (`python tools/build_axiomc.py --out build --stage 3`)**: PASS
   - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 565689a85eeb39ea7594d7b377bf0f2c24d66af82f01db34762c320aeaaf5159` (`10172928` bytes).
   - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 6 smoke program(s) (O1, incl. Xin chào thế giới)`.
3. **Targeted Tests, Adversarial Probe & Live Mutation Spot-Proof**: PASS
   - `axtest.py` (`run/unsafe run/ffi link/dll link/gnu_ld_t504 conformance/p13/e13_1_unsafe_ffi_addr`): `TOTAL 330 PASS 330 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
   - Adversarial probe (nested `@repr(C)` struct/array `static` and `const` with table-only placed functions across all 4 `@addr`/`@at` forms, enum-in-struct `static`, `static mut` partial runtime overwrite, chained scalar `const`): identical stdout `1 1 1 1 1 1 1 1 101 302 203 404 105 406 307` (`RC=0`) across `--interp`, native `-O0`, and native `-O1`.
   - Live mutation spot-proof on `tests/run/unsafe/addr_native/static_const_placed_fn/table_only_placed_fn.ax` (`101` -> `999`): `MUT_RC=1` (`TOTAL 3 PASS 0 FAIL 3`), restored byte-identically (`HASH_MATCH=True`), `RESTORE_RC=0` (`TOTAL 3 PASS 3 FAIL 0`).
4. **Full `taskgate.py` (`build-snap-T504g/`)**: FAIL (1 real regression)
   - `archcheck`: `252 files scanned, 0 violations` (`exit 0`).
   - `smoke-check`: `OK` (`59/59 PASS`).
   - `own`: `12/12 PASS` (`WEAK-NATIVE 0`).
   - `total (dedup)`: `TOTAL 1378 PASS 1263 FAIL 4 SKIP 111 XFAIL 0` (`exit 1`), JSON written to `build-snap-T504g/_workspaces/artifacts/taskgate-T504g-qa.json`.
   - `selfhost/stage1/stage1_bootstrap.test` timed out under `-j 2` contention (`STAGE1 step4 timed out after 300 s`), then **PASSED** when rerun standalone `-j 1` (`TOTAL 1 PASS 1 FAIL 0`).
   - `selfhost/backend/qa_backend_interp.ax` **FAILED** in `[interp]`, `[native]`, `[native-O1]` due to **F-1**.
5. **Hygiene (main repo root, read-only)**: PASS
   - `taskctl.py changes T504g`: 0 `REFUSED` (10 task files + report cleanly staged).
   - `harness_check.py`: `HARNESS OK`.

## Files changed

(none)

## Round 1 Re-Gate

- **Round-1 Diff Audit (`build-snap-T504g/`)**: PASS
  - Verified `compiler/backend/session.ax:1995-2025` restores the 9-argument `pub fn backend_emit_const_tables(...)` forwarding wrapper delegating to `backend_emit_const_tables_ex` (11 args at `session.ax:1526`).
  - Verified `session_emit_objmodel_hir` (`compiler/backend/session.ax:4145`) and `driver_emit_objmodel_filtered_ex` (`compiler/driver/pipeline.ax:249,8064`) call `backend_emit_const_tables_ex`; zero out-of-scope edits.
- **Stage-3 Fixed-Point Rebuild (`build-snap-T504g/`)**: PASS
  - `python tools/build_axiomc.py --out build --stage 3`: `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 6b48e84eecf214fd2505a6c14dc220c54800768b080648a9979c362e542072a1` (`10173440` bytes); `STAGE0-GUARD OK` on 6 smoke programs.
- **Full `taskgate.py` (`build-snap-T504g/`)**: PASS (with standalone `-j 1` confirmation for `-j 2` contention timeout)
  - `own`: `4` ids / `12` results, `12 PASS / 0 FAIL` (`WEAK-NATIVE 0`).
  - `smoke`: `35` ids / `58` results, `58 PASS / 0 FAIL`.
  - `total (dedup)`: `783` ids / `1377` results, `TOTAL 1377 PASS 1265 FAIL 1 SKIP 111 XFAIL 0`; `archcheck`: `252 files scanned, 0 violations` (`exit 0`); `smoke-check`: `OK`; `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`.
  - Confirmed `selfhost/backend/qa_backend_interp.ax` (in `affected.ids`) **PASSED** (F-1 resolved).
  - The sole `-j 2` failure (`selfhost/stage1/stage1_bootstrap.test` timing out at `STAGE1 step4 timed out after 300 s`) **PASSED** when rerun standalone `-j 1` (`TOTAL 1 PASS 1 FAIL 0`, `WEAK-NATIVE 0`).
- **Hygiene (main repo root, read-only)**: PASS
  - `taskctl.py changes T504g`: 0 `REFUSED` (10 task files + 2 reports).
  - `harness_check.py`: `HARNESS OK`.

VERDICT: PASS round=1
