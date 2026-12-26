# T651n report

## Summary
Completed both Part 1 (shared runtime-symbol renaming for Windows and Linux, plus removing the two `ExitProcess(101)` fallbacks in `frame.ax` and the `ExitProcess` rewrite in `target_linux.ax`) and Part 2 (`simd_extract`/`simd_insert` runtime lane bounds checks going through `MIR_TERM_ASSERT` with `assert_unwind` and `lb_unwind_mode` so `--panic unwind` + `catch_unwind` catches them and runs in-frame destructors).

### Part 1 — Shared reserved-name renaming
- Generalized `linux_rename_reserved` in `compiler/driver/target_linux.ax` into `target_rename_reserved(..., unhosted, for_linux)` (keeping `linux_rename_reserved` as a wrapper).
- Wired `target_rename_reserved` in `compiler/driver/pipeline.ax` for all `is_build_mode` targets (EXE, DLL, LIB, OBJ) on both Windows and Linux.
- Collected the Windows hosted runtime symbol set directly from `compiler/link/import.ax`, `compiler/link/linker.ax`, and `compiler/driver/pipeline.ax`:
  - Always reserved (hosted & freestanding): `axiom_panic` (class 2: `@no_mangle` / `@panic_handler` opt-in).
  - Hosted (`!unhosted`): `ax_main`, `axiom_start`, `__ax_host_print`, `__ax_host_print_int`, `__ax_panic_hook`, `__ax_panic_hook_set`, `__ax_main_guard`, `__C_specific_handler`, `_tls_index`, `_tls_used`, `_tls_start`, `_tls_end`, `__xl_a`, and the `__ax_unwind_*` runtime symbols (`raise`, `resume`, `payload`, `abort_ffi`, `abort_double`, `report`, `fmtbuf`, `tls`, `xdata_raise`, `xdata_guard`).
- Preserved bodyless `extern` declarations (`body == 0 && abi != 0` for `fn`, `abi != 0` for `static`) so callers can still bind runtime hooks such as `extern "C" { fn __ax_panic_hook_set(...); }` and `extern "C" { fn ExitProcess(...); }` in freestanding tests.
- Preserved optional DLL extension hooks (`_DllMainCRTStartup`, `__ax_resolve_module_bindings`, `__ax_dll_entry_*`) because `compiler/link/import.ax` intentionally honors them when defined by a DLL input object.
- Removed both `ExitProcess(101)` fallbacks from `compiler/target/x64/frame.ax` (`x64_encode_mi_vec_mem_masked` and `avx2_emit_gather`), replacing them with `x64_ud2` because `lb_check_masked_mem_bounds` in `compiler/lir/builder.ax` already bounds-checks every active lane before emitting those instructions.
- Removed the `ExitProcess` -> `__ax_linux_exit$rt` rewrite from `linux_prepare_object` in `compiler/driver/target_linux.ax`, and removed `ExitProcess` from `tx_reserved_name`.
- Added `tests/run/runtime_names/{axiom_panic,ax_main,host_print,runtime_misc,static_reserved}.ax`.

### Part 2 — `simd_lane_panic` ordinary panic & unwinding
- In `compiler/mir/builder.ax`, `mb_simd_emit_lane_bounds_assert` emits `MIR_TERM_ASSERT` (`"index out of bounds"`, via `mb_emit_range_cmp_assert`) for runtime lane indices on `MIR_RVALUE_EXTRACT` and `MIR_RVALUE_INSERT` before emitting the SIMD rvalue, so `--panic unwind` attaches `assert_unwind` and runs in-frame destructors (same path as array indexing). Fixed a move-after-use on `usize_ty` (`TypeId` is non-Copy) by storing `usize_ty_v: u32` and `bool_ty_v: u32`.
- In `compiler/lir/builder.ax`, updated `lb_emit_simd_assert` to check `lb_unwind_mode(view(*b))` and emit `switch cond_ok [0: panic_bb] otherwise next_bb` + `lb_emit_panic_block` (calling `__ax_unwind_raise`) under `--panic unwind`, keeping `LIR_TERM_ASSERT` in abort mode.
- Added `tests/run/simd_lane_panic/{extract_abort,insert_abort,extract_unwind,insert_unwind}.ax`.

## Files changed
- compiler/driver/pipeline.ax
- compiler/driver/target_linux.ax
- compiler/lir/builder.ax
- compiler/mir/builder.ax
- compiler/target/x64/frame.ax
- tests/run/runtime_names/ax_main.ax
- tests/run/runtime_names/axiom_panic.ax
- tests/run/runtime_names/host_print.ax
- tests/run/runtime_names/runtime_misc.ax
- tests/run/runtime_names/static_reserved.ax
- tests/run/simd_lane_panic/extract_abort.ax
- tests/run/simd_lane_panic/extract_unwind.ax
- tests/run/simd_lane_panic/insert_abort.ax
- tests/run/simd_lane_panic/insert_unwind.ax

## Tests
- `python tools/build_axiomc.py --stage 3 --out build` (in `build-snap-T651n`): `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == cdfb921828737e30e5f2b33a193528a3d8063347972503a9179b8b9dd92bc033`, `STAGE0-GUARD OK`
- `python tools/axtest.py --compiler build/axiomc2.exe --filter run/runtime_names --filter run/simd_lane_panic --filter run/simd --filter link/dll` (in `build-snap-T651n`): `TOTAL 186 PASS 186 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `python tools/axtest.py --compiler build/axiomc2.exe --smoke` (in `build-snap-T651n`): `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `_workspaces/parked/arch-findings-1225/simd.ax`:
  - `interp`: `panic: index out of bounds`, exit `101`
  - `native` (default): `panic: index out of bounds`, exit `101`
  - `native --panic unwind`: `caught err`, exit `0`
- Linux `--target x86_64-linux` in WSL (`Ubuntu-26.04 --exec`):
  - all 5 `tests/run/runtime_names/*.ax` passed (exact stdout, `panic: index out of bounds`, exit `101`)
  - `tests/run/simd_lane_panic/extract_abort.ax` and `insert_abort.ax` passed (`panic: index out of bounds`, exit `101`)
  - `extract_unwind.ax` / `insert_unwind.ax` report expected `AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support --panic unwind yet; use --panic abort (the default)`
- `python tools/archcheck.py`: `292 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T651n` (after report update): pending below
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: pending below

## Spec deviations
none

## Follow-ups
- `x86_64-linux` does not yet support `--panic unwind` (`AX_TARGET_UNSUPPORTED_OP`), so `extract_unwind.ax` / `insert_unwind.ax` are verified on Windows and interp only until Linux unwinding is implemented.

STATUS: COMPLETE round=0
