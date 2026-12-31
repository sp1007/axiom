# T799z report — stage-1 bundle smaller, memory baseline unchanged

## What changed

The reduced stage-1 bundle only stubbed functions in a narrow eligible list
(interp/opt/own/verify/lir, x64 target, backend session, link, driver pipeline,
three type-check modules). A compiler build also leaves whole front-end, driver
and other-target features unexecuted, so `STAGE1_STUB_ELIGIBLE` in
`tools/bootstrap.py` now covers every compiler module except the ones that must
stay able to report and run first (`compiler.diag`, `compiler.kernel`,
`compiler.source`, host modules, entry shims). Safety is unchanged in kind: a
function is stubbed only when the recorded compiles never executed it, a reached
stub aborts loudly (exit 97), and `build_axiomc.py` falls back to the complete
bundle.

Recording was Windows-only in practice and is now portable, which is what makes
the wider list recordable here:

- The coverage module used a fixed-address `VirtualAlloc` page (kernel32); it
  now uses a plain `static mut` byte array.
- `--record-stage1-stubs` was refused on seed-only hosts although axiom0 is not
  involved (the seed builds the instrumented compiler); it is allowed now.
- Recording also compiles the bundle and the stage-0 smoke set for the other
  x86-64 target (`--target x86_64-windows` and `--target x86_64-linux`), so a
  function only one host's build executes (PE/COFF/win64 vs ELF/SysV paths) is
  never stubbed because recording happened on the other host. The stub list is
  shared by both hosts.

`tests/perf/memory/stage1_stubs.txt` was regenerated with
`python3 tools/bootstrap.py --root build-snap-T799z --record-stage1-stubs
--seed build-snap-T799z/build/axiomc2` (snapshot = HEAD sources, so the
concurrent T655w work in the main tree is not in the list): 4119 functions
stubbed, up from 2805. The memory baseline was not touched.

## Memory and time, before and after

Bundle sizes (complete bundle 12.47 MB on both targets):

| | before | after |
|---|---|---|
| reduced bundle, x86_64-windows | 9.35 MB | 8.17 MB (−12.6 %) |
| reduced bundle, x86_64-linux | 9.35 MB | 8.18 MB |
| functions stubbed | 2805 | 4119 |

axiom0 itself only runs on Windows, so `b5_axiom0_stage1` (3931 MB measured in
sweep 19, limit 3634 MB) cannot be measured on this Linux host. Proxy measured
here: the self-hosted compiler compiling the reduced Windows bundle at -O1
(`--target x86_64-windows`), peak RSS of the compile:

| | before | after |
|---|---|---|
| peak RSS | 633 MB | 534 MB (−15.6 %) |
| wall | 51.7 s | 42.2 s |

If axiom0's stage-1 RSS follows the bundle the same way, 3931 MB drops to
roughly 3.3–3.4 GB, under the 3634 MB limit. That extrapolation is not a
measurement: the acceptance `memgate` pass and the full axiom0 chain
(FIXED-POINT / STAGE0-GUARD with no complete-bundle retry) still have to be
confirmed on Windows (sweep/CI), and are stated as not verified here.

## Verification (Linux, snapshot build-snap-T799z = HEAD + this change)

- `check_reduced_compiler.py` with the snapshot axiomc2: **T794 reduced
  compiler OK (4119 functions stubbed, self-build byte-identical)** — the
  reduced compiler builds the complete bundle and the stage-0 smoke set
  byte-identically to the complete compiler.
- Cross-target: reduced and complete compilers both compile the complete
  Windows bundle with `--target x86_64-windows -O1 --time-passes`; the two PE
  outputs are byte-identical (sha256 2df41e84…).
- Targeted axtest `build/stage1_bundle/stub_mechanism` +
  `build/stage1_bundle/qa_scanner_edges`: TOTAL 2 PASS 2 FAIL 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only, not counted as PASS).
- archcheck: 519 files, 0 violations.
- No compiler/std source changed, so `axiom0_parse_check` does not apply; no
  MIR/HIR shape changed, so `tests/conformance/p15` was not run. No test,
  golden, baseline or threshold was changed.

## Not verified

- `memgate` `b5_axiom0_stage1` on Windows and the full axiom0 → axiomc1 → c2 →
  c3 chain (FIXED-POINT OK, STAGE0-GUARD OK, no `--stage1-bundle full` retry):
  axiom0 is Windows-only. The reduced-compiler and cross-target checks above
  cover the same stub list on Linux.
- Recording on Windows after this change (the portable coverage module and the
  cross-target runs were exercised on Linux only).

## Files changed

- tools/bootstrap.py
- tests/perf/memory/stage1_stubs.txt
- _workspaces/reports/T799z-report.md

STATUS: COMPLETE round=0
