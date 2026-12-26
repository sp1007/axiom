# T558g Report — E14.2 — Native `len(x)` of an array payload of an enum

## Cause
Confirmed: the `MIR_RVALUE_LEN` branch in `compiler/lir/builder.ax` (line 4545) manually walked place projections instead of calling `get_place_type(mut_view(*b), view(rv.place))`, omitting `MIR_PROJ_DOWNCAST` / `TY_ENUM` variant fields and `MIR_PROJ_SUB_SLICE`. As a result, `len(x)` on an enum payload (or any place through a downcast) fell through to `emit_const(..., 0u64, usize_ty)` and silently returned `0` natively. It also silently returned `0` for `TY_SLICE` and for unhandled projections/types.

## Changes
- `compiler/lir/builder.ax`:
  - In `MIR_RVALUE_LEN`, validate that every projection in `rv.place` is one of `MIR_PROJ_DEREF`, `MIR_PROJ_FIELD`, `MIR_PROJ_INDEX`, `MIR_PROJ_DOWNCAST`, `MIR_PROJ_SUB_SLICE` (otherwise set `b.has_ice = true`).
  - Replace the manual projection walk with `get_place_type(mut_view(*b), view(rv.place))` (the same helper used by other rvalues, covering enum variant downcasts, struct/tuple/coroutine/closure fields, index, sub-slice, deref, and combinations).
  - For `TY_SLICE` whose final projection is `MIR_PROJ_DEREF`, load the fat-pointer length at offset `+8` from the base place (matching `MIR_RVALUE_REF`). Otherwise set `b.has_ice = true` instead of returning `0`.
  - For any other/unhandled type kind (`t == 0` or not `TY_ARRAY`/`TY_VIEW`/`TY_MUT_VIEW`/`TY_STR`/`TY_SLICE`), set `b.has_ice = true` instead of returning `0`.
- `tests/run/derive_bodies/guard_places.ax`:
  - Changed `guard_len` from `len(x) < 100` to `len(x) == 2` so it verifies the value as well as the drops.
- `tests/run/enum_payload_len/enum_payload_len.ax`:
  - New run test (interp, native, native-O1; exact stdout) covering `len` of array and slice payloads in guards and arms, owned and through a `view`, nested enums, struct fields (`arr` and `sl`), array elements (`m[0]`, `m[1]`), tuple fields (`t.0`), and two variants with different array lengths (`A3([3]i32)` vs `A5([5]i32)`).

## Verification (snapshot `build-snap-T558g/`, HEAD `0466e46` + T558g changes)
- **Stage-3 build** (`build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir _workspaces/artifacts/compiler-cache`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == bb293a521b204def876f550c078cfa6578aaa80b54fe443bd4c0497fcb2718ea`
  - `STAGE0-GUARD OK: axiomc1 and B produced byte-identical .exe on 7 smoke program(s) (O1, incl. Xin chào thế giới)`
  - `BUILD-AXIOMC OK`
- **Targeted `axtest.py`** (`run/enum_payload_len run/derive_bodies lir selfhost/lir`):
  - `WEAK-NATIVE 0`
  - `TOTAL 157 PASS 157 FAIL 0 SKIP 0 XFAIL 0`
- **Smoke `axtest.py`** (`--smoke`, seed `1245042121`):
  - `WEAK-NATIVE 1` (pre-existing outside T558g)
  - `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`
- **Mutation proof** (running `run/enum_payload_len` and `run/derive_bodies/guard_places.ax` against unfixed HEAD compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_7f04116b90fac46f.exe`):
  - `TOTAL 6 PASS 2 FAIL 4 SKIP 0 XFAIL 0`
  - `run/derive_bodies/guard_places.ax [native]` & `[native-O1]`: expected `len: T`, actual `len: F`.
  - `run/enum_payload_len/enum_payload_len.ax [native]` & `[native-O1]`: expected `arr3_guard=3`, actual `BAD_OWNED_ARR`.
- **`python tools/archcheck.py`**: `292 files scanned, 0 violations`.

## Files changed
- compiler/lir/builder.ax
- tests/run/derive_bodies/guard_places.ax
- tests/run/enum_payload_len/enum_payload_len.ax

STATUS: COMPLETE round=0
