# T533c report — module_rel host exit 13 vs 42

## Root cause
Not the compiler or exit-code path: oracle arithmetic was wrong.
`plugin_run(40) = host_add(40,2)=42 + gold 41 (after increment) + self_ping(0)=1 = 84`,
but the host success condition required `v == 83` and the phase-2 marker expected
`PLUGIN_RET 83`. On Windows everything worked (PLUGIN_RET 84, GOLD 41, BAD_NULL)
and the host correctly took the else branch, exiting 13. The conformance oracle
computes its expected value correctly (94 with table_sum), which is why that leg passed.

## Fix
`tests/link/module_rel_dll/module_rel_dll_oracle.py`: host condition `v == 84`
with the arithmetic spelled out in a comment; phase-2 marker `PLUGIN_RET 84`.
No compiler change, no test weakening — the check is now exact.

## Evidence (snapshot build-snap-T533c)
- Stage-3 FIXED-POINT (O1) OK, sha256 b0b0e1c9…, 8,002,600 bytes.
- `axtest --filter module_rel --no-cache`: TOTAL 8 PASS 8 FAIL 0.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.
- Windows execution leg remains CI proof after push.

## Files changed
- tests/link/module_rel_dll/module_rel_dll_oracle.py

STATUS: COMPLETE round=0
