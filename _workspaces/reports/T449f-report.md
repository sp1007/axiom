# T449f report

## Summary
`tools/affected_map.txt`, row `compiler/interp`: replaced the two targets `tests/conformance/p11/e11_4_async` and
`tests/conformance/p11/e11_5_executors` with `tests/conformance/p11` (all six P11 epics) and added
`tests/run/unsafe` (addr_native, oracle_ub, oracle_ub_alias, oracle_ub_compiler_sites). Resulting row:

    compiler/interp -> tests/run/basic tests/run/intrinsics tests/run/async tests/ui/async tests/std/async tests/conformance/p11 tests/run/unsafe tests/selfhost/interp

`tests/conformance/p13` was NOT added: `git ls-files tests/conformance/p13` is empty at HEAD 450e97c (T505's work is
still untracked); a later task adds it once tracked.

## Evidence (snapshot build-snap-T449f)
- `python tools/axtest_affected.py --check-map` -> `MAP-CHECK OK`, exit 0.
- Dry run `python tools/axtest.py --affected compiler/interp/x.ax --list`: 266 lines mention `conformance/p11`, 244
  mention `run/unsafe/oracle_ub*` (286 for `run/unsafe`); it prints
  `SELECT conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax <- compiler: map compiler/interp -> tests/conformance/p11`
  and the three mode lines `[interp] [native] [native-O1]` for it.
- Measured wall time of the two added targets, `-j 2`, `--no-cache`, compiler `build-snap-T311/build/axiomc2.exe`
  (a stage-2 axiomc2 built earlier on the same machine; the snapshot of this task has no axiomc2 and the change is
  tool-only, so the timing is representative):
  - `--filter run/unsafe`: 183 cases, 41 s, 183 PASS.
  - `--filter conformance/p11`: 183 cases, 192 s, 182 PASS, 1 FAIL
    (`conformance/p11/e11_2_atomics/litmus_atomic_ptr_tagged_epoch.ax [interp]`, AX_UNSAFE_INTERP_UB, exit 125:
    the known T311 gate finding §4.1, now selected by the row; its fix is T311/T501a's, not this task's).
  - Total about 4 minutes at `-j 2`, far under the ~30 min limit, so the full `tests/run/unsafe` is kept (no narrowing
    to `oracle_ub*` subdirectories needed). The row's other, pre-existing targets are unchanged.
- Note: the main-tree `build/axiom0.exe` is stale (T090) and cannot run P11 tests; not used.

## Files changed
- tools/affected_map.txt

STATUS: COMPLETE round=0
