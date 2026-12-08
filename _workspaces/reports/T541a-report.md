# T541a — Drop impl symbols regain canonical `X$drop` (report, round 0)

## Result
User `Drop` impl methods are emitted as `X$drop` / `X$drop$N` again; the T541 extern-import vs method clash fix is unchanged.

## Root cause and fix
T541 added `is_impl_w` / `is_impl_m` ("every impl member") to the rename rules in `mb_dedup_mono_names`
(`compiler/mir/builder.ax`). The Drop members already carry a unique compiler-mangled name from
`tc_mangle_drop_impls` (`X$drop`, `X$drop$N`; symbol ids `0x70000000 + n`), so the blanket rule suffixed them
with `_<symbol id>` (`Foo$drop_1879048193`).

Fix: new helper `mb_name_is_compiler_mangled(str_in, name_v)` (name contains `$`; a user identifier cannot, and
an `extern` import cannot be spelled so). Both impl-member conditions now require `!mb_name_is_compiler_mangled`:
- `is_impl_w` in the monomorphized-instance pass;
- `is_impl_m` in the post-pass over non-monomorphized members.
`has_ext` (name equals an `extern` import) and the real duplicate count (`cnt >= 2`) are untouched, so
`bind`/`shutdown` methods are still renamed and generic Drop instances with equal names still get disambiguated.
`compiler/types` was not touched.

## Tests
- New `tests/run/mangle/drop_vs_extern_method.ax` (`// test: helper`, driven by `drop_symbols_check.py`): `impl Drop for Gate`
  plus a method `Gate.bind` in a program that also declares `extern fn bind`. Expects `Gate$drop` defined and
  `bind` NOT defined by the object.
- `tests/run/mangle/drop_symbols_check.py`: added that program and a negative check (`FORBIDDEN`, and any
  `<Type>$drop_...` defined symbol is a failure).
- Fails on HEAD afe88fb0 (HEAD-only cached compiler `axiomc2_O1_471d7eac9a846417.exe`): `DROP-SYMBOLS FAIL 10`
  (e.g. `Gate$drop_1879048193` defined, `Gate$drop` missing; the method became `bind_2147483648`, so the extern clash
  stays fixed there too).
- In `build-snap-T541a` (stage-3 build, FIXED-POINT (O1) OK, STAGE0-GUARD OK):
  `axtest.py run/mangle link/extern_method_name_clash selfhost/stage1/stage1_bootstrap` -> TOTAL 19 PASS 19 FAIL 0;
  `--smoke` -> TOTAL 57 PASS 57 FAIL 0. `archcheck.py`: 0 violations.
- `_workspaces/baseline-failures.txt`: removed the two T541a lines and their now-orphaned header comment.

## Notes
- `taskctl snapshot` skips `compiler/mir/builder.ax` (it is only under `locks:`, not `paths:`), so I copied it into the
  snapshot by hand before building; the main-tree file is the one to be committed.

## Files changed
- compiler/mir/builder.ax
- tests/run/mangle/drop_vs_extern_method.ax
- tests/run/mangle/drop_symbols_check.py
- _workspaces/baseline-failures.txt
- _workspaces/reports/T541a-report.md

STATUS: COMPLETE round=0
