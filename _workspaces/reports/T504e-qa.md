# T504e QA Report

VERDICT: PASS round=0

Files changed: (none)

## Scope & Diff Audit (`build-snap-T504e/`, HEAD `8952473b`)
- `git -C build-snap-T504e diff -- tools/affected_map.txt`:
  - `compiler/backend`: added `tests/run/unsafe tests/run/ffi tests/link/dll tests/link/gnu_ld_t504 tests/conformance/p13/e13_1_unsafe_ffi_addr` (1 line).
  - `compiler/interp`: added `tests/conformance/p13/e13_1_unsafe_ffi_addr` (`tests/run/unsafe` already present, 1 line).
  - `compiler/lir`: added `tests/run/unsafe tests/run/ffi tests/link/dll tests/link/gnu_ld_t504 tests/conformance/p13/e13_1_unsafe_ffi_addr` (1 line).
  - `compiler/mir`: added `tests/run/unsafe tests/ui/unsafe tests/conformance/p13/e13_1_unsafe_ffi_addr` (1 line).
  - `compiler/types`: added `tests/run/unsafe tests/ui/unsafe tests/conformance/p13/e13_1_unsafe_ffi_addr` (1 line).
- All 6 target directories verified tracked at HEAD via `git -C build-snap-T504e ls-files` (`tests/run/unsafe`: 126, `tests/ui/unsafe`: 31, `tests/run/ffi`: 11, `tests/link/dll`: 10, `tests/link/gnu_ld_t504`: 5, `tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27).
- Zero changes to `tools/axtest_affected.py`, `compiler/`, `docs/`, or `bootstrap/axiom0/`.

## Verification Results
- `python tools/axtest_affected.py --check-map` (in `build-snap-T504e/`): `MAP-CHECK OK` (exit 0).
- `python tools/axtest.py --affected compiler/lir/builder.ax --list` (in `build-snap-T504e/`): exit 0; selects all 5 added groups (`tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27, `tests/link/dll`: 5, `tests/link/gnu_ld_t504`: 4, `tests/run/ffi`: 11, `tests/run/unsafe`: 123) plus `tests/lir`: 64, `tests/mc`: 47, `tests/run/native`: 4, `tests/selfhost/lir`: 3.
- `python tools/axtest.py --affected compiler/types/typeck.ax --list`: exit 0; selects `tests/run/unsafe`: 123, `tests/ui/unsafe`: 30, `tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27 (plus `tests/typeck`: 32, `tests/ui/typeck`: 21, `tests/selfhost/types`: 3).
- `python tools/axtest.py --affected compiler/mir/builder.ax --list`: exit 0; selects `tests/run/unsafe`: 123, `tests/ui/unsafe`: 30, `tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27 (plus `tests/mir`: 163, `tests/verify`: 29, `tests/run/drop`: 52, `tests/selfhost/mir`: 3, `tests/selfhost/drop`: 4).
- `python tools/axtest.py --affected compiler/interp/eval.ax --list`: exit 0; selects `tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27 and `tests/run/unsafe`: 123 (plus existing interp groups).
- `python tools/axtest.py --affected compiler/backend/session.ax --list`: exit 0; selects all 5 added groups (`tests/conformance/p13/e13_1_unsafe_ffi_addr`: 27, `tests/link/dll`: 5, `tests/link/gnu_ld_t504`: 4, `tests/run/ffi`: 11, `tests/run/unsafe`: 123) plus `tests/run/native`: 4, `tests/mc`: 47, `tests/diff`: 10, `tests/selfhost/backend`: 3.
- `python -m unittest discover -s tools/tests -p "test_*.py"` (in `build-snap-T504e/`): Ran 33 tests in 102.807s, `OK` (exit 0).
- `python tools/archcheck.py` (in `build-snap-T504e/`): `archcheck: 252 files scanned, 0 violations` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T504e` (in main root): `stage _workspaces/reports/T504e-report.md`, `stage tools/affected_map.txt`, 0 `REFUSED` (exit 0).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` (in main root): `HARNESS OK` (exit 0).
