# T428q QA Gate Report (round 0)

## Audit
- **Root cause & fix (`compiler/types/types.ax`, `compiler/types/typeck.ax`)**:
  - `compiler/types/types.ax:type_vars_unify`: removed the early `if ka == TY_NEVER || kb == TY_NEVER { return true; }` guard before `TY_VAR` binding. Structural unification now treats `TY_NEVER` as an ordinary concrete type so generic type variables (`?T` in `Option<?T>`, `Result<?T, ?E>`) bind to `never`, `TY_NEVER == TY_NEVER` succeeds via `ra_v == rb_v`, and `Option<never>` vs `Option<i32>` fails with `AX_TYPE_MISMATCH` instead of unifying in typeck.
  - `compiler/types/typeck.ax:unify_ty`: added top-level `if is_never(...) || is_never(...) { return true; }` before delegating to `type_vars_unify`, preserving SPEC-03 `AXS-SEM-015` top-level coercion of `never` to any type while keeping compound/generic-argument unification invariant.
- **Snapshot & compiler binary integrity (`build-snap-T428q/`, HEAD `bea05942`)**:
  - `compiler/types/types.ax`: byte-identical between main repo and `build-snap-T428q/` (`SHA256: BD9AA1E5C1BFC42479C9AB59F35F850484046024ACB5B936C3DC03CC28B1B9F9`).
  - `compiler/types/typeck.ax`: byte-identical between main repo and `build-snap-T428q/` (`SHA256: 8B25645A28564CFCA52F846FA9EBC4199D8F58DD314B7FAE25C391BE1C26961E`).
  - `build-snap-T428q/build/axiomc2.exe`: `SHA256: B06E856A6041B9FCEB3B39A01AF8C1220062CD54B37969F37763335997BF4925` (matches `-O1` stage-2 == stage-3 fixed-point hash in `T428q-report.md`).

## QA Adversarial Test
- Added `tests/run/never_in_generic_args/qa_never_generic_edge.ax` (3-mode `interp` / `native` / `native-O1`, exact `// stdout:`, `WEAK-NATIVE 0`), covering:
  - `Option<never>` stored in a struct field (`Wrap`) and matched,
  - `Option<never>` inside a tuple `(Option<never>, i32)`,
  - generic `fn wrap_ok<T>(v: T) -> Result<T, never>` matched against `Result<i32, never>`,
  - explicit generic instantiation `id<Option<never>>(Option.None)`,
  - nested compound type `Option<Option<never>>` (`Option.Some(Option.None)`).

## Verification (`build-snap-T428q/`, `-j 2`)
- **Targeted suite** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --filter run/never_in_generic_args --no-cache -j 2 --verbose`):
  - `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0` (`basic.ax` 3/3, `mismatch_ui.ax` 1/1, `qa_never_generic_edge.ax` 3/3).
- **Live mutation spot-proof** (`tests/run/never_in_generic_args/qa_never_generic_edge.ax`):
  - Mutated expected stdout `nested=33` -> `nested=999`: `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all caught stdout mismatch at byte 34, `MUT_RC=1`).
  - Restored byte-identical original: `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`, `RESTORE_RC=0`).
- **Taskgate** (`python tools/taskgate.py --task T428q --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428q-qa.json`):
  - `own`: 3 ids / 7 results — 7 PASS, 0 FAIL
  - `affected`: 94 ids / 159 results — 158 PASS, 0 FAIL, 1 SKIP
  - `smoke`: 34 ids / 55 results — 55 PASS, 0 FAIL
  - **Total (dedup)**: `TOTAL 212 PASS 211 FAIL 0 SKIP 1 XFAIL 0` (`exit=0`)
  - `WEAK-NATIVE`: `0 in the task's own/changed tests`
  - `BASELINE OK` (`Failing ids: none`)
  - `archcheck`: `clean (exit 0)` (252 files scanned, 0 violations)
  - `smoke-check (tests/smoke.list)`: `OK`
  - `TASKGATE T428q exit=0`
- **Hygiene (main repo root)**:
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (`exit=0`)
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428q`: 0 `REFUSED` (verified after writing this report).

## Files changed
- tests/run/never_in_generic_args/qa_never_generic_edge.ax
- _workspaces/reports/T428q-qa.md

## Verdict
VERDICT: PASS round=0
