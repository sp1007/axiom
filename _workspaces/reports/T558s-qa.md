# T558s QA (round 1)

Gate in snapshot `build-snap-T558s` on branch `muse` (Linux, python3, -j2),
report `STATUS: COMPLETE round=1`.

- Taskgate: `python3 tools/taskgate.py --task T558s --compiler build/axiomc2 -j 2`
  exit 0. axtest `TOTAL 1517 PASS 1397 FAIL 0 SKIP 120 XFAIL 0`, baseline OK,
  failing ids none, WEAK-NATIVE 0 in the task's own/changed tests (30 elsewhere
  in the run), archcheck clean (512 files, 0 violations), smoke-check OK,
  memgate PASS (corpus small, M2, all 5 workloads within caps).
- Smoke: `TOTAL 59 PASS 54 FAIL 0 SKIP 5`.
- Targeted `qa_guard_rest_drop array_pattern array_move`:
  `TOTAL 71 PASS 67 FAIL 0 SKIP 4` (windows-only unwind native legs),
  WEAK-NATIVE 0.
- `tools/axiom0_parse_check.py --root .`: AXIOM0-PARSE OK.
- Fixed point: `build_axiomc.py --stage 3 --opt O1` →
  `FIXED-POINT (O1) OK bc0f3377b3327e9b…` (axiomc2_O1 == axiomc3_O1).
- Harness: 1 pre-existing environment problem (`core.hooksPath=/dev/null`
  in this VM), unrelated to the change.
- `taskctl changes T558s`: refuses only the QA-added test
  `tests/run/array_pattern/qa_guard_rest_drop.ax`, which is not in the impl
  report's Files changed; accept needs `--include-unlisted`.

## Adversarial probes

- New `tests/run/array_pattern/qa_guard_rest_drop.ax` (interp/native/native-O1,
  3/3 PASS): early return after `[x, ..]`; match guard failure
  (`[x, .., z] if x.id == 99`) falling through to a full-binding arm;
  literal subpattern fallthrough; `break` right after destructuring;
  rest covering zero elements (`[x, .., y, z]` on `[3]R`, `[.., w]` on
  `[1]R`). Every created element drops exactly once; never-created ids 10/11
  drop zero times.
- Reuse after move: `let [x, y] = a; let [p, q] = a;` on droppable elements
  is rejected with `AX_MOVE_USE_AFTER_MOVE` pointing at both sites.
- Move out of `view<[2]R>` via `let [x, y] = a;` is rejected
  (`AX_VERIFY_TYPE_MISMATCH`); the same diagnostic shape occurs for the
  pre-existing tuple pattern `let (x, y) = a;` on `view<(R, R)>`, so this is
  not a regression introduced by array patterns, only an unhelpful message.
- Mutation: changing the QA test's expected stdout to `mutated` makes all
  3 modes FAIL; restoring byte-identical (`cmp` clean) makes 3/3 PASS again.

## Not verified on Linux

- 4 windows-only legs skipped in the targeted run (native/native-O1
  `--panic unwind` for `run/array_pattern/unwind.ax`, newly listed in
  `tests/windows-only.list` with the same reason as the existing
  `run/array_move/unwind_drops.ax` entries); 120 SKIP in taskgate.
  Windows CI is the deciding leg for unwind.
- Acceptance items for cancelled future / awaits / Box / nested / struct /
  tuple / loop / match / if-let / let-else / for are covered by the impl
  tests in `tests/run/array_pattern` and passed in the gate above.

VERDICT: PASS round=1
