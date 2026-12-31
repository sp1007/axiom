# T599f QA — round 0

Gate in snapshot `build-snap-T599f` (branch `muse`, Linux, `-j2`), report
`STATUS: COMPLETE round=0`.

## Results

- **taskgate: exit 1.** axtest TOTAL 864 PASS 723 FAIL 1 SKIP 140,
  WEAK-NATIVE 0 in the task's own tests. New failure outside baseline:
  `selfhost/traits/qa_traits_solver_mono.ax` [interp] — 3x
  `AX_TYPE_MISSING_FIELD` at the hand-written `MonoEngine { ... }` literal
  (bundle line 79408). `MonoEngine` gained `interner`, `sink`,
  `depth_reported` in `compiler/traits/mono.ax`; the literal in the
  selfhost traits test generator was not updated. Reproduced directly:
  `axiomc2 run --interp tests/selfhost/traits/qa_traits_solver_mono.ax`
  exits 1 with the same 3 errors.
- **memgate: FAIL**, all 5 workloads over baseline: b1_hello arenas
  0.65 MiB vs baseline 0.13 MiB (+404%), heap_peak +87%; b2 +6.5%,
  b3 +3.0%, b4 +7.2% arenas. Caps themselves not exceeded (rss well under
  cap); the regression vs baseline is what fails. Impl must either remove
  the extra allocation or prove it pre-existing at HEAD / get an architect
  baseline decision — not waived here.
- smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 windows-only.
- archcheck: 517 files, 0 violations. axiom0_parse_check OK.
- fixed-point O1: axiomc2_O1 == axiomc3_O1 (`b3598c44...`), matches report.
- `taskctl changes T599f` exit 0. harness_check: 1 pre-existing environment
  problem (`core.hooksPath=/dev/null`), unrelated.
- Targeted `compiler_ends`: 5/5 PASS.

## Adversarial

- Legal 100-deep nested instance `A<...<i32>>` compiles (limit 128).
- Mutual growing `B<T> { v: A<B<T>> }` rejected with `AX_TYPE_CYCLE`,
  no crash/hang.
- Mutation: expectation in `growing_err.ax` changed to `AX_TYPE_CYCLE`
  -> FAIL; restored byte-identical -> PASS. Test is live.

## Not checked on Linux

Windows job-object OOM leg; 140 skipped results in taskgate (windows-only
/ axiom0-internal). OOM behaviour itself covered by impl's
`tests/build/out_of_memory` (in taskgate own ids, passed).

## Fix required

1. Update the `MonoEngine` literal in the selfhost traits generator
   (paths may need architect extension: `tests/selfhost/traits`), regen
   bundle, `qa_traits_solver_mono` green.
2. Memgate regression: reduce allocation or demonstrate pre-existing at
   HEAD with numbers; baseline changes are architect-only.

VERDICT: FAIL round=0

## Round 1

Gate in snapshot `build-snap-T599f` (branch `muse`, Linux, `-j2`), report
`STATUS: COMPLETE round=1`. Snapshot compiler was older than the fix, so
rebuilt stage 3 in the snapshot first: FIXED-POINT (O1) OK
`65b3efc3...` (axiomc2 == axiomc3), matching the report.

## Results

- **taskgate: exit 0.** axtest TOTAL 865 PASS 725 FAIL 0 SKIP 140,
  baseline OK, archcheck 517 files 0 violations, WEAK-NATIVE 0 in the
  task's own/changed tests, smoke included, no unmatched changed files,
  cache mismatch none.
- **memgate: PASS** (corpus small, milestone M2, all 5 workloads):
  b1_hello arenas +0.8% / heap_peak +0.1%, b2 +1.5%, b3 +0.0%,
  b4 +0.8% vs baseline — round-0 regression fixed, no cap or baseline
  changed.
- Round-0 finding 1 fixed: `qa_traits_solver_mono` passes (in taskgate,
  FAIL 0); generator literal updated under extended paths.
- Targeted `compiler_ends out_of_memory`: TOTAL 6 PASS 6 FAIL 0
  (OOM ulimit leg: message + exit 3).
- `axiom0_parse_check` OK. `taskctl changes T599f` exit 0.
  harness_check: 1 pre-existing environment problem
  (`core.hooksPath=/dev/null`), unrelated.

## Adversarial / mutation

- Mutation: expectation in `growing_err.ax` changed
  `AX_TYPE_INSTANTIATION_DEPTH` -> `AX_TYPE_CYCLE` in the snapshot only
  -> FAIL (missing AX_TYPE_CYCLE, unexpected
  AX_TYPE_INSTANTIATION_DEPTH); restored byte-identical -> targeted
  6/6 PASS. Test is live.
- Legal recursion file still checks clean (exit 0).

## Not checked on Linux

Windows job-object OOM leg; 140 skipped results in taskgate
(windows-only / axiom0-internal); 44 selfhost ids deferred to the
periodic full run per taskgate derivation. Direct `heap_alloc` callers
outside the task paths (driver/opts, elf, artifact) remain unchecked, as
the report states.

VERDICT: PASS round=1
