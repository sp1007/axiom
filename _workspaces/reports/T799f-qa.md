# T799f QA

## Round 1

Gate in snapshot `build-snap-T799f`, new compiler `build-T799f-r1/axiomc2`
(sha256 `2057612a…`), baseline compiler `build-T799f-base/axiomc2` (`cf0804c5…`):

- Full taskgate (`--task T799f --exclude-requires axiom0-internal -j 2`): **exit 0**.
  axtest TOTAL 317 PASS 283 FAIL 1 SKIP 33; the one failure is
  `perf/typeck_scaling/qa_linux_first_error.test`, already in
  `_workspaces/baseline-failures.txt` (T799u), BASELINE OK. archcheck clean
  (511 files, 0 violations), smoke-check OK, **memgate PASS** all 5 workloads
  (b2 rss 23.3 MB, arenas +0.0% vs baseline).
- Alternating bundle compiles (`-O1 --time-passes`, same bundle, 2 runs each,
  machine loaded so absolute numbers are inflated; mins compared):
  wall 115.07 -> **71.56 s**, typeck 11.64 -> **8.72 s**, own 30.78 -> **19.72 s**
  (own_rest 11.77 -> 0.42 s, the spawn-send walk). Both outputs 7,941,552 bytes,
  `cmp` clean in both pairs — byte-identical.
- Adversarial semantics, both compilers: duplicate function definition gives the
  identical `AX_NAME_DUPLICATE` diagnostic (diff clean); a `comptime`-parameter
  callee still specialises, output byte-identical, runs exit 42. First-match is
  preserved by construction in the index (insert only when absent, same
  traversal order) and duplicate symbols cannot be produced from source.
- Smoke with the new compiler: TOTAL 61 PASS 56 FAIL 0 SKIP 5. archcheck
  511 files 0 violations. harness_check OK. `taskctl changes T799f` exit 0,
  no REFUSED.

Crash of 2026-12-24: no crash in any QA run (gate, 4 bundle compiles, smoke);
the report's memory-failure explanation stands, Windows confirmation is CI's.

## Files changed
- (none in the main tree; QA probes stayed outside the repo)

VERDICT: PASS round=1
