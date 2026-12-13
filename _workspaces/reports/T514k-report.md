# T514k report

## Summary
Parameterized every `Box` signature and constructor literal in `std/alloc/box.ax` with `<T>`:
- `impl<T> Drop for Box<T>`: `fn drop(self: mut_view<Box<T>>)`
- `pub fn box_new<T>(val: T) -> Box<T>` (returns `Box<T> { ptr: p }`)
- `pub unsafe fn box_into_raw<T>(b: mut_view<Box<T>>) -> *mut T`
- `pub unsafe fn box_from_raw<T>(p: *mut T) -> Box<T>` (returns `Box<T> { ptr: p }`)
- `pub unsafe fn box_as_ptr<T>(b: view<Box<T>>) -> *const T`
- `pub unsafe fn box_as_mut_ptr<T>(b: mut_view<Box<T>>) -> *mut T`

With the type parameter present on all `Box<T>` signatures, `box_new(v)` and `box_new<T>(v)` return a concrete `Box<T>`, drop glue for `T` runs via `drop_in_place<T>` before `heap_free` in `--interp`, native `-O0`, and native `-O1`, and native images no longer emit an unresolved `Box.dll!drop` import.

Other updates:
- Grepped `std/` and `compiler/` for callers of `std.alloc.box` / `box_new` / `box_into_raw` / `box_from_raw` / `box_as_ptr` / `box_as_mut_ptr`; there were no std or compiler callers relying on bare `Box`.
- Switched the T514b tests in `tests/run/global_allocator/` (`box_drop_before_dealloc.ax`, `counting_box_vec_string.ax`) and `tests/std/global_alloc_dispatch/` (`freestanding_box_vec.ax`, `ui_box_without_global_allocator.ax`) from hand-built `Box<T>` to `box_new<T>(...)` per the T514b QA note.
- Left locked `tests/std/alloc/qa_box.ax` and `tests/std/alloc/qa_vec_box.ax` untouched because they define self-contained local `Box<T>` types (they do not import `std.alloc.box`) and pass as-is.
- Added `tests/run/box_typed/` covering inferred `box_new(Noisy { id: 7 })`, explicit `box_new<Noisy>(..)`, `box_as_ptr`/`box_as_mut_ptr`, drop-before-dealloc ordering with a counting `GlobalAlloc`, `box_into_raw` + `box_from_raw` single-drop ownership transfer, nested `Box<Box<Noisy>>` inner-then-outer drop/free order, moved-from `Box<Noisy>` no-drop semantics, and a PE32+ import-table oracle verifying no `Box.dll` import is emitted at `-O0` or `-O1`.

## Files changed
- std/alloc/box.ax
- tests/run/box_typed/box_drop_order.ax
- tests/run/box_typed/box_into_from_raw.ax
- tests/run/box_typed/box_moved_no_drop.ax
- tests/run/box_typed/box_nested_drop.ax
- tests/run/box_typed/box_no_box_dll_import.test
- tests/run/box_typed/box_no_box_dll_import_oracle.py
- tests/run/global_allocator/box_drop_before_dealloc.ax
- tests/run/global_allocator/counting_box_vec_string.ax
- tests/std/global_alloc_dispatch/freestanding_box_vec.ax
- tests/std/global_alloc_dispatch/ui_box_without_global_allocator.ax

## Tests
All run inside `build-snap-T514k` against `build/axiomc2.exe` (fixed-point verified `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9a440f93a8144d174fc3b4613f79430da58ea412c1484fda2d1a809fedf0c818`):
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter run/box_typed` -> `TOTAL 13 PASS 13 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter run/global_allocator` -> `TOTAL 12 PASS 12 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter std/global_alloc_dispatch` -> `TOTAL 5 PASS 5 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter std/alloc/qa_box` -> `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter std/alloc/qa_vec_box` -> `TOTAL 3 PASS 3 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter run/drop_in_place_glue` -> `TOTAL 21 PASS 21 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter conformance/p15/e15_2_alias_escape` -> `TOTAL 22 PASS 22 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --no-cache --filter ui/freestanding` -> `TOTAL 21 PASS 21 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter bundles_current` -> `TOTAL 34 PASS 34 FAIL 0` (`WEAK-NATIVE 0`)
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke` -> `TOTAL 56 PASS 56 FAIL 0`
- `python tools/archcheck.py` -> `archcheck: 270 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` -> `HARNESS OK`
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T514k` -> clean (verified after writing this report)

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
