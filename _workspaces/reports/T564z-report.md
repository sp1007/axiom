# T564z — CI fix: Windows bootstrap red after T558o/T564

## Cause
CI red at bca1b186 (Windows bootstrap step), last green 7919666c.
Reproduced locally by building frozen axiom0 on Linux with a POSIX host
shim (host.c replaced outside the repo; bootstrap/ untouched) and running
`axiom0 check` on the assembled Windows compiler bundle:

```
error[AX_MOVE_USE_AFTER_MOVE]: use of moved value
 --> bundle:179110  (*node).impl_it = synth_impl;
179105 | if (synth_impl as usize) != 0 {   ---------- moved here
1 error, 118 warnings
```

`compiler/interp/interp.ax` (T564) bound raw pointers without type
annotations (`let synth_impl = unsafe { (*synth_next).next };`). The
current compiler infers `*mut HirItem` (Copy); frozen axiom0 infers a
moved value, so the comparison consumed it. axiom0_parse_check passed
because it only parses.

## Fix
Annotate the pointer bindings in `interp_prelower_gens` and
`interp_lower_gen_if_needed`: `pre: *mut MirBody`, `gen_arena: *mut Arena`,
`body: *mut MirBody`, `synth_next/synth_impl: *mut HirItem`,
`node: *mut InterpPreloweredGen`. Annotation only, no semantic change,
no test/CI weakening.

## Verification (clean tree at bca1b186 + fix, Linux, -j2)
- axiom0 (shim build) `check` on Windows bundle: **0 errors**, 118 warnings (was 1 error).
- `axiom0_parse_check.py`: AXIOM0-PARSE OK.
- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK dcbb5dfc…
- Targeted `iter_gen closure_refill`: TOTAL 57 PASS 29 FAIL 0 SKIP 28 (windows-only).
- Smoke: TOTAL 57 PASS 52 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 526 files, 0 violations.

## Not verified
Windows leg itself (CI decides): axiom0 -> Stage-1/2/3 + fixed point on
Windows, hosted subset. Local axiom0 check used a POSIX host shim, so
host-intrinsic behaviour was not exercised.

## Files changed
- compiler/interp/interp.ax
- _workspaces/reports/T564z-report.md

STATUS: COMPLETE round=0
Note: taskctl changes REFUSED only because WIP of T659/T678/T599k sits under
this task's broad paths (compiler/, std/); accept with --allow-unlisted.
