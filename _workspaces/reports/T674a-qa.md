# T674a QA round 0

Gate in snapshot `build-snap-T674a` (branch `muse`, Linux, `-j 2`,
seed compiler `build/axiomc2` from the main tree; the wasm32 module is
not wired into the driver):

- Targeted `mc/wasm32_stackify` `--no-cache`: TOTAL 2 PASS 2 FAIL 0
  SKIP 0, WEAK-NATIVE 0. The exhaust probe simulates the emitted plan
  against the graph under every condition/switch arm and prints
  `cfgs 70041 reducible-refused 0 irreducible-accepted 0 unbalanced 0
  wrong-target 0`, `switch-cfgs 44569 bad 0`, `random-cfgs 300 bad 0`,
  `copies 256 wrong 0` — covering the review findings (then-next else
  branch / while body, if-no-else, disjoint PHI copy cycles, named
  switch arms) by simulation, not bracket balance.
- Taskgate: TOTAL 233 PASS 195 FAIL 2 SKIP 36; the 2 failures
  (`run/linux_c_abi/weak_common`, `ui/linux_c_abi/output_names`) are
  the known stale-seed-compiler (2026-12-30) failures, unrelated to
  this change set (module not wired in; same pair seen in T658/T674
  QA). Archcheck inside taskgate clean; memgate PASS 5 workloads.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 525 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T674a`: OK.
- `taskctl changes T674a`: exit 0, exactly the 5 reported files.
- Harness: 3 pre-existing problems (T559y/T559z no Acceptance,
  hooksPath environment), none from this change set.
- Mutation: expected `cfgs 70041` -> `70042` in the exhaust oracle
  makes `wasm32_exhaust` FAIL; restored byte-identical.

Not verified: Windows leg (CI decides), `.wasm` encoding (T675),
functions over the fixed caps (reported as overflow by design).

VERDICT: PASS round=0
