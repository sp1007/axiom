# T558q report

## Summary
Closed E14.2 (SPEC-11 AXS-CAP-009, SPEC-12, ADR-0070 D4, REQ-OWNER-014): a `Drop` impl that can read a view in the value being dropped is now treated as a live use of the viewed owner, preventing use-after-drop in safe code.

Key design choices:
- `CAP_PLACE_DROP_CONTAINER` in `compiler/own/init.ax` stays unchanged so the MIR verifier and oracle contracts remain intact.
- Added `own_drop_reads_view(thir, str_in, ty_v)` and `own_guards_build(body, thir, str_in)` in `compiler/own/init.ax`:
  - Uses `drop_find_impl_fn_with_thir` (same lookup as `compiler/mir/drop.ax`, no second lookup) to detect structs with a user `Drop` impl.
  - Returns true when a struct's declared fields contain a view (not via a type parameter), or when a type argument contains a view and its parameter has a bound with methods on the type or `Drop` impl (inline or `where`; marker traits `Copy`, `Send`, `Share` excluded).
  - Recurses through parts whose own drop runs (fields, enum variant payloads, tuple/array elements, type arguments of `Drop` containers like `Box`/`Vec`, `CAP_MOVE` closure captures, coroutines), with cycle detection (`OwnSeenTypes`).
  - Returns null when a body has no view-reading guards (fast path: zero overhead on bodies without such guards).
- Added `CapGuards` table and leaf-level forward ownership dataflow in `compiler/own/cap.ax`:
  - Tracks owned leaves (field/variant projections up to `CAP_GUARD_MAX_LEAVES`) so moved/dropped/destructured/matched-out guards (`drop(g)`, `eat(g)`, `let (a, b) = pair`, `match o { Some(g) => ... }`) are no longer considered live, while a move on only one path remains live.
  - `cap_guard_live` checks both `capg_owned_at` and `capg_drop_reachable` (including `MIR_TERM_SUSPEND` and unwind-capable terminators under `--panic unwind` before drop elaboration).
  - Updated `own_cap_check_guarded` and `own_cap_check_access` (including `MIR_STMT_DROP`, `MIR_TERM_DROP`, `MIR_RVALUE_REF`, back-edge filtering, and outliving store diagnostics) to emit `AX_CAP_OUTLIVES_OWNER` (or the appropriate conflict code for reads/writes/mut_view) with label `` `<g>` reads `<w>` when it is dropped `` and help ``drop `<g>` first: write `drop(<g>);` before this line`` or ``declare `<w>` before `<g>` `` when the owner is declared after the guard.
- Note on `HashMap`: `std/collections/hash_map.ax` currently provides non-generic `U32Map`/`StrU32Map` (no generic `HashMap<K, V>` in `std/` yet); generic containers with views are covered by `Vec<view<R>>`, `Option<view<R>>`, `Box<view<R>>`, `Vec<(i32, Option<view<R>>)>`, and custom generic `Drop` containers (`Cell2<T>`, `Before<T>`).

## Files changed
- compiler/driver/pipeline.ax
- compiler/own/cap.ax
- compiler/own/init.ax
- tests/run/drop_uses_view/await_drop_first.ax
- tests/run/drop_uses_view/await_drop_first_o1.ax
- tests/run/drop_uses_view/no_drop_no_use.ax
- tests/run/drop_uses_view/no_drop_no_use_o1.ax
- tests/run/drop_uses_view/order.ax
- tests/run/drop_uses_view/order_o1.ax
- tests/ui/drop_uses_view/assign_owner_err.ax
- tests/ui/drop_uses_view/assign_plain_owner_err.ax
- tests/ui/drop_uses_view/async_fn_err.ax
- tests/ui/drop_uses_view/call_after_guard_err.ax
- tests/ui/drop_uses_view/closure_mut_err.ax
- tests/ui/drop_uses_view/closure_once_err.ax
- tests/ui/drop_uses_view/drop_owner_err.ax
- tests/ui/drop_uses_view/generic_bound_err.ax
- tests/ui/drop_uses_view/generic_declared_view_err.ax
- tests/ui/drop_uses_view/generic_where_err.ax
- tests/ui/drop_uses_view/in_array_err.ax
- tests/ui/drop_uses_view/in_box_err.ax
- tests/ui/drop_uses_view/in_field_err.ax
- tests/ui/drop_uses_view/in_option_err.ax
- tests/ui/drop_uses_view/in_tuple_err.ax
- tests/ui/drop_uses_view/in_tuple_part_left_err.ax
- tests/ui/drop_uses_view/in_vec_err.ax
- tests/ui/drop_uses_view/loop_next_round_err.ax
- tests/ui/drop_uses_view/move_let_err.ax
- tests/ui/drop_uses_view/moved_on_one_path_err.ax
- tests/ui/drop_uses_view/mut_guard_read_err.ax
- tests/ui/drop_uses_view/mut_guard_view_err.ax
- tests/ui/drop_uses_view/owner_declared_later_err.ax
- tests/ui/drop_uses_view/replaced_guard_err.ax
- tests/ui/drop_uses_view/return_owner_err.ax
- tests/ui/drop_uses_view/tail_owner_err.ax
- tests/ui/drop_uses_view/unwind_only_abort_ok.ax
- tests/ui/drop_uses_view/unwind_only_err.ax

