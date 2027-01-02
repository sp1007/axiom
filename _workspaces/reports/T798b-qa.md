# T798b QA (round 1)

Snapshot `build-snap-T798b`, Linux, `python3`, `-j 2`, compiler
`build-t798b/axiomc2`. No impl files changed by QA (mutation below was
restored byte-identical inside the snapshot).

## Gate results

- taskgate (`--task T798b --changed @changed.txt`, changed =
  `compiler/opt/cfg_simp.ax` + the 6 `tests/run/small_structs` files):
  **exit 0**. axtest `TOTAL 541 PASS 527 FAIL 0 SKIP 14 XFAIL 0`,
  BASELINE OK, WEAK-NATIVE 0 in the task's own/changed tests (2 elsewhere
  in the run). The round-0 failure `selfhost/opt/qa_opt_pipeline.ax`
  passes in this run. archcheck clean (534 files, 0 violations),
  smoke-check OK, memgate PASS (5 workloads, milestone M2).
- Targeted `run/small_structs run/float_regs perf/float_regs
  selfhost/opt/qa_opt_pipeline --no-cache`: TOTAL 15 PASS 15 FAIL 0,
  WEAK-NATIVE 0. Includes the 3 new unwinding tests
  (`small_structs_unwind_o{0,1,2}`, exact stdout `d7 err 6 end`).
- Smoke `--smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5 windows-only,
  WEAK-NATIVE 1.
- archcheck: 534 files, 0 violations. `axiom0_parse_check --root .`: OK.
- harness_check: 3 pre-existing problems (T559y/T559z no Acceptance,
  hooksPath /dev/null).
- `taskctl changes T798b`: exit 1 only because `compiler/mir/builder.ax`
  (T599b WIP in the shared tree, under T798b paths) is unlisted; accept
  needs `--allow-unlisted` for that file. The 7 T798b files are listed
  exactly.

## Adversarial

Own program (branchy clamp `get`-shape returning `Color`, `match`
returning `Color`, loop with `continue`/`break`, `Drop` holder): interp
at -O0/-O1/-O2 all print `124 114 d7 `, matching hand computation
(r=37, g=38, b=39; sum 114, +10 from the match arm).
Native legs are covered by the targeted tests above.

Mutation: changing expected stdout `29` -> `30` in
`tests/run/small_structs/small_structs.ax` gave FAIL 2/2 (interp+native);
restored byte-identical (`cmp` clean) and green again 2/2.

## Acceptance

- Ratio criterion not reached (report: blur 16.0x, glass 8.5x vs clang
  -O2 `-ffp-contract=off`, min of 7 alternating), but the acceptance
  alternative is met: remaining causes with numbers (vectoriser/SLP
  unreachable, listed under T798c in `tools/reachcheck.allow`; no
  SROA/small-struct-in-registers, `Color` still through memory) and a
  drafted next task. First target met earlier: 0 `get`/`add`/`rgb`/`set`
  calls left in `blur_line`.
- `tests/run/small_structs`: 1-5 floats, mixed, nested, Drop, mut_view,
  recursion, function pointer, and now unwinding, at -O0/-O1/-O2
  interp+native (unwinding interp), exact stdout.
- All 19 `tools/bench/vs_c` pairs measured in the report; axiomc size
  8489896 bytes, stage2 wall 98.8s, peak 933 MB.
- FIXED-POINT (O1) OK from the impl report (`0abbbc5b0f2e8e68...`);
  taskgate passes (above).

## Not verified

- STAGE0-GUARD not run (seeded build skipped it via cache); Windows leg
  and `axiom0 build` on the bundle not run — CI decides those.
- <=5% bench regression vs a pre-T798b compiler (no baseline compiler in
  cache); only the renumber-gate change vs round 0, which renumbers the
  same bodies the inliner cares about and leaves other bodies untouched.
- FIXED-POINT taken from the impl report, not rerun by QA.

VERDICT: PASS round=1
