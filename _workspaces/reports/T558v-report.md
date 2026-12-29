# T558v report — closure_in_default_err diagnostic missing on CI

## Root cause

Not CI/seed-specific: reproduced locally at HEAD 091c56f0 (`axiomc check` exit 0, no
diagnostic; axtest FAIL missing `AX_MOVE_USE_AFTER_MOVE` line 16). The test is from T591
(ADR-0067 D5): a closure inside a trait default body must be ownership-checked even when
the trait is never implemented. Regression from T558j: `mir_build_fn` returned null for a
trait-default closure with no mono instance (shared body), so the frontend own stage,
which iterates all items and checks each built body, silently skipped it. With no impl,
no instance exists, so the use-after-move was never diagnosed — on any platform.

## Fix

`compiler/mir/builder.ax`, `mir_build_fn`: mirror the existing generic-fn treatment. A
trait-default closure with no instance is built for checking only when the caller passes
a mono engine (frontend own stage; body discarded, never scanned into the mono engine).
Callers without a mono engine (backend/objemit) still get no body, so the shared body —
whose capture parameters still have type `Self` — can never be emitted or called, and
per-implementing-type instances remain the only real functions (T558j multi-word capture
fix untouched). Async shared closures still return null, like generic async fns.

## Verification (snapshot build-snap-T558v, Linux, -j2)

- `build_axiomc.py --stage 3`: FIXED-POINT (O1) OK, sha256 `0b97e943…`, peak 858.8 MB
  (long wall time was bootstrap waiting for RAM, MemAvailable ~0.3 GB).
- `axiomc check tests/ui/trait_default_own/closure_in_default_err.ax`: exit 1,
  `error[AX_MOVE_USE_AFTER_MOVE]` at 16:17 with moved-here note at line 15.
- Targeted `ui/trait_default_own run/closure_default_method`: 49/49 PASS, WEAK-NATIVE 0
  (includes T558j multiword_self interp/native/native-O1).
- Smoke: 59 total, 54 pass, 0 fail, 5 skip. Archcheck: 511 files, 0 violations.
  Harness: OK.

## Files changed

- compiler/mir/builder.ax

STATUS: COMPLETE round=0
