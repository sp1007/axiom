# T682a QA — round 0

Gate in snapshot `build-snap-T682a` (branch `muse`, Linux, python3, -j 2),
report `STATUS: COMPLETE round=0`.

## Gate
- taskgate (`--task T682a --changed @<report files>`): exit 0 —
  axtest TOTAL 273, PASS 256, FAIL 0, SKIP 17, XFAIL 0; BASELINE OK;
  failing ids none; WEAK-NATIVE 0 in the task's own/changed tests
  (1 elsewhere in the run); archcheck clean (519 files, 0 violations);
  memgate PASS (5 workloads, M2); smoke-check OK.
- Fixed point: `axiomc2_O1 == axiomc3_O1`, sha256 `65b6aca3…`, matches report.
- Targeted `axtest.py -j 2 cfg_target ui/cfg`: TOTAL 54, PASS 46, FAIL 0,
  SKIP 8 (native/native-O1 legs of the four `*_windows` tests, no Windows
  runner — not PASS), WEAK-NATIVE 0.
- Smoke `axtest.py -j 2 --smoke`: TOTAL 59, PASS 54, FAIL 0, SKIP 5
  windows-only.
- `tools/archcheck.py`: 519 files, 0 violations.
- `tools/axiom0_parse_check.py --root build-snap-T682a`: AXIOM0-PARSE OK.
- `taskctl changes T682a`: exit 0, exactly the 16 files in the report.
- `harness_check.py`: only pre-existing problems (T559z has no Acceptance
  section; `core.hooksPath=/dev/null` environment).

## Adversarial probes (snapshot compiler, /tmp)
- Bad predicate nested inside a pruned (windows) match arm:
  `AX_NAME_INVALID_CFG_PREDICATE`, exit 1 — validation still walks pruned arms.
- Pruned field initializer referencing an unknown name compiles on Linux
  (prune before name resolution), prints 9.
- Tuple variant field `@cfg` + match-arm `@cfg` combined: prints 8.
- `@cfg(all(target_os = "linux", target_arch = "x86_64"))` and
  `@cfg(not(target_os = "linux"))` on match arms: correct arm kept, prints 5.
- Exhaustiveness with pruned wildcard arm is an error (ui test in gate).

## Mutation
Expected stdout of `cfg_target/match_arm_linux` changed 5 → 6 in the
snapshot: FAIL 3/3 legs. Restored byte-identical (sha256 unchanged):
PASS 3/3.

## Not verified
- Windows native legs (no Windows runner here; CI decides).
- `axiomc fmt` end-to-end on the new positions (no fmt fixture in paths;
  fmt printer/verify updated and `fmt_cli` passes in the gate).

VERDICT: PASS round=0
