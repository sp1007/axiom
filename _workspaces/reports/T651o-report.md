# T651o Report — E16.9: Every function a program uses is emitted

## Summary
Fixed all five rows of T651o:

1. **Multi-module std calls after `main.ax` (`src/z.ax`)**: `use_multi_mod_objs` in `compiler/driver/pipeline.ax` passed `include_std_weak = (obj_count == 0)`, so only the first module (alphabetically before `main.ax`) emitted reachable `std` helpers. Changed to `true` so every module object emits its reachable weak `std` helpers (deduplicated by the linker via `.axmeta` `SYM_BIND_WEAK`).
2. **Missing MIR rvalue/stmt/terminator kinds (`[f; n]`, overflow ops, SIMD, atomics, inline asm, etc.)**: Replaced the three duplicated incomplete walks (`pipe_bodies_ref_sym`, `pipe_mark_body_static_refs`, `pipe_mark_body_std_refs`) with a single shared visitor `pipe_visit_body_operands` covering every local symbol and every `MIR_STMT_*` (0..5), `MIR_RVALUE_*` (0..15, including `REPEAT` + `repeat_count_op`, `OVERFLOWS_BINARY_OP`, and all 6 SIMD kinds via `mir_rvalue_is_simd`), and `MIR_TERM_*` (0..7). Unknown kinds set `unknown_kind = true` and trigger `AX_ICE_INTERNAL` via `backend_report_ice`.
3. **`static` / `const` initialisers referencing functions**: Added `backend_collect_const_fn_syms` in `compiler/backend/session.ax` (reusing `find_agg_reloc_locations` for `CONST_AGGREGATE` and scalar `TY_FN`) and `pipe_mark_hir_const_and_static_std_refs` in `compiler/driver/pipeline.ax`, invoked in both default build and `--low-memory` streaming mode. Also walks `MIR_LOCAL_CONST` / `MIR_LOCAL_STATIC` initialisers encountered inside bodies.
4. **Private generic functions across modules (`AX_LINK_ABI_MISMATCH`)**: For `for_lib || for_obj || filter_fid_v != 0u32`, private monomorphized clones (`vis.kind == 0 && !has_export && pipe_is_mono_clone(...)`) are now emitted as `SYM_LOCAL` in `driver_emit_objmodel_filtered_ex` and omitted from global `.axmeta` `AXMETA_ENTRY_DEF` entries in `pipe_emit_axmeta_section`. This prevents collisions and false `AX_LINK_ABI_MISMATCH` errors in separate `--kind obj` builds, `--kind lib` builds, and `--low-memory` per-module (`.lm.*.obj`) builds.
5. **`--kind lib` / `--kind obj` generic & std instances + DLL import heuristic**:
   - Enabled emitting used monomorphized clones, default trait method instances, reachable `std` functions, and reachable `std` statics in `for_lib` builds (as weak globals in `.axmeta`).
   - Updated `pipe_wants_host_providers` in `compiler/driver/pipeline.ax` to include `ARTIFACT_LIB` and `ARTIFACT_OBJ` so `__ax_host_*` provider functions needed by emitted `std` helpers (e.g. `__ax_host_os_kind`, `__ax_host_stdio`, `__ax_host_write`) are available.
   - Added `is_plausible_dll_import_sym` in `compiler/link/import.ax` so `import_discover_from_relocs` never treats mangled Axiom symbols containing `$` (dots in non-`.dll` prefix, `__ax_*`, multiple `$`, or `_I...E` generic suffixes) as Windows DLL imports; undefined Axiom symbols are now always reported as `AX_LINK_UNDEFINED_SYMBOL`.

## Smoke Binary Sizes (Before vs After)

| Program | Mode | Before (HEAD `bb293a52`) | After (`9a964c28`) | Delta |
|---|---|---:|---:|---:|
| `s_exit.ax` | default (`-O0`) | 2048 B | 2048 B | 0 B |
| `s_exit.ax` | `-O1` | 2048 B | 2048 B | 0 B |
| `s_println.ax` | default (`-O0`) | 26112 B | 26112 B | 0 B |
| `s_println.ax` | `-O1` | 12288 B | 12288 B | 0 B |
| `s_unicode.ax` | default (`-O0`) | 26112 B | 26112 B | 0 B |
| `s_unicode.ax` | `-O1` | 12288 B | 12288 B | 0 B |

## Verification
- **Stage-3 build (`build-snap-T651o/`)**:
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9a964c28a81c936c47d06b7b10dcb5c9ffe19596f5ccb5bc7d1003c725b9c78a (11237376 bytes)`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
- **`tests/build/std_reach/check_std_reach.py`**: `std_reach checks passed (with WSL)` (Windows default, `--low-memory`, separate `--kind obj` diff/eq sigs, `--kind lib` with generic + `std.io.println` + `std.path.is_separator`, and Linux via WSL).
- **`tools/axtest.py --smoke`**: `TOTAL 60 PASS 60 FAIL 0 SKIP 0 XFAIL 0`.
- **`tools/axtest.py build/std_reach build/low_memory link driver selfhost/driver selfhost/obj_link_driver`**: `TOTAL 267 PASS 264 FAIL 3 SKIP 0 XFAIL 0`.
  - Pre-existing at HEAD (verified directly against cached HEAD binary `axiomc2_O1_db9708fb46cb8d06.exe`):
    - `link/freestanding/freestanding_image.test` (identical 0-byte `.fwtext` section, `halt_forever` not in `objdump -d`).
    - `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax` [native & native-O1] (identical `exit code 113` at HEAD).
- **`python tools/archcheck.py`**: `archcheck: 292 files scanned, 0 violations`.

## Files changed
- compiler/backend/session.ax
- compiler/driver/pipeline.ax
- compiler/link/import.ax
- tests/build/std_reach/check_std_reach.py
- tests/build/std_reach/std_reach.test

STATUS: COMPLETE round=0