## Tests
All built and run in clean snapshot `build-snap-T558q/`:
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK` (`sha256=293b74e38a13a03ba43823107be0230a60df5dafb5626b82867eb7e48403c915`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`).
- `python tools/axtest.py --compiler build/axiomc.exe --filter drop_uses_view`: `TOTAL 43 PASS 43 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc.exe --smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc.exe --filter selfhost/own --filter ui/cap --filter ui/own --filter ui/drop --filter run/drop --filter run/cap`: `TOTAL 573 PASS 573 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc.exe --filter examples`: `TOTAL 4 PASS 4 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- Check-time benchmark on `axiomc_bundle.ax` (3 interleaved runs): HEAD median `66.249s` vs NEW median `63.326s` (`-4.41%`, well within `<= +1%`).
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558q`: verified clean.

## Spec deviations
none

## Follow-ups
none

## Round 1
Fixed QA Round 0 findings F1 and F2:
- **F1 (`compiler/own/cap.ax`, `compiler/own/init.ax`, `compiler/driver/pipeline.ax`)**:
  - Removed the dangling `str_in: *const StrInterner` field from `CapGuards` (and `address_of(*str_in)` from `cap_guards_new`). Passed `str_in` directly into `own_cap_check_guarded` -> `own_cap_check_impl` -> `FastCapCtx` / `cap_guard_emit` / `capg_push_name` (and read `(*acc).str_in` in `capa_finish`), so `str_in` never escapes its stack frame.
  - Also fixed the second root cause uncovered during direct stderr verification: `HIR_PAT_BINDING` leaves `path.name.v == 0`, so `MIR_LOCAL_USER` declarations had `name.v == 0`. Added `pipe_fill_mir_local_names` (invoked only when `guards != null`, zero overhead on non-guard bodies) and `pipe_fill_async_hir_pat_names` (for `async fn` bodies before `session_lower_all_async`) in `compiler/driver/pipeline.ax` to recover the binding identifier from its declaration span (handling leading `mut `).
- **F2 (`compiler/driver/pipeline.ax`)**:
  - Updated `pipeline_stage_own` to build `guards` via `own_guards_build`, call `own_cap_check_guarded(view(*body), guards, view(ctx.sess.interner), mut_view(ctx.sess.diag_sink))`, and free `guards` with `cap_guards_free`.

### Round 1 verification (in `build-snap-T558q/`)
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK` (`sha256=cb1c29b2be23422986476e35cc63bc89b3c2cc6cf81e37acec063772fb63e819`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`).
- Direct `build/axiomc2.exe check` (human stderr + `--json`) verification across all 27 `tests/ui/drop_uses_view/*_err.ax`: **27/27 matched, 0 mismatches**:
  - `move_let_err.ax`: label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
  - `owner_declared_later_err.ax`: label `` `o` reads `w` when it is dropped ``, help ``declare `w` before `o` ``
  - `closure_once_err.ax`: label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
  - `unwind_only_err.ax` (`--panic unwind`): label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
  - `async_fn_err.ax`: label `` `g` reads `w` when it is dropped ``, help ``drop `g` first: write `drop(g);` before this line``
- `python tools/axtest.py --compiler build/axiomc2.exe --filter drop_uses_view -j 2`: `TOTAL 43 PASS 43 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke -j 2`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `292 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T558q`: verified clean (0 `REFUSED`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

STATUS: COMPLETE round=1
