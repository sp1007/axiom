# T596 report

## Summary
`tests/ui/static_items/non_const_init_err.ax` no longer expects an error for reading an immutable `static` in a
`static` initialiser (SPEC-60 AXS-CTM-032 orders initialisers by their dependency graph). The two runtime-call cases
stay. No compiler change.

Added:
- `tests/run/static_items/init_order_dependency_dag.ax`: forward references, a chain of three, a `static` struct
  initialised from a later `static`, and reads of its fields. Output `5 8 16 8001 8002 48`, computed by hand.
- `tests/ui/static_items/init_cycle_err.ax` (`AX_CTM_CYCLE`).
- `tests/ui/static_items/init_reads_static_mut_err.ax` (`AX_CONC_UNSYNC_STATIC`).
- `tests/ui/static_items/init_reads_static_mut_unsafe_err.ax` (`AX_CONST_OVERFLOW`, today's code).

Removed the `non_const_init_err` line and its comment block from `_workspaces/baseline-failures.txt`.

Decision: the cycle case also gets `AX_CONST_OVERFLOW` on the second member. The test pins both diagnostics with a
comment, because compiler changes are out of scope and the ui runner fails on unexpected diagnostics. Whoever fixes
the cascade removes that annotation.

## Files changed
- tests/ui/static_items/non_const_init_err.ax
- tests/ui/static_items/init_cycle_err.ax
- tests/ui/static_items/init_reads_static_mut_err.ax
- tests/ui/static_items/init_reads_static_mut_unsafe_err.ax
- tests/run/static_items/init_order_dependency_dag.ax
- _workspaces/baseline-failures.txt

## Tests
In `build-snap-T596`, compiler from `python tools/build_axiomc.py --out build` (fixed point, `axiomc2.exe` sha256
`ca3e0393...`).
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build -j 2 --progress ui/static_items run/static_items`:
  TOTAL 33 PASS 32 FAIL 1. The failure was the cycle case before its second annotation was added.
- After adding it, `... -j 2 --no-cache run/static_items/init_order ui/static_items`: TOTAL 15 PASS 15 FAIL 0,
  WEAK-NATIVE 0.
- Mutation check (snapshot only, then restored): expected `48` changed to `47` in the new run test gave FAIL in
  interp, native and native-O1 (3 of 3).
- `grep non_const_init_err _workspaces/baseline-failures.txt`: no match.

## Spec deviations
Compiler behaviour that differs from SPEC-60 (tests pin what it does today):
1. A runtime call in a `static` initialiser, and a read of `static mut` inside `unsafe`, report `AX_CONST_OVERFLOW`;
   AXS-CTM-032 names `AX_CTM_NON_CONST_STATIC_INIT`. That code is declared in `compiler/diag/code.ax`, and a grep of
   `compiler/` found no place that emits it.
2. A two-item initialiser cycle reports `AX_CTM_CYCLE` and then a follow-on `AX_CONST_OVERFLOW`.

## Follow-ups
- Emit `AX_CTM_NON_CONST_STATIC_INIT` for non-constant `static` initialisers, then update `non_const_init_err.ax` and
  `init_reads_static_mut_unsafe_err.ax`.
- Suppress the follow-on diagnostic after `AX_CTM_CYCLE`, then drop the second annotation in `init_cycle_err.ax`.

STATUS: COMPLETE round=0
