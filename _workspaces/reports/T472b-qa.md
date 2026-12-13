# T472b QA

## Round 0

### 1. Changes, freeze & static checks
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472b`: exit 0, 0 `REFUSED` lines (10 staged files: `_workspaces/reports/T472b-report.md`, `_workspaces/reports/T472b-qa.md`, `compiler/backend/session.ax`, `compiler/driver/pipeline.ax`, and 6 files under `tests/driver/mverify_ice/`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: exit 0 (`HARNESS OK`).
- `python tools/archcheck.py` (inside `build-snap-T472b`, via `taskgate.py`): exit 0 (`271 files scanned, 0 violations`).

### 2. Code audit of `x64_verify_checked` failure paths
Audited all callers of `x64_verify_checked` / `backend_lower_fn_to_mc_checked*` / `backend_lower_placed_*_to_mc_checked` across `build-snap-T472b/compiler/`:
- `compiler/backend/session.ax`:
  - `backend_report_ice_with_stage` & `backend_report_mverify_ice`: single `AX_ICE_INTERNAL` emission path via `session_report`; attaches `data.stage = "mverify"` (`DiagDataKind.String`, deep-copied into `sink.arena` by `diag_sink_push`), formats ``mverify failed for `<fn_name>` (code <v_err>): <x64_verify_error_msg(v_err)>`` in `sess.arena`.
  - `session_emit_mc_mir_text_opt_checked`: captures `v_err` and `"<mir>"` for `driver_execute_inspect_ctx`.
  - `session_emit_mc_hir`: emits `backend_report_mverify_ice`, frees `obj` (`objmodel_free`), returns `false`.
  - `session_emit_objmodel_hir`: user functions + `__ax_redirect_placed_callee` + `__ax_init_placed_fn_slots` all emit `backend_report_mverify_ice` and return `false`.
  - `backend_read_debug_force_mverify` / `backend_apply_debug_force_mverify`: reads `AXIOM_DEBUG_FORCE_MVERIFY` once per emission pass; performs zero arena allocation when unset and ignores malformed/zero-code values.
- `compiler/driver/pipeline.ax`:
  - `driver_execute_inspect_ctx`: handles `inspect --emit=mc` on `.mir` (`session_emit_mc_mir_text_opt_checked` -> `backend_report_mverify_ice`, `AX_EXIT_ICE` = 3), `inspect --emit=mc` on `.ax` (`session_emit_mc_hir` -> `AX_EXIT_ICE`), and `inspect --emit=obj` (`driver_emit_objmodel` -> `AX_EXIT_ICE`).
  - `driver_emit_objmodel_filtered_ex`: user functions + `__ax_redirect_placed_callee` + `__ax_init_placed_fn_slots` all emit `backend_report_mverify_ice`, free `drectve_buf`, and return `false` before any COFF/PE disk write.
  - `driver_execute_build_into_ctx`: checks `pipe_session_has_ice` before `session_has_errors` so ICE diagnostics exit with `AX_EXIT_ICE` (3) instead of `AX_EXIT_DIAG` (1).

### 3. Build & test runs (all inside `build-snap-T472b/` at HEAD `5f547ef3`)
- **Stage-2/3 fixed-point build** (`python tools/build_axiomc.py --out build-snap-T472b/build --root build-snap-T472b --stage 2`):
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 87ffca94fbff74b43f7aaaae361a977de3246b522154be08a652cf1bed4897e3` (11282944 bytes).
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs.
- **Per-task gate (`taskgate.py`)**:
  - Command: `python tools/taskgate.py --task T472b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir ../_workspaces/artifacts/axtest-cache -j 2 --json-out ../_workspaces/artifacts/taskgate-T472b.json` (in `build-snap-T472b`).
  - Planned: 350 ids (own 1, affected 322, smoke 35; deduplicated; 9 under `selfhost/`, 2 deferred `selfhost/obj_link_driver/qa_obj_link_driver_{diff,smoke}.ax`; smoke seed `4050192283`).
  - `archcheck: clean (exit 0) archcheck: 271 files scanned, 0 violations`
  - `smoke-check (tests/smoke.list): OK; est. worst-case draw 25 s`
  - `axtest`: `TOTAL 599 PASS 587 FAIL 1 SKIP 11 XFAIL 0`, `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`, `Cache: CACHED 0, miss 190, uncacheable 160, stored 171, dep_source exact, mismatch none`.
  - **Only failure — pre-existing P0 T514q triage:** `link/dll/gnu_ld_run.test` failed on the exact 5 pre-existing cases tracked in P0 `T514q` (commit `507b121d`): 3 `AX_CAP_*` sema errors (`disjoint_struct_fields_and_slices.ax`, `qa_adversarial_nested_and_closures.ax`, `qa_round1_soundness_regressions.ax`) and 2 freestanding `simd/fma_fallback` tests (`undefined reference to 'main'`). Independently verified against the HEAD `5f547ef3` cached compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_f236039a3e627c1e.exe`): `build --kind obj` on `disjoint_struct_fields_and_slices.ax` fails identically with `rc=1` and `AX_CAP_OUTLIVES_OWNER`. Not caused by T472b.
- **Additional acceptance suites** (`python tools/axtest.py --compiler build/axiomc2.exe --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 run/native mc run/simd` in `build-snap-T472b`):
  - `TOTAL 319 PASS 308 FAIL 0 SKIP 11 XFAIL 0`, `WEAK-NATIVE 0`.

### 4. Acceptance verification, byte-identical output & native-evidence spot-proof
- **Byte-identical output without injection (vs HEAD `5f547ef3` compiler `axiomc2_O1_f236039a3e627c1e.exe`):**
  - `build --kind obj tests/driver/mverify_ice/sample.ax`: 930 bytes, sha256 `ced275ac7e8d74d0bb72a2329e0968eee5bc155bd9a373fa8d45f812c594001d` (`MATCH=True`).
  - `inspect --emit=obj tests/driver/mverify_ice/sample.ax`: 535 bytes, sha256 `d401c9c8eb65c6b42675117988c9e6c6951e36861378588f72decbbbeab847a7` (`MATCH=True`).
- **Native-evidence spot-proof (step 4a):** Mutated `build-snap-T472b/tests/driver/mverify_ice/sample.ax` (`x + 1` -> `x + 2`), ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --exclude-requires axiom0-internal driver/mverify_ice` -> `FAIL driver/mverify_ice/mverify_ice.test` (exit 1, `TOTAL 1 PASS 0 FAIL 1`), then restored `sample.ax`.
- **Adversarial tests added by QA** (`tests/driver/mverify_ice/qa_mverify_ice_adversarial.test`, `qa_mverify_ice_adversarial.py`, `sample.mir`):
  - Covers `inspect --emit=mc` (human & `--json`) on a `.mir` file (`<mir>:13` via `session_emit_mc_mir_text_opt_checked`, exit 3, empty stdout, no bare panic), `build --kind dll` (neither `.dll` nor `.lib` written after ICE), `build -O1 --json` with `X64_VERIFY_ERR_VEX_STATE` (12) + `-O1` control execution (exit 42), and 6 malformed/zero `AXIOM_DEBUG_FORCE_MVERIFY` env values (all ignored, byte-identical `.obj` to unset).
  - Refreshed snapshot (`python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T472b` -> exit 0, 47 generators / 163 bundle files regenerated) and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --verbose --exclude-requires axiom0-internal driver/mverify_ice`:
    - `PASS driver/mverify_ice/mverify_ice.test`
    - `PASS driver/mverify_ice/qa_mverify_ice_adversarial.test`
    - `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.

### Findings
none

## Files changed
- tests/driver/mverify_ice/qa_mverify_ice_adversarial.py
- tests/driver/mverify_ice/qa_mverify_ice_adversarial.test
- tests/driver/mverify_ice/sample.mir

VERDICT: PASS round=0
