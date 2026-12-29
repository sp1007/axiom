# T651x report — std/num AX_IO_WRITE_FAILED on Linux

## Root cause
Fixture bug in `tests/std/num/num_oracle.py`, not compiler/std: the oracle stages the
package at `<tmp>/<name>_<leg>` (e.g. `bits_O0`) and writes the built binary to the same
path `<tmp>/<name>_<leg>` plus extension. On Windows the `.exe` suffix keeps them
distinct; on Linux there is no extension, so `-o` pointed at the staged directory and
the compiler correctly refused with `AX_IO_WRITE_FAILED`. All 21 failures were this
collision at the build -O0 leg.

## Fix
Output binary renamed to `<name>_<leg>_bin[.exe]` in `num_oracle.py` (with comment).
No compiler or std change, no weakening: all three legs (interp, -O0, -O1) still run
and must agree.

## Evidence (snapshot build-snap-T651x, HEAD e1ac110)
- Before: `axtest --filter std/num` TOTAL 58 PASS 36 FAIL 21 SKIP 1.
- After: TOTAL 58 PASS 57 FAIL 0 SKIP 1, WEAK-NATIVE 0.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Fixed-point build OK (e57dca88…).

## Files changed
- tests/std/num/num_oracle.py
- _workspaces/reports/T651x-report.md

STATUS: COMPLETE round=0
