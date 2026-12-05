# T504c Implementation Report

STATUS: COMPLETE round=0

## Summary
- Fixed `backend_resolve_fn_reloc_symbol` in `compiler/backend/session.ax` so a static initialiser referencing a program-defined `extern "C" fn` (`(*fn_it).body != 0`) emits the raw function symbol `sv` matching its `.text` definition, rather than the dead `__ax_externc_` prefix. Imported `@link("dll")` functions continue to emit `"dll$sym"`, and bodiless `extern "C"` declarations without `@link` emit `"KERNEL32.dll$sym"` (matching `lb_format_fn_item_sym_name`).
- Added the ADR-0053 D2 comment at `lb_fixed_xlat` in `compiler/lir/builder.ax` documenting that the read-only shadow (`A ^ 2^44`) is implementation-defined, never observable through `static_addr`/`addr_of`/`address_of`/casts, and that two `@addr` objects differing only in bit 44 may alias in hosted native execution.
- Added `tests/run/ffi/static_extern_c_fn_table.ax` testing a static table of two program-defined `extern "C" fn` (`cmp_asc`, `cmp_desc`) called through the table in `native` and `native-O1` with exact `stdout:` (`WEAK-NATIVE 0`).

## Files changed
- compiler/backend/session.ax
- compiler/lir/builder.ax
- tests/run/ffi/static_extern_c_fn_table.ax

## Verification
- `python tools/build_axiomc.py --out build-T504c --stage 3`: PASS (`FIXED-POINT (O1) OK`, `sha256(axiomc2_O1) == sha256(axiomc3_O1) == b23f91792e43236658c9624a4c3e41f997070df34b3e0f0683569ead967e2f31`, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build-T504c/axiomc2.exe --build-dir build-T504c --exclude-requires axiom0-internal run/ffi/static_extern_c_fn_table.ax run/ffi run/unsafe/addr_native link/dll/gnu_ld_run.test`: `TOTAL 82 PASS 82 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/taskgate.py --task T504c --compiler build-T504c/axiomc2.exe --build-dir build-T504c --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T504c-impl.json`: `own` (2/2 PASS), `lir` (64/64 PASS), `mc` (47/47 PASS), `selfhost` (108/108 PASS), `diff` (10/10 PASS), `run` (12/12 PASS), `ffi` (1/1 PASS), `archcheck` clean (252 files, 0 violations), `WEAK-NATIVE` 0 in own/changed tests. The only failure (`link/extern_method_name_clash/bind_shutdown_vs_methods.ax`, 2 results) is an unrelated dirty-tree file from `T454c`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504c`: verified after report creation.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
