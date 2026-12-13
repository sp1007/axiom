# T472b report

## Summary
Implemented structured `AX_ICE_INTERNAL` reporting for x64 machine-IR verifier failures (`x64_verify_checked != X64_VERIFY_OK`) across both `compiler/backend/session.ax` and `compiler/driver/pipeline.ax`, per AXD-042 (`spec/diagnostics.md`) and REQ-LNK-3423:

- **Shared ICE helper (`compiler/backend/session.ax`):** Refactored `backend_report_ice` around a single `DiagCode { v: AX_ICE_INTERNAL }` emission path (`backend_report_ice_with_stage`) that attaches optional `data.stage` (`DiagDataKind.String`). Added `backend_report_mverify_ice(sess, span, fn_name, v_err)` which formats `mverify failed for \`<fn_name>\` (code <v_err>): <x64_verify_error_msg(v_err)>` in `sess.arena` and emits `AX_ICE_INTERNAL` with `data.stage = "mverify"`. Both human and `--json` renderers carry the message, code, and stage.
- **All `x64_verify_checked` callers covered:**
  - `compiler/driver/pipeline.ax`: `driver_emit_objmodel_filtered_ex` (user functions after `backend_lower_fn_to_mc_checked_timed`, plus `__ax_redirect_placed_callee` and `__ax_init_placed_fn_slots` helpers), freeing `drectve_buf` on early return; `driver_execute_inspect_ctx` (`inspect --emit=mc` on `.mir` files via `session_emit_mc_mir_text_opt_checked`).
  - `compiler/backend/session.ax`: `session_emit_mc_hir` (frees `obj`), `session_emit_objmodel_hir` (user functions and both placed helpers), and `session_emit_mc_mir_text_opt_checked` (preserving the existing `session_emit_mc_mir_text_opt` signature).
- **ICE exit code 3 & no artifact written (`compiler/driver/pipeline.ax`):** Added `pipe_session_has_ice` in `driver_execute_build_into_ctx` so any `AX_ICE_*` diagnostic exits with `AX_EXIT_ICE` (3) instead of being overwritten with `AX_EXIT_DIAG` (1). Because verification fails before `coff_write_path_bytes` / `pe_write_buf_to_path_bytes` is reached, no `.obj`/`.exe`/`.dll` artifact is written.
- **Test-only fault injection (`AXIOM_DEBUG_FORCE_MVERIFY=<fn name>:<code>`):** Added `backend_read_debug_force_mverify` and `backend_apply_debug_force_mverify` in `compiler/backend/session.ax` (read once per emission pass via `std.core.host.env_get`, documented as test-only). When unset, it performs no arena allocation and has zero effect on generated output.

## Files changed
- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- tests/driver/mverify_ice/sample.ax
- tests/driver/mverify_ice/check_mverify_ice.py
- tests/driver/mverify_ice/mverify_ice.test

## Tests
All builds and test runs were executed in the isolated snapshot `build-snap-T472b` (`build-snap-T472b/build/axiomc2.exe`, `--exclude-requires axiom0-internal`):

- **Pre-change failure proof (baseline `build-snap-T472b/build/axiomc2.exe` at HEAD `4e8e3e5`, sha256 `851b5b3ed68c2337...`):**
  - `python tests/driver/mverify_ice/check_mverify_ice.py build-snap-T472b/build/axiomc2.exe _workspaces/artifacts/t472b-before-tmp tests/driver/mverify_ice/sample.ax` -> FAIL (`AssertionError: case 1 expected exit 3, got 0; stderr:` — before this change, `AXIOM_DEBUG_FORCE_MVERIFY` is unhandled and `driver_emit_objmodel_filtered_ex` returned `false` with no diagnostic and `AX_EXIT_DIAG` on any `v_err != X64_VERIFY_OK`).
  - Captured pre-change object hashes of `tests/driver/mverify_ice/sample.ax`:
    - `build --kind obj`: 930 bytes, sha256 `80b50b05253fcbc23317340c7c52bd8ebae65d3911e6b1c81798d2ab91e3aece`
    - `inspect --emit=obj`: 535 bytes, sha256 `d401c9c8eb65c6b42675117988c9e6c6951e36861378588f72decbbbeab847a7`
- **Stage-3 fixed-point bootstrap (`python tools/build_axiomc.py --out build-snap-T472b/build --root build-snap-T472b --stage 3`):**
  - `BUILD-AXIOMC OK`, `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == ae3e2b9ca9d35b8eee9050267d63846ebb8081f352b6c2c63d125739a265b082` (11269632 bytes).
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs.
- **Byte-identical output without injection:**
  - `build --kind obj`: 930 bytes, sha256 `80b50b05253fcbc23317340c7c52bd8ebae65d3911e6b1c81798d2ab91e3aece` (`BUILD_OBJ_MATCH True`).
  - `inspect --emit=obj`: 535 bytes, sha256 `d401c9c8eb65c6b42675117988c9e6c6951e36861378588f72decbbbeab847a7` (`INSPECT_OBJ_MATCH True`).
- **New test (`driver/mverify_ice`, `--no-cache --verbose`):**
  - `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
  - Verified human stderr (`error[AX_ICE_INTERNAL]: mverify failed for \`helper\` (code 13): Machine IR verifier: vector fma without the fma feature (must be lowered to std.core.float calls in MIR)`), `--json` (`"code":"AX_ICE_INTERNAL"`, `"severity":"error"`, `"data":{"stage":"mverify"}`), exit code 3, no output file created for `build` (`.exe`/`.obj`) and `inspect --emit=mc`/`--emit=obj`, plus a second verifier code (`X64_VERIFY_ERR_MEM_MEM` = 4 on `main`) and control runs (unset / non-matching fn name).
- **Targeted suites in `build-snap-T472b`:**
  - `driver`: `TOTAL 89 PASS 77 FAIL 0 SKIP 12 XFAIL 0`, `WEAK-NATIVE 0`.
  - `selfhost/backend selfhost/driver`: `TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
  - `--smoke` (seed `2428195982`): `TOTAL 56 PASS 56 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 1` (pre-existing smoke pool).
- **Static & board checks:**
  - `python tools/archcheck.py` (in `build-snap-T472b`): `271 files scanned, 0 violations`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T472b`: clean (verified below).

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
