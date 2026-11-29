# T428d QA Report (round=0)

## Summary
Independent QA gate (round 0) for **T428d** (`Fix — Send checks: live TaskGroup.spawn rejects every future (generic F: Send bound ignored) and native/oracle disagree on future Send (SocketAddr, SleepFuture)`). All 4 architect rules, E11.6 direct-form unbundling + harness support, cross-mode diagnostic parity, adversarial edge-case coverage, mutation spot-proof, and regression suites pass with zero T428d regressions.

## Audit Results
1. **Architect Rules (1–4) & Diff Review**:
   - **Rule 1 (`compiler/types/typeck.ax`, `compiler/traits/solver.ax`)**: Verified `verify_closures_and_spawns` skips shallow top-level `HIR_ITEM_FN` clones of `impl` methods via `find_orig_impl_member_with_thir`, and `solver_where_proj_target_sv` / `solver_item_assoc_target_sv` / `solver_bound_list_assoc_target_sv` honor `where P.Assoc: Send` projections (e.g., `where F.Output: Send`) in both `item_declares_param_bound` and `check_item_bounds`. No special-casing of `TaskGroup`, `SocketAddr`, or `std` modules.
   - **Rule 2 (`compiler/traits/solver.ax`)**: Verified `find_auto_trait_failure_reason` checks `!type_satisfies_auto_trait(...)` before recursing into `TY_COROUTINE` `ret_type`, `fields`, and `args`, and `TY_STRUCT` / `TY_ENUM` no longer fall back to `NOTE_NEG_IMPL` (`1u8`) when no negative impl is declared. Arrays/tuples of `Send` remain `Send`.
   - **Rule 3 (`compiler/driver/pipeline.ax`)**: Verified unified post-async-lowering `pipe_check_spawn_send` runs in both `pipeline_stage_own` (`check`, `build`) and `pipeline_stage_interp` (`run --interp`), walks all HIR expression kinds, skips `impl` method clones, and re-checks generic instantiations in `ctx.thir.expr_substs` containing lowered `TY_COROUTINE` args.
   - **Rule 4 (`std/async/timer.ax`)**: Verified `unsafe impl Send for SleepFuture {}` with safety comment justifying `TimerWheel.lock` and timer lifetime.
   - **E11.6 & Harness (`.claude/skills/axiom-tasks/scripts/{bundles.py,taskctl.py,selftest.py}`, `tests/conformance/p11/e11_6_async_io/`)**: Verified `taskgroup_async_io.ax` converted to a plain live-std run test preserving exact `// stdout:`, bundle generator/input/check deleted, `EXTRA_GENERATORS` updated, and `keep=()` support + selftests added cleanly.
2. **Snapshot & Binary Integrity**:
   - `build-snap-T428d/build/axiomc2.exe`: `sha256=9246997093507c30ddbdc2dd2ff2ea3e552abd87881d0921b51aa416c4f02d79` (`9,409,536` bytes) — matches engineer report.
   - All 15 modified/added T428d files are byte-identical between main repo and `build-snap-T428d/`, and all 3 deleted E11.6 bundle files are absent from both.
   - Out-of-scope paths (`docs/`, `bootstrap/axiom0/`, `.claude/settings.json`, `README.md`) untouched.

## QA Adversarial Test
- Added `tests/ui/async/send_generic_bound/qa_nested_non_send_where_err.ax` (main repo + `build-snap-T428d/`):
  - Constructs a struct `OuterWrap { addr: SocketAddr, pair: (SocketAddr, InnerRaw) }` where `InnerRaw { ptr: *mut u8 }` is `!Send` while `SocketAddr` is `Send`, holds `OuterWrap` across `.await`, and passes the future through a generic `where F: Future<Output = i64> + Send` wrapper `forward_where`.
  - Confirmed rejected with `AX_ASYNC_FUTURE_NOT_SEND` (`note: field \`pair\` is not \`Send\``) identically across `check`, `run --interp`, and `build` (`rc=1`), without falsely blaming `SocketAddr` for a negative impl.

