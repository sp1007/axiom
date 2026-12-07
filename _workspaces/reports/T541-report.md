# T541 — extern import name vs Axiom method symbol (report, round 0)

## Result
COMPLETE: `extern` imports own their verbatim symbol names, all Axiom `impl` methods and any Axiom function colliding with an `extern` import are renamed with `mangle_collision_name`, and the `GetProcAddress` workaround in `std/sys/windows/iocp.ax` has been removed.

## Root cause & fix
1. **`compiler/mir/builder.ax` (`mb_dedup_mono_names`, `mir_prepare_mono_for_async`):**
   - `mb_dedup_mono_names` previously only counted `MonoInstance`s, ignoring `extern` imports (`abi != 0`, `body == 0`) and non-monomorphized `impl` methods lowered later via `mir_build_fn`. As a result, a lone Axiom method named `bind` or `shutdown` kept the verbatim symbol and collided with `ws2_32` imports (or `-lws2_32` in GNU `ld` cross-linking of `--kind obj` outputs).
   - Recorded all `extern` import names (`ext_names`) and `impl` method symbols (`impl_syms`), excluded `mb_is_atomic_fn_item` (`std.sync.atomic` intrinsic methods) and `@no_mangle` / `extern` definitions from renaming, and added a post-pass over `(*hir).items` (using `renamed_items` to avoid double-renaming) so non-monomorphized `impl` methods and `extern`-colliding Axiom functions are renamed before `mir_build_fn`.
   - Also ensured `mir_prepare_mono_for_async` calls `mb_dedup_mono_names` when `thir_is_mono_prepared` is already set, and added `mb_item_has_self` so static trait calls without a `self` parameter (e.g. `T.smul_vec4`) do not set `receiver_ty` from `args[0]`.
2. **`std/sys/windows/iocp.ax`:**
   - Removed `GetModuleHandleA` / `GetProcAddress` externs, `WinAioRt.{bind_fn,shutdown_fn}`, the dynamic lookup in `win_aio_ensure_wsa`, and `win_ws2_bind` / `win_ws2_shutdown`; declared `bind` and `shutdown` directly in the `@link("ws2_32") extern "system"` block.
3. **`tests/link/extern_method_name_clash/bind_shutdown_vs_methods.ax`:**
   - Verified reproduction on `HEAD` (`build/axiomc2.exe`: CRASH `3221225477` in both `native` and `native-O1`) and pass with the fix.
4. **`tests/link/lib/coff_lib_oracle.py`:**
   - Added `@no_mangle` to `m1_helper.ax` (`helper_compute`) and `m2_entry.ax` (`entry_compute`) in §3 (`multi.lib`), per T541's rule that only `extern` imports and `@no_mangle` items own verbatim symbol names.

## Verification
- **Stage 3 bootstrap (`python tools/build_axiomc.py --out build-T541 --stage 3`):** `FIXED-POINT (O1) OK` (`sha256=37fede67b429933ca10c4c39e83901a8b821ad9499b1ae5e559f5ca491004320`, 10,711,040 bytes), `STAGE0-GUARD OK` (6/6 smoke programs byte-identical).
- **Targeted `axtest.py` (`build-T541/axiomc2.exe`):**
  - `link/extern_method_name_clash`, `link/lib/coff_lib.test`, `link/dll/gnu_ld_run.test`, `std/async/io`, `std/async/reactor`, `std/tensor_matrix/matrix_and_kernels.ax`: `TOTAL 52 PASS 52 FAIL 0` (`WEAK-NATIVE 0`).
  - `--smoke`: `TOTAL 57 PASS 57 FAIL 0`.
  - `link`: `TOTAL 69 PASS 69 FAIL 0` (`WEAK-NATIVE 0`).
- **Repo gates:** `archcheck.py` (0 violations), `taskctl.py changes T541` (0 REFUSED), `harness_check.py` (`HARNESS OK`).

## Files changed
- compiler/mir/builder.ax
- std/sys/windows/iocp.ax
- tests/link/extern_method_name_clash/bind_shutdown_vs_methods.ax
- tests/link/lib/coff_lib_oracle.py

STATUS: COMPLETE round=0
