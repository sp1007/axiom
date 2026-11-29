# T428q Report — `never` is an ordinary generic type argument

## Root cause
- **`compiler/types/types.ax:type_vars_unify`** (formerly lines 2438–2440) returned `true` early for `ka == TY_NEVER || kb == TY_NEVER` **before** checking `ka == TY_VAR` / `kb == TY_VAR`, and this check also ran on recursive calls from `type_vars_unify_compound` (for generic arguments of enums/structs, tuples, arrays, pointers, views, fn types).
- Lowering (`compiler/hir/lower.ax:lower_path_into`) and type resolution (`compiler/types/typeck.ax:hir_type_to_typeid`) already mapped `never` inside generic arguments to `interner.t_never` (`TY_NEVER`). No edit to `compiler/hir/lower.ax` was needed.
- When typechecking `let o: Option<never> = Option.None` (or `Result.Ok(42)` against `Result<i32, never>`, or pattern `Option.None` / `Result.Ok(v)` against `Option<never>` / `Result<i32, never>`), the constructor creates `Option<?T>` / `Result<?T, ?E>` and unifies it structurally against `Option<never>` / `Result<i32, never>`. The recursive `type_vars_unify(?T, never)` hit the early return without binding `?T`, leaving the generic type variable unresolved until `default_int_vars` (`compiler/types/typeck.ax:1874`) emitted `AX_TYPE_UNKNOWN`.
- The same early return also allowed `Option<never>` to unify with `Option<i32>` in typeck (failing later in MIR verify with `AX_VERIFY_TYPE_MISMATCH`).

## Fix
1. **`compiler/types/types.ax` (`type_vars_unify`)**: Removed `if ka == TY_NEVER || kb == TY_NEVER { return true; }` so structural unification treats `TY_NEVER` as an ordinary concrete type: `TY_VAR` binds to `TY_NEVER`, `TY_NEVER == TY_NEVER` succeeds via `ra_v == rb_v`, and `TY_NEVER` vs any other concrete type (e.g. `i32` inside `Option<never>` vs `Option<i32>`) fails with `AX_TYPE_MISMATCH`.
2. **`compiler/types/typeck.ax` (`unify_ty`)**: Added the top-level `never` coercion guard (`if is_never(cx, a) || is_never(cx, b) { return true; }`) before delegating to `type_vars_unify`, preserving SPEC-03 `AXS-SEM-015` top-level coercion of `never` to any type while keeping compound/generic-argument unification invariant.

## Test notes
- **Exhaustiveness**: `compiler/types/exhaust.ax` currently requires all enum variants even when a variant payload is `never`, so `tests/run/never_in_generic_args/basic.ax` includes the uninhabited arms `Option.Some(_) => loop {}` and `Result.Err(_) => loop {}` (each has type `never` with zero warnings/errors; note that a direct `-> never` function call as a match arm expression hits an unrelated MIR-verify `AX_VERIFY_CALL_SIGNATURE` check).
- **`size_of<Option<never>>()`**: `4` (4-byte enum discriminant tag + 0-byte `never` payload), verified identical in `interp`, `native`, and `native-O1`.
- **UI test (`tests/run/never_in_generic_args/mismatch_ui.ax`)**: Both `let n: i32 = o;` and `let x: Option<i32> = o2;` report `AX_TYPE_MISMATCH` (not `AX_TYPE_UNKNOWN`).

## Build & fixed point (`build-snap-T428q/`, HEAD `bea05942`)
- `python tools/build_axiomc.py --out build --root . --opt both --stage 3`:
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == b06e856a6041b9fceb3b39a01af8c1220062cd54b37969f37763335997bf4925` (9,538,048 bytes)
  - `FIXED-POINT (O0) OK`: `sha256(axiomc2_O0) == sha256(axiomc3_O0) == 2108bd857dba0e0585390fed1ce876bbc2334a6ae1600ad7ca951bb8979a7916` (20,956,160 bytes)
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 6 smoke programs (`-O1`, incl. `Xin chào thế giới`)
  - `BUILD-AXIOMC OK`

## Verification
- **Targeted tests** (`python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --filter run/never_in_generic_args --no-cache -j 2 --verbose`):
  - `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
  - `basic.ax` PASS in `interp`, `native`, `native-O1`; `mismatch_ui.ax` PASS
- **Taskgate** (`python tools/taskgate.py --task T428q --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T428q.json`):
  - `own`: 2 ids / 4 results — 4 PASS, 0 FAIL
  - `affected`: 93 ids / 156 results — 155 PASS, 0 FAIL, 1 SKIP (includes all 27 `tests/typeck`, 15 `tests/ui/typeck`, all 51 `selfhost/*` including `bundles_current.test`, `qa_types_layout.ax`, `qa_types_exhaust.ax`, `qa_typeck_all.ax`, `qa_typeck_traits_all.ax`)
  - `smoke`: 35 ids / 58 results — 58 PASS, 0 FAIL
  - **Total (dedup)**: `TOTAL 212 PASS 211 FAIL 0 SKIP 1 XFAIL 0` (`exit 0`)
  - `WEAK-NATIVE`: `0 in the task's own/changed tests`
  - `BASELINE OK` (`Failing ids: none`)
  - `archcheck`: `clean (exit 0)` — 252 files scanned, 0 violations
  - `smoke-check (tests/smoke.list)`: `OK`
  - `TASKGATE T428q exit=0`
- **Hygiene (main repo root)**:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T428q`: 0 `REFUSED` (5 staged files)
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`

## Files changed
- compiler/types/types.ax
- compiler/types/typeck.ax
- tests/run/never_in_generic_args/basic.ax
- tests/run/never_in_generic_args/mismatch_ui.ax
- _workspaces/reports/T428q-report.md

## Status
STATUS: COMPLETE round=0
