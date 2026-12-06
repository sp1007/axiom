# T499d QA Report

VERDICT: PASS round=0
Files changed: (none)

## 1. Diff & Spec Audit (`build-snap-T499d/` vs HEAD `2bd4e38921ac`)
- Audited all 8 changed files of T499d:
  - `compiler/types/check/items.ax` (`check_thread_local_items`): leaves already-folded `@thread_local` statics intact, emits `AX_TYPE_INVALID_TLS_DECL` on `CONST_ERROR` or top-level non-`LocalKey` `HIR_EXPR_CALL` / `HIR_EXPR_METHOD_CALL` when `symbol_consts` has no entry, and defers all other unevaluated TLS initializers (float arithmetic, casts, const references, aggregates) to `session_comptime_check_and_eval`.
  - `compiler/interp_opt/session.ax`: imports `AX_TYPE_INVALID_TLS_DECL`; `sess_is_eval_item` includes unevaluated `@thread_local` statics (`(ik == HIR_ITEM_STATIC || ik == 255u8) && (*it).is_tls` with empty `symbol_consts` entry); `sess_eval_const_item` reports `AX_TYPE_INVALID_TLS_DECL` at `(*cexpr).span` when evaluation fails (`!ok`) on a `is_tls` item. Forward references from TLS statics to float `const`s participate in the `SessPendingConsts` worklist.
  - `spec/SPEC-41-floating-point.md` (§1 `AXS-FLT-003` item 4): temporary `@thread_local` float initializer restriction replaced with the final rule matching `static` constant initializers and `AX_TYPE_INVALID_TLS_DECL` for non-constant initializers.
  - `tests/run/float_const_tls/tls_expr_and_agg.ax`: covers scalar and aggregate (`[2]f64`, struct, tuple) TLS with `0.5 * 2.0`, `-(1.0 / 3.0)`, `f32` `roundTiesToEven` rounding, `-0.0` from expression, forward and backward references to float `const`s, and run-time write-then-read with exact `to_bits` stdout.
  - `tests/run/float_const_tls/fieldless_enum_float_consts.ax`: covers fieldless enum `Mode` combined with `f32`/`f64` constants (`const` struct, `const` array, compile-time and run-time `match` selecting float constants, and `@thread_local` struct with fieldless enum + float expressions + run-time write-then-read).
  - `tests/ui/float_const_tls/non_const_call.ax` & `non_const_expr.ax`: verify non-constant TLS initializers (direct call, nested call, `static mut` read, non-terminating loop) are rejected with `AX_TYPE_INVALID_TLS_DECL`.
  - `_workspaces/reports/T499d-report.md`: accurate `## Files changed` and summary.
- 0 edits to `docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, or generated selfhost bundles (`tests/selfhost/generated-files.txt` restored cleanly before `taskgate.py`).

## 2. Stage-3 Fixed-Point Build (`build-snap-T499d/`)
- Command: `python tools/build_axiomc.py --out build --stage 3`
- `STAGE1 OK`: `axiomc1.exe` (38,609,408 bytes, sha256=`6b835717a76a30f2`)
- `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8cc30623059d958ce01ca8fc35b82dcdd40d1593c7f312d20a6f49193b3623d1` (10,407,424 bytes)
- `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke program(s) (O1, incl. `Xin chào thế giới`)

## 3. Targeted Tests & Live Mutation Spot-Proof (`build-snap-T499d/`)
- Targeted `axtest.py` (`run/float_const_tls ui/float_const_tls run/float_const ui/float_const ui/concurrency/tls run/concurrency/tls -j 2`):
  - `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- Live mutation spot-proof:
  - Temporarily mutated `tests/run/float_const_tls/tls_expr_and_agg.ax` expected `stdout:` and `tests/ui/float_const_tls/non_const_call.ax` expected error code -> `TOTAL 4 PASS 0 FAIL 4` (`EXIT=1`).
  - Restored both files byte-identically (`fc.exe /b`: no differences encountered) -> `TOTAL 4 PASS 4 FAIL 0`, `WEAK-NATIVE 0`.

## 4. Full Taskgate (`build-snap-T499d/`)
- Command: `python -u tools/taskgate.py --task T499d --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "D:/projects/compiler/new lang/_workspaces/artifacts/axtest-cache" --json-out "D:/projects/compiler/new lang/_workspaces/artifacts/taskgate-T499d-qa.json"`
- `TASKGATE T499d exit=0`
- `axtest`: `TOTAL 495 PASS 490 FAIL 0 SKIP 5 XFAIL 0` (own 8/8 PASS, affected 434/439 PASS + 5 SKIP, smoke 58/58 PASS)
- `BASELINE OK`
- `archcheck`: `256 files scanned, 0 violations` (exit 0)
- `smoke-check (tests/smoke.list)`: `OK`
- `WEAK-NATIVE`: `3 in the run; 0 in the task's own/changed tests`

## 5. Hygiene (main repo root, read-only)
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499d`: 8 files staged, 0 `REFUSED` (`exit 0`)
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (`exit 0`)