## Independent Verification Evidence
- **Harness selftest (main repo root)**: `python .claude/skills/axiom-tasks/scripts/selftest.py` -> `161/161 checks passed`.
- **Targeted tests (`build-snap-T428d/`, `--no-cache -j 2 --verbose`)**:
  - `ui/async/send_generic_bound` (6/6 incl. QA adversarial test), `run/async/send_futures_executor` (6/6 across `interp`/`native`/`native-O1`), `conformance/p11/e11_6_async_io/taskgroup_async_io` (3/3): **`TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0`**, `WEAK-NATIVE 0`.
- **Cross-mode JSON error diagnostic parity (`build-snap-T428d/`, `check` vs `run --interp` vs `build`)**:
  - All 6 `tests/ui/async/send_generic_bound/*.ax` cases verified identical exit codes and error diagnostics `(severity, code, span, message, notes)` across all 3 modes (`ERROR_PARITY_OK`).
- **Live mutation spot-proof (`build-snap-T428d/` only)**:
  - Mutated `// stdout:` (`sum=42` -> `sum=999`) in `build-snap-T428d/tests/run/async/send_futures_executor/taskgroup_live_std_spawn.ax` -> failed all 3 modes (`interp`/`native`/`native-O1`, `PASS 0 FAIL 3`) -> restored byte-identical -> passed all 3 modes (`PASS 3 FAIL 0`, `MUTATION_SPOT_PROOF_OK`).
- **`archcheck.py` (`build-snap-T428d/`)**: `archcheck: 252 files scanned, 0 violations`.
- **`taskgate.py` (`build-snap-T428d/`, `_workspaces/artifacts/taskgate-T428d-qa.json`, `-j 2`)**:
  - `own`: `12/12 PASS`, `affected`: `1169/1171 PASS` (1 fail, 1 skip), `smoke`: `58/58 PASS`, `total (dedup)`: `TOTAL 1218 PASS 1216 FAIL 1 SKIP 1 XFAIL 0`, `WEAK-NATIVE 0` in own/changed tests, `smoke-check: OK`.
  - Sole failure is pre-existing on HEAD `7a757b8`: `selfhost/stage1/stage1_bootstrap.test` (frozen `axiom0` vs `axiomc2` on `tests/ui/resolve/ui_tests.ax`). All T428d suites (`own`, `smoke`, `ui`, `typeck`, `std`, `conformance`, `run`, `selfhost/typeck`, `selfhost/traits`, `bundles_current`) pass with zero T428d regressions.
- **Main repo hygiene**:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428d`: 0 `REFUSED` (stages all engineer + QA files).
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Files changed
- tests/ui/async/send_generic_bound/qa_nested_non_send_where_err.ax

## Verdict
VERDICT: PASS round=0

## Rebase Round (HEAD bee89b0f)
- **Snapshot refresh**: `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T428d` refreshed `build-snap-T428d` onto HEAD `bee89b0f` (`+ 18 changed, 3 deleted file(s) of T428d`) and regenerated all 47 bundle generators (`164` files).
- **Stage 2 / Fixed-point rebuild**: `python tools/build_axiomc.py --out build --root . --stage 2` succeeded (`STAGE1 OK`, `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == ce65587f7dca3490fa14d90172735f1f710e0ea3a8988f47333a17aefecab0db`, `9,538,048` bytes, `STAGE0-GUARD OK`).
- **`taskgate.py` (`_workspaces/artifacts/taskgate-T428d-rebase.json`, `-j 2`, `--exclude-requires axiom0-internal`)**:
  - `axtest`: **`TOTAL 1170 PASS 1169 FAIL 0 SKIP 1 XFAIL 0`** (`exit=0`), `Failing ids: none`, `Baseline: BASELINE OK`.
  - `archcheck`: `252 files scanned, 0 violations` (`exit=0`).
  - `smoke-check`: `OK`; `WEAK-NATIVE`: `0` in own/changed tests.
  - Zero T428d regressions across all suites (`own`, `smoke`, `selfhost/typeck`, `selfhost/traits`, `bundles_current`).

VERDICT: PASS round=1
