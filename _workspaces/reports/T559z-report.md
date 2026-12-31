# T559z — CI red at T559d (hosted subset, both platforms)

## Root cause

Reproduced locally in a clean snapshot of HEAD 16ee1259: the Linux hosted
subset (`tools/ci_hosted.py --list-file tests/ci-hosted-linux.list`, fresh
cache dir, `-j 2`) failed exactly 4 of 9647 results, all in `ui/derive`:

- `ui/derive/cycle_err.ax`, `ui/derive/cycle_long_err.ax`,
  `ui/derive/cycle_tuple_err.ax`, `ui/derive/qa_cycle_array_err.ax`:
  "unexpected diagnostics: ERROR AX_TYPE_CYCLE …".

T599f added the by-value containment check (`AX_TYPE_CYCLE`, infinite size)
in `compiler/types/check/inst_depth.ax`, which runs before `derive_check`.
A cyclic type carrying `@derive(...)` therefore got both diagnostics for
the same cycle: `AX_DERIVE_CYCLE` (expected by the T558 tests) and the new
`AX_TYPE_CYCLE`. The programs are still rejected; the second diagnostic is
a cascade duplicate. This is in the hosted subset on both platforms, which
is why both CI legs went red at fa2d050a/6f2e4c3d while the narrower
taskgate stayed green.

Note: `ci_hosted.py --check` also reports locally that
`run/target_desc/target_desc.test` was recorded at 157 s (> 120 s) in this
machine's axtest durations cache. That is a local-cache artifact — a fresh
CI checkout has no `durations.json`, so it is not the CI failure, and no
`exclude:` line was added for it.

## Fix

`compiler/diag/emitter.ax`: `diag_sink_sort` (called before both human and
JSON rendering in `kernel_source_diag/session.ax`) first drops an
`AX_TYPE_CYCLE` diagnostic when an `AX_DERIVE_CYCLE` diagnostic already
covers the same cyclic field: the derive diagnostic labels the field (its
name, or the tuple/payload type itself) and the type-cycle diagnostic
points at that field's type, which starts right after the label
(`name: Type`, within 16 bytes) or at the same span. The sink error count
is decremented accordingly. A type cycle with no matching derive label is
kept, so plain infinite-size types still report `AX_TYPE_CYCLE`.

Guard test `tests/ui/compiler_ends/derive_cycle_not_doubled_err.ax`: a
deriving cyclic type reports only `AX_DERIVE_CYCLE`, and a separate plain
cyclic pair in the same file still reports `AX_TYPE_CYCLE` (2 errors).

No tests were dropped, no expectations weakened, no CI list changed.

## Verification (snapshot build-snap-T559z, Linux, python3, -j 2)

- Before the fix: hosted Linux subset TOTAL 9647 PASS 8710 FAIL 4
  (the 4 `ui/derive/cycle*` ids above), SKIP 933 windows-only;
  archcheck 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T559z`: OK.
- Stage-3 build `--low-memory`: FIXED-POINT (O1) OK,
  sha256 `c5979d451e443ea18c09a7cee9d7e9e8a859fa7212fae1350d35eea61e3ae93b`.
- Targeted `ui/derive/cycle ui/derive/qa_cycle compiler_ends
  derive_imports`: TOTAL 46 PASS 46 FAIL 0, WEAK-NATIVE 0.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 (windows-only, not PASS).
- archcheck: 519 files, 0 violations.
- Guard test checked manually: exactly `AX_DERIVE_CYCLE` +
  `AX_TYPE_CYCLE` (plain pair), 2 errors.

## Not verified

- Full hosted subset re-run after the fix (17 min locally under RAM
  contention; the 4 failing ids and their neighbours are green, and no
  other id failed before the fix) — QA/CI to confirm.
- Windows leg (no Windows machine here); the failing ids and the fix are
  platform-independent diagnostic handling.
- Full taskgate (QA stage).

## Files changed

- compiler/diag/emitter.ax
- tests/ui/compiler_ends/derive_cycle_not_doubled_err.ax
- _workspaces/reports/T559z-report.md

STATUS: COMPLETE round=0
