# T504e Report — affected-map coverage of the unsafe / address / FFI groups

STATUS: COMPLETE round=0

## Summary
Updated `tools/affected_map.txt` so that changes in `compiler/lir`, `compiler/backend`, `compiler/types`, `compiler/mir`, and `compiler/interp` select the placed-fn, FFI/DLL, and E13.1 conformance test groups (`tests/run/unsafe`, `tests/ui/unsafe`, `tests/run/ffi`, `tests/link/dll`, `tests/link/gnu_ld_t504`, `tests/conformance/p13/e13_1_unsafe_ffi_addr`), all verified as tracked at HEAD.

## Files changed
- tools/affected_map.txt

## Verification
- `python tools/axtest_affected.py --check-map`: `MAP-CHECK OK` (exit 0).
- `python tools/axtest.py --affected compiler/lir/builder.ax --list`: exit 0; confirmed all 5 added groups are selected:
  - `conformance/p13/e13_1_unsafe_ffi_addr`: 27
  - `link/dll`: 5
  - `link/gnu_ld_t504`: 4
  - `run/ffi`: 12
  - `run/unsafe`: 123
  (alongside existing `lir`: 64, `mc`: 47, `run/native`: 4, `selfhost/`: 7).
- `python -m unittest discover -s tools/tests -p "test_*.py"`: Ran 33 tests in 12.354s, `OK` (exit 0).
- `python tools/archcheck.py`: `archcheck: 252 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504e` & `harness_check.py`: verified after report creation.
