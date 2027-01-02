# T798c QA round 1

Gate in snapshot `build-snap-T798c` (Linux, python3, `-j 2`): taskgate exit 0
(`TOTAL 55 PASS 55 FAIL 0 SKIP 0`, BASELINE OK, WEAK-NATIVE 0; the round-0
failure `tools/reachcheck/tree_is_owned.test` is green now), memgate PASS
5 workloads (run separately; taskgate skipped it, no `compiler/`/`std/`
change), smoke `TOTAL 58 PASS 53 FAIL 0 SKIP 5` (windows-only), WEAK-NATIVE 0.
archcheck 534 files clean. `axiom0_parse_check --root build-snap-T798c` OK.
Targeted: `axtest.py tools/reachcheck --no-cache` 8/8 PASS, WEAK-NATIVE 0;
`tools/reachcheck.py` OK (120 allowlist entries). In the main tree:
`taskctl validate` OK (1106 tasks), `lint` OK for T798h–T798o + T315a,
`reqcov.py --strict` COVERAGE OK gaps 0, `harness_check.py` 3 pre-existing
problems (T559y, T559z, hooksPath), no new problem. `taskctl changes T798c`
refuses only over the two other doing tasks' deleted todo files (T798c itself,
T799v); `--allow-unlisted` territory, not this task's fault.

Round-0 FAIL points, rechecked:

1. **reachcheck ownership transferred.** All 18 `compiler/opt/*` entries in
   `tools/reachcheck.allow` now name T798h–T798o (sroa→T798h, inline→T798i,
   bce→T798j, scalar/memopt/alias/escape→T798k, loops/loop_xform→T798l,
   vectorize/slp→T798m, devirt/ipa/effects→T798n, lto/pgo/passmgr/bisect→T798o);
   none names T798c, so accept will not break `reachcheck.py`. T798h–T798o all
   carry `tools/reachcheck.allow` in paths.
2. **ADR numbers add up.** Shipped pipeline `mod.ax`+`const_fold`+`dce`+
   `cfg_simp` = 3,653+3,389+454+738 = 8,234 lines, plus `optir` 5,238 =
   13,472 shipped; table rows sum to 75,849, the real `compiler/opt` total
   (verified by `wc -l`). Summary, report and ROADMAP correction agree.
3. **T798h fitted to the decision.** Scope now says vectorisation is T798m
   (ADR-0072); acceptance requires remark/counter proof in a real
   `axiomc build -O2`, self-build time and peak memory, and
   `tools/reachcheck.allow` is in its paths; gate groups include
   `selfhost/interp_opt`.

Adversarial: T798i–T798o each carry remark/counter proof, 2,000-program
interp-vs-`-O2` fuzz, 19 bench pairs and `selfhost/interp_opt` in acceptance;
T315a depends on T798h–T798o; ROADMAP 2027-01-02 correction present.
Mutation checks: changing T798j `depends: [T798i]` to `[T798z]` made
`taskctl lint` FAIL (unknown dependency), restored byte-identical
(sha256 `53e0aa8c…` before and after), lint OK again; reassigning the sroa
allow entry back to T798c in the snapshot made
`tools/reachcheck/tree_is_owned` FAIL, restored byte-identical
(sha256 `c7aacc68…`), `reachcheck.py` OK again.

Not verified: Windows leg / `axiom0 build` bundle (CI decides); expected
gains are estimates until each connecting task measures them; no compiler
code changed, so no fixed-point run applies.

VERDICT: PASS round=1
